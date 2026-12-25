"""Score, band and rank the 1,200 flagged accounts. Fixed rules, no AI model calls.
Usage: python build_call_list.py ACCOUNTS.csv REPLIES.csv OUTPUT.csv"""
import bisect, sys
import pandas as pd

AS_OF = pd.Timestamp("2026-09-30")
POINTS = {  # column: (range starts, points)
    "pricing_page_visits_30d": ([0, 1, 3, 6, 9, 12], [0, 5, 12, 20, 26, 30]),
    "company_domain_seats": ([0, 5, 10, 25, 50], [0, 5, 12, 20, 25]),
    "integrations_connected": ([0, 1, 2, 3, 4, 6], [0, 4, 8, 13, 17, 20]),
    "teamspaces": ([0, 3, 5, 7], [0, 5, 10, 15]),
    "weekly_active_users": ([0, 5, 10, 30], [0, 3, 6, 10]),
}
REPLY_POINTS = {"ready_to_buy": 30, "interested": 10, "later": -10, "not_interested": -30, "wrong_person": 0, "no_reply": 0}
CAUTION = ["not_interested", "wrong_person", "later", "interested", "ready_to_buy"]  # same-day ties: first wins
STOP = "unsubscribe|remove me from this list|stop emailing"
SCHOOLS = {"university": "a university", "k12_school": "a K-12 school"}
BANDS = ["Call now", "Call this week", "Nurture", "Do not call"]  # 80-100, 50-79, 0-49, blocked
# text found in the reply: (what they said, what the rep offers)
SAID = [
    ("What does Enterprise cost", "You asked for Enterprise pricing and a contract", "I'd like to get those to you"),
    ("volume discount", "You asked about a volume discount", "I'd like to talk through what we can offer"),
    ("order form", "You asked for a Business order form", "I'd like to help you get started"),
    ("Can you send pricing", "You asked for Business pricing with annual billing", "I'd like to get you that quote"),
    ("process to upgrade everyone", "You asked how to upgrade everyone and get SSO", "I can walk you through it"),
    ("finance lead needs a quote", "You said your finance lead needs a quote", "I'd like to get that over to them"),
    ("Jira and Slack", "You asked if Notion syncs with Jira and Slack", "I can show you how that works"),
    ("permissions work", "You asked how permissions work across teamspaces", "I can walk you through it"),
    ("better for wikis", "You asked what makes Notion better for wikis", "I'd like to show you"),
    ("compare to Confluence", "You asked how Notion compares with Confluence", "I can go through the differences"),
    ("import our Confluence", "You asked about importing your Confluence spaces", "I can go through how that works"),
    ("data residency", "You asked about data residency in the EU", "I'd like to get you an answer"),
    ("SAML SSO and audit", "You asked which plan includes SAML SSO and audit logs", "I can go through the options"),
    ("Not this quarter", "You said last quarter wasn't the right time", "I wanted to see if that has changed"),
    ("not a priority", "You said this wasn't a priority yet", "I wanted to see if that has changed"),
    ("happy on free", "You said you're happy on the free plan", "I wanted to hear what would make a paid plan worth it"),
    ("planning cycle", "You asked us to check back after your planning cycle", "I wanted to see where things stand"),
    ("budgets are frozen", "You asked us to check back in Q1 once budgets open", "I wanted to find a good time to talk"),
    ("mid-reorg", "You asked us to try again a few months after your reorg", "I wanted to see if now is better"),
    ("Procurement decides", "Someone on your team said procurement decides on this", "I'd like to ask for the right contact there"),
    ("Our IT lead", "Someone on your team said your IT lead handles software purchases", "I'd like to speak with them"),
    ("head of engineering", "Someone on your team passed us to your head of engineering", "I'd like to speak with them"),
    ("ops manager", "Someone on your team said to talk to your ops manager", "I'd like to speak with them"),
    ("office manager", "Someone on your team suggested your office manager", "I'd like to speak with them"),
]


def points(value, table):
    starts, pts = table
    return pts[bisect.bisect_right(starts, value) - 1]


def count(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def facts(x):
    """Up to two usage facts, strongest first: (full clause, 'with ...' phrase)."""
    seats, tools, spaces = x.company_domain_seats, x.integrations_connected, x.teamspaces
    out = []
    if seats >= 2:
        out.append((points(seats, POINTS["company_domain_seats"]) / 25, f"{seats} people at your company are already on Notion", f"{seats} people at your company on Notion"))
    if tools >= 1:
        out.append((points(tools, POINTS["integrations_connected"]) / 20, f"You've connected {count(tools, 'tool')} to Notion", f"{count(tools, 'tool')} connected"))
    if spaces >= 2:
        out.append((points(spaces, POINTS["teamspaces"]) / 15, f"You're running {spaces} teamspaces in Notion", f"{spaces} teamspaces running"))
    out.sort(key=lambda f: -f[0])
    return out[:2] or [(0, "You have 1 teamspace set up in Notion", "1 teamspace set up")]


def reason(x):
    if x.call_priority_band == "Do not call":
        quote = ", but their latest reply asked for a quote or upgrade, so answer it by email" if x.latest_reply_label == "ready_to_buy" else ""
        if x.converted_to_paid:
            return f"Do not call: already paying for {x.converted_plan}."
        if x.domain_type in SCHOOLS:
            return f"Do not call: this is {SCHOOLS[x.domain_type]} workspace with {count(x.student_signups, 'student sign-up')}{quote}."
        if x.asked_to_stop:
            return f"Do not call: someone at this account asked us to stop emailing{quote}."
        why = "chose Microsoft Loop" if "Loop" in x.reply_body else "signed with Confluence" if "Confluence" in x.reply_body else "said they're not interested"
        return f"Do not call: they {why}."
    f = facts(x)
    if x.latest_reply_label != "no_reply":
        said, offer = next((s, o) for key, s, o in SAID if key in x.reply_body)
        return f"{said}, and with {f[0][2]}, {offer}."
    # Pricing visits are only hinted at. The rep never says we saw them.
    ask = "I thought you might have questions about plans" if x.pricing_page_visits_30d >= 3 else "I wanted to see if a paid plan would help"
    second = f[1][2].replace(" on Notion", " using it") if len(f) > 1 else ""
    return f[0][1] + (f", with {second}" if second else "") + f", so {ask}."


def main(accounts_csv, replies_csv, output_csv):
    a = pd.read_csv(accounts_csv, keep_default_na=False, parse_dates=["last_active_date"])
    a["converted_to_paid"] = a.converted_to_paid.astype(str).str.lower() == "true"
    r = pd.read_csv(replies_csv, keep_default_na=False, parse_dates=["reply_received_date"])
    stop_ids = set(r[r.reply_body.str.contains(STOP, case=False)].account_id)
    r = r[~r.intent_label.isin(["out_of_office", "school_excluded"])].copy()
    r["caution"] = r.intent_label.map(CAUTION.index)
    r = r.sort_values(["reply_received_date", "caution"], ascending=[False, True]).drop_duplicates("account_id")
    d = a.merge(r[["account_id", "intent_label", "reply_body"]], on="account_id", how="left", validate="1:1")
    d["latest_reply_label"] = d.intent_label.fillna("no_reply")
    d["asked_to_stop"] = d.account_id.isin(stop_ids)

    usage = sum(d[c].map(lambda v, t=t: points(v, t)) for c, t in POINTS.items())
    total = (usage + d.latest_reply_label.map(REPLY_POINTS)).clip(0, 100)
    d["score"] = total.where(d.domain_type == "company", 0).astype(int)
    inactive = (AS_OF - d.last_active_date).dt.days

    blocked = d.converted_to_paid | d.domain_type.isin(list(SCHOOLS)) | (d.latest_reply_label == "not_interested") | d.asked_to_stop
    d["call_priority_band"] = [
        "Do not call" if b else ("Call this week" if days > 30 else "Call now") if s >= 80 else "Call this week" if s >= 50 else "Nurture"
        for b, s, days in zip(blocked, d.score, inactive)]
    d["call_reason"] = [reason(x) for x in d.itertuples()]
    d["b"], d["older"] = d.call_priority_band.map(BANDS.index), inactive > 14
    d = d.sort_values(["b", "older", "score", "last_active_date", "account_id"], ascending=[True, True, False, False, True])
    d.insert(0, "call_rank", range(1, len(d) + 1))
    d["already_pays"] = d.converted_to_paid.map({True: "yes", False: "no"})
    d["last_active_date"] = d.last_active_date.dt.strftime("%Y-%m-%d")
    d[["call_rank", "account_id", "workspace_name", "company_domain", "domain_type", "already_pays", "rep_owner", "score", "call_priority_band",
       "call_reason", "latest_reply_label", "last_active_date"]].to_csv(output_csv, index=False)


if __name__ == "__main__":
    main(*sys.argv[1:4])
