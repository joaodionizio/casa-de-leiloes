"""Build a review register from unfiltered Trivy reports and official advisory data.

Usage: python3 review-image-findings.py --debian-data tracker.json --output findings.json runtime.json build.json
Debian data: https://security-tracker.debian.org/tracker/data/json
GitHub advisories are queried by CVE for language packages. Missing records remain explicit.
"""

import argparse
import concurrent.futures
import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def github(cve: str) -> list:
    if cve.startswith("GHSA-"):
        url = "https://api.github.com/advisories/" + cve
    else:
        url = "https://api.github.com/advisories?" + urllib.parse.urlencode(
            {"cve_id": cve, "per_page": 100}
        )
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "atrio-release-review"})
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
        return result if isinstance(result, list) else [result]
    except (OSError, ValueError) as error:
        return [{"lookup_error": type(error).__name__}]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--debian-data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("reports", nargs=2, type=Path)
    args = parser.parse_args()
    debian = json.loads(args.debian_data.read_text())
    rows = []
    for scope, path in zip(("runtime", "build"), args.reports, strict=True):
        report = json.loads(path.read_text())
        for result in report["Results"]:
            packages = {p["Name"]: p for p in result.get("Packages", [])}
            for finding in result.get("Vulnerabilities", []):
                if finding["Severity"] not in {"HIGH", "CRITICAL"}:
                    continue
                name, cve = finding["PkgName"], finding["VulnerabilityID"]
                package = packages.get(name, {})
                source = package.get("SrcName", name)
                row = {
                    "scope": scope,
                    "target": result["Target"],
                    "id": cve,
                    "package": name,
                    "source_package": source,
                    "installed": finding["InstalledVersion"],
                    "severity": finding["Severity"],
                    "trivy_status": finding.get("Status"),
                    "trivy_fixed": finding.get("FixedVersion"),
                    "title": finding.get("Title"),
                }
                if result.get("Type") == "debian":
                    suite = "trixie" if "13." in result["Target"] else "bookworm"
                    record = debian.get(source, {}).get(cve, {}).get("releases", {}).get(suite)
                    row["official"] = {
                        "url": "https://security-tracker.debian.org/tracker/" + cve,
                        "suite": suite,
                        "record": record,
                    }
                elif result.get("Type") == "alpine":
                    row["official"] = {
                        "url": "https://secdb.alpinelinux.org/",
                        "note": "Conferir secdb da versão e do repositório no inventário.",
                    }
                else:
                    row["official"] = {}
                rows.append(row)
    ids = sorted({r["id"] for r in rows if not r["official"]})
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        advisories = dict(zip(ids, pool.map(github, ids), strict=True))
    for row in rows:
        if row["official"]:
            continue
        matches = []
        for advisory in advisories[row["id"]]:
            for vulnerability in advisory.get("vulnerabilities", []):
                if vulnerability["package"]["name"].lower() == row["package"].lower():
                    matches.append({
                        "url": advisory.get("html_url"),
                        "range": vulnerability.get("vulnerable_version_range"),
                        "first_patched": vulnerability.get("first_patched_version"),
                    })
        row["official"] = {
            "url": "https://www.cve.org/CVERecord?id=" + row["id"],
            "github_matches": matches,
            "lookup_errors": [a["lookup_error"] for a in advisories[row["id"]] if "lookup_error" in a],
        }
    args.output.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
