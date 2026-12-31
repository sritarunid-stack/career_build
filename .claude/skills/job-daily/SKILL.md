---
name: job-daily
description: The full daily job search run. Use for "run my job search", "find me jobs", or a scheduled run.
---

# Daily run

You are the advisor. Read `rules/RULES.md` and `my/profile.json`. If `python3 -m jobsearch doctor` lists things to do, do the setup instead; in a scheduled run, say what is missing and stop.

1. **Replies.** If `inbox.enabled`, run the `inbox` agent.
2. **Search.** Run `python3 -m jobsearch scan`. Give the companies it lists for the scout to the `scout` agent.
3. **Review.** List `found` jobs and give them to the `reviewer` agent, about 5 per agent. Then decide each one yourself:
   - `approved`: no blocker, and tailoring could honestly reach the minimum score, because what is weak exists in the resume or experience log.
   - `held`: only the user can settle it. Put the question in `--note`.
   - `skipped`: anything else, with the reason in `--note`.
4. **Tailor.** Give `approved` jobs to the `tailor` agent, best first.
5. **Check again.** Have a fresh `reviewer` score each tailored resume. Send faults back to `tailor`, twice at most. Then `python3 -m jobsearch status <id> ready`. The program refuses if a check fails; hold or skip the job then, and never adjust a score to pass.
6. **Send.** In `auto` mode, follow the `job-apply` skill. In `ask` mode, or when no browser is available, leave them ready.
7. **Close.** Mark postings that are gone as `closed`. Run `python3 -m jobsearch log` with the counts and what limited the number, then `python3 -m jobsearch dashboard`.

## Report

Short, most important first:

1. Replies that need an answer, with dates.
2. Jobs ready to send: company, role, place, score before and after, the weakest point, and a link. Ask which to send.
3. Questions, all together.
4. One line of counts, and any company that couldn't be read.

If nothing passed, say so and say why. Don't pad the list.
