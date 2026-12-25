# Claude Code prompt notes

The prompt was drafted with Claude and reviewed in three parts: purpose, behaviours, and what each result shows. Claude Code then built the page from it.

## The prompt

```
Build a small web page called "Call list dashboard" for Daniel Okafor's Sales Development reps.

PURPOSE: before a rep dials, the page answers three questions in a few seconds: should I call this account, how soon, and what do I say first? It turns our ranked call list of 1,200 accounts into a list of who to call first.

WHO USES IT: sales reps, not technical people. They look accounts up between calls, type fast, paste IDs from emails, and often remember a workspace name but not its ID. They will run it live at a demo, then use it to work their call queue.

SO THE PAGE MUST:
- Put the search box first, and work without instructions or training.
- Show the band and the reason in large, plain text, because the rep reads the reason aloud.
- Make "already a customer" and "do not call" impossible to miss.
- Use everyday words, with no column names or technical errors on screen.
- Only show data from the call list. Reps can't edit anything, and no number is typed in by hand.

BEHAVIOURS. Build and test every one:
1. ID lookup: typing ACC-10001 shows rank out of 1,200, score, band and reason. ACC-10587 and ACC-11200 (the last ID) must work too.
2. Forgiving input: ignore spaces before or after the ID, and upper or lower case. " ACC-10342" gives the same result as "ACC-10342", and "acc-10918" the same as "ACC-10918".
3. Not found: ACC-11347 shows "This account isn't in the Q3 call list, so it has no score." No crash, blank page or guessed score. An empty search asks the rep to enter an ID.
4. Pick from a list: reps can search by workspace name and pick an account. Show the ID and domain beside each name, because names repeat. The result matches typing the ID.
5. Top school account: one click shows the highest-ranked university or k12_school account. Its rank must be outside the top 100, and its reason must mention student sign-ups.
6. Call now filter: shows only accounts in the Call now band (score 80-100), in rank order, each with its score and reason. Never include Do not call accounts.
7. Paying customers: show a clear "Already a customer" banner above the result for all 60 paying accounts.
8. No blanks: every account shows a score and a reason. A score of 0 shows as 0.

Read every value from the call list file. Never hardcode one. If the file can't be loaded, say so in plain words. Run all 10 of Daniel's lookups, show me a pass or fail for each, and stop for my review.

WHAT EACH RESULT SHOWS, in this order:
1. Status banner, only when needed: "Already a customer" for paying accounts, or "Do not call" for other blocked accounts.
2. Workspace name, with the account ID and domain beneath it.
3. Call priority band, large, as words and a colour, never colour alone.
4. The one-line reason, in large text, word for word from the call list.
5. Rank, as "Rank 12 of 1,200".
6. Score, as "87 out of 100". A score of 0 shows as 0.

Every value comes from that account's row in the call list. Don't recalculate, round, reword or fill in anything. Show the same layout whether the rep typed the ID, picked from the list or used a filter.

In the Call now list, each row shows rank, workspace name, ID, domain, score and reason. Clicking a row opens the full result.

Don't show conversion dates, column names or how the score was worked out.
```

## What changed in the call list first

The earlier call list could not pass lookups 8, 9 and 10, so it was updated before the page was built.

- **Bands** now match the ones Daniel's reps use: Call now 80-100, Call this week 50-79, Nurture 0-49. Do not call stays and is checked first, because 27 accounts scoring 80 or more shouldn't be called, and 26 of those already pay.
- **Accounts per band:** 8 Call now, 20 Call this week, 784 Nurture, 388 Do not call.
- **Scores** did not change. 430 accounts have a new rank because of the new bands.
- **School reasons** now give each account's real number of student sign-ups.
- **New columns:** school type (`domain_type`) and an already-pays flag (`already_pays`).

## What differs from the prompt

- The call list is copied into the page when the page is built, because browsers block a double-clicked page from reading a separate file.
- The score has a label in front: "Score: 87 out of 100".

## Results of the 10 lookups

Run by `test_lookups.js` in Chrome, comparing the page with `call_list.csv`.

| # | Lookup | Result |
|---|---|---|
| 1 | ACC-10001 | Pass: rank 403, score 0, Nurture |
| 2 | ACC-10587 | Pass: rank 87, score 26, Nurture |
| 3 | ACC-11200 | Pass: rank 413, score 0, Nurture |
| 4 | ACC-10342 with a leading space | Pass: rank 702, score 0, Nurture |
| 5 | acc-10918 in lower case | Pass: rank 1,101, score 0, Do not call |
| 6 | ACC-11347 | Pass: says it isn't in the list |
| 7 | Pick from the list (ACC-10342) | Pass: same result as typing the ID |
| 8 | Top school account | Pass: ACC-10140, rank 851, 281 student sign-ups |
| 9 | Call now list | Pass: 8 accounts in rank order |
| 10 | Paying accounts | Pass: all 60 show the "Already a customer" banner |

The same test also checked all 1,200 accounts for blanks and against the call list, and all matched.

## Added after review

The reviewer suggested two additions, and Claude Code was asked to add both:

- **Whose list?** A picker narrows every list to one rep's accounts, in rank order. Its names come from the call list, so `build_dashboard.py` now copies `rep_owner` into the page. An All accounts button shows a rep's full list, with each account's band or "Already a customer" beside its name. Typing an ID or picking a workspace still finds any account.
- **Call this week list.** It sits beside the Call now list and works the same way.

The call list's scores, ranks and reasons did not change. Rerunning `test_lookups.js` in Chrome, all 10 lookups still pass, and so do the new checks:

| Check | Result |
|---|---|
| Call this week list | Pass: 20 accounts in rank order, no Do not call accounts |
| Each rep's lists match `call_list.csv` | Pass for all three reps |

| Rep | All accounts | Call now | Call this week |
|---|---|---|---|
| Daniel Okafor | 264 | 1 | 8 |
| Ethan Brooks | 482 | 4 | 8 |
| Sofia Marquez | 454 | 3 | 4 |

Hannah Weiss requested two of the lookups but owns no accounts in this list, so that name isn't in the picker. All reps shows every account.

## Screenshot of a paying account

ACC-10059 looked up in the page, taken before the rep picker and Call this week list were added:

![Lookup of ACC-10059, Design Studio, with the "Already a customer" banner](screenshot-paying-account-ACC-10059.png)
