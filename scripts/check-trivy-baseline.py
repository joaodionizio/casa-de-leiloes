"""Reject new high/critical findings while tracking reviewed image risks."""

import json
import sys
from pathlib import Path


def findings(path: str) -> set[tuple[str, str, str]]:
    report = json.loads(Path(path).read_text())
    if not report.get("SchemaVersion") or not isinstance(report.get("Results"), list):
        raise ValueError(f"Invalid Trivy report: {path}")
    return {
        (item["VulnerabilityID"], item["PkgName"], item["Severity"])
        for result in report["Results"]
        for item in result.get("Vulnerabilities", [])
        if item["Severity"] in {"HIGH", "CRITICAL"}
    }


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: check-trivy-baseline.py runtime.json build.json", file=sys.stderr)
        return 2
    baseline_path = Path(__file__).parent / "security/trivy-baseline.json"
    baseline = json.loads(baseline_path.read_text())
    new_findings = []
    for scope, report in zip(("runtime", "build"), sys.argv[1:], strict=True):
        known = {tuple(item) for item in baseline[scope]}
        current = findings(report)
        new_findings.extend((scope, *item) for item in sorted(current - known))
        print(f"{scope}: {len(current)} high/critical package findings")
    for item in new_findings:
        print("New finding:", *item, file=sys.stderr)
    return int(bool(new_findings))


if __name__ == "__main__":
    raise SystemExit(main())
