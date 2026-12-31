---
name: job-check
description: Judge one job posting for the user, and tailor a resume if it is worth it. Use when they share a job link or description, or ask whether to apply.
---

# Check one job

1. Get the full posting. If the page can't be read, ask them to paste it. Save the text to a file and run `python3 -m jobsearch add` (see `--help`). If it is already on file, continue from its status.
2. Have the `reviewer` agent score it.
3. Tell the user in a few lines: the score, the strongest match, what is missing, any blocker, and whether you would apply. Be honest about a poor fit.
4. If they want it, or asked for a resume: set `approved`, have `tailor` prepare it, have a fresh `reviewer` score the result, and set `ready`.
5. Show the resume and the score before and after, and ask whether to send it.

If the tailored resume falls short of the minimum, say which requirements hold it back. They may still send it themselves; the choice is theirs.
