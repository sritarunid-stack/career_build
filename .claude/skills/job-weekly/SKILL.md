---
name: job-weekly
description: Review how the job search is going and improve it. Use for "how is my search going?", or as a weekly scheduled run.
---

# Weekly review

1. Run `python3 -m jobsearch report --days 7`, then `--days 30`. Read `my/logs/daily.csv`.
2. Test the scoring. Take 2 jobs that were sent and 2 that were held or skipped. Read each posting against the resume before looking at its old score. Correct any that are wrong, and say so.
3. Find what limits the search most: too few openings, too many poor fits, one missing requirement, unanswered questions, jobs waiting for approval, or no replies.
4. Suggest at most 3 changes, each with its reason: titles, places, companies, minimum score, an experience entry. Change the profile only when they agree.
5. List applications with no reply for two weeks or more, and offer a follow-up for the ones worth it.

Report the conclusion first, in under 200 words. With fewer than about 20 applications, say the numbers are too small to show a pattern.
