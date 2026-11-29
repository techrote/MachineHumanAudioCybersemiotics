"""Human-readable GitHub summary from recorded facts; never infer missing PASS."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    lines = ["## MHAC independent application host evidence", "", "Draft/HOLD infrastructure candidate. No catalogue promotion or physical listening acceptance.", ""]
    for file, label in [(args.input / "host-build.json", "Host build"),
                        (args.input / "startup/startup-probe.json", "Application startup diagnostic (no plugin)"),
                        (args.input / "campaign/campaign.json", "Actual MHAC hosting")]:
        if not file.is_file():
            lines.append(f"- **{label}: BLOCKED** — receipt absent.")
            continue
        data = json.loads(file.read_text(encoding="utf-8"))
        lines.append(f"- **{label}: {data.get('status', 'FAIL')}** — {data.get('reason', data.get('error', 'See per-case JSON and logs.'))}")
        for case in data.get("cases", []):
            lines.append(f"  - `{case['case_id']}`: **{case['status']}** — {case.get('reason') or case['result']}")
    lines.extend(["", "Instrumented application, stock application, editor interaction and human audition are separate evidence classes. A successful host build, missing-module startup probe or plugin scan alone does not qualify hosting.", ""])
    with args.output.open("a", encoding="utf-8") as output:
        output.write("\n".join(lines))


if __name__ == "__main__":
    main()
