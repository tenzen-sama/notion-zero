"""Put the ranked call list inside the dashboard page, so the page opens with a double-click.
Usage: python build_dashboard.py "Q3 2026 Ranked Call List.csv"
Writes call_list.csv (only the columns the page needs) and call-list-dashboard.html next to this script."""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
COLUMNS = ["call_rank", "account_id", "workspace_name", "company_domain", "domain_type", "already_pays", "rep_owner",
           "score", "call_priority_band", "call_reason"]


def main(ranked_csv):
    d = pd.read_csv(ranked_csv, dtype=str, keep_default_na=False)[COLUMNS]
    blank = d.apply(lambda c: c.str.strip() == "").any(axis=1)
    if blank.any():
        sys.exit(f"Blank values for: {', '.join(d.account_id[blank])}")
    text = d.to_csv(index=False, lineterminator="\n")
    if "</script" in text.lower():
        sys.exit("The call list contains '</script', which would break the page.")
    template = (HERE / "page_template.html").read_text(encoding="utf-8")
    (HERE / "call_list.csv").write_text(text, encoding="utf-8", newline="\n")
    (HERE / "call-list-dashboard.html").write_text(template.replace("{{CALL_LIST}}", text), encoding="utf-8", newline="\n")
    print(f"Built the page with {len(d)} accounts.")


if __name__ == "__main__":
    main(sys.argv[1])
