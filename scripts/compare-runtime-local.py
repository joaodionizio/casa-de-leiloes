"""Compare two local images against one disposable, isolated PostgreSQL instance."""

import argparse
import json
import secrets
import statistics
import subprocess
import time
import urllib.request


def docker(*args: str) -> str:
    return subprocess.check_output(["docker", *args], text=True).strip()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("images", nargs=2)
    parser.add_argument("--requests", type=int, default=100)
    args = parser.parse_args()
    if args.requests < 1:
        parser.error("--requests must be positive")
    suffix = secrets.token_hex(6)
    network, db, app = (f"atrio-compare-{kind}-{suffix}" for kind in ("net", "db", "app"))
    audit, jwt, pseudonym = (secrets.token_urlsafe(48) for _ in range(3))
    results = []
    try:
        docker("network", "create", "--internal", network)
        docker(
            "run", "-d", "--pull=never", "--name", db, "--network", network,
            "--network-alias", "postgres", "-e", "POSTGRES_USER=casa",
            "-e", "POSTGRES_PASSWORD=casa_local_dev", "-e",
            "POSTGRES_DB=casa_de_leiloes_test", "postgres:18",
        )
        for _ in range(60):
            try:
                docker("exec", db, "pg_isready", "-h", "127.0.0.1", "-U", "casa")
                break
            except subprocess.CalledProcessError:
                time.sleep(1)
        else:
            raise RuntimeError("PostgreSQL did not become ready")
        for index, image in enumerate(args.images):
            size = int(docker("image", "inspect", image, "--format", "{{.Size}}"))
            start = time.monotonic()
            docker(
                "run", "-d", "--pull=never", "--name", app, "--network", network,
                "-p", "127.0.0.1::8000", "-e",
                "DATABASE_URL=postgresql://casa:casa_local_dev@postgres:5432/casa_de_leiloes_test",
                "-e", "APP_ORIGIN=http://localhost:18765", "-e", "ENABLE_DEMO_SEED=1",
                "-e", f"JWT_SECRET={jwt}", "-e", f"AUDIT_HMAC_SECRET={audit}",
                "-e", f"PSEUDONYM_SECRET={pseudonym}", image,
            )
            port = docker("port", app, "8000/tcp").rsplit(":", 1)[1]
            base = f"http://127.0.0.1:{port}"
            for _ in range(120):
                try:
                    with urllib.request.urlopen(base + "/health", timeout=2) as response:
                        assert response.status == 200
                    break
                except OSError:
                    time.sleep(0.5)
            else:
                raise RuntimeError("Application did not become ready")
            startup = time.monotonic() - start
            timings = {}
            for path in ("/health", "/api/lots"):
                samples = []
                for iteration in range(args.requests + 10):
                    begin = time.perf_counter()
                    with urllib.request.urlopen(base + path, timeout=5) as response:
                        response.read()
                        assert response.status == 200
                    if iteration >= 10:
                        samples.append((time.perf_counter() - begin) * 1000)
                timings[path] = {
                    "median_ms": round(statistics.median(samples), 3),
                    "p95_ms": round(sorted(samples)[int((len(samples) - 1) * .95)], 3),
                }
            results.append({
                "image": image, "size_bytes": size, "startup_seconds": round(startup, 3),
                "requests_per_path": args.requests, "timings": timings,
            })
            docker("rm", "-f", app)
        print(json.dumps(results, indent=2))
    finally:
        for container in (app, db):
            subprocess.run(["docker", "rm", "-f", container], capture_output=True)
        subprocess.run(["docker", "network", "rm", network], capture_output=True)


if __name__ == "__main__":
    main()
