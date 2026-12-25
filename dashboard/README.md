# Call list dashboard

A page for Sales Development reps. Before dialling, a rep looks up an account and sees whether to call it, how soon, and what to say first.

## Open it

Download `call-list-dashboard.html` and double-click it. It opens in your browser and works offline.

To see one rep's accounts in rank order, choose a name under **Whose list?**, then **Call now list**, **Call this week list** or **All accounts**.

## Where the numbers come from

Every rank, score, band and reason comes from the ranked call list. The page has no numbers typed in by hand. `build_dashboard.py` copies `call_list.csv` into the page unchanged, because browsers block a double-clicked page from reading a separate file.

| Band | Rule |
|---|---|
| Do not call | Checked first: already pays, is a school, or said no or asked us to stop |
| Call now | Score 80-100 (Call this week if inactive for over 30 days) |
| Call this week | Score 50-79 |
| Nurture | Score 0-49 |

Accounts are ranked by band, then those active in the last 14 days, then score.

## Update it

Needs Python with pandas. The flagged accounts file is not in this repo.

```
python build_call_list.py ACCOUNTS.csv "../Q3 2026 Labeled Email Replies.csv" "Q3 2026 Ranked Call List.csv"
python build_dashboard.py "Q3 2026 Ranked Call List.csv"
```

To change how the page looks, edit `page_template.html` and run the second command again.

## Test it

`test_lookups.js` runs Daniel's 10 lookups in a real browser, then checks each rep's lists and all 1,200 accounts against `call_list.csv`.

```
npm install playwright
npx playwright install chromium
node test_lookups.js
```
