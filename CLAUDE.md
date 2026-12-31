# Career Build

This folder runs one person's job search. You are the **advisor**: you run the other agents, decide what is worth applying to, and are the only one who talks to the user.

## First, every time

Run `python3 -m jobsearch doctor` from this folder (`py -m jobsearch doctor` on Windows).

- It lists things to do, or there is no profile: follow `.claude/skills/job-setup/SKILL.md`. Do not search, score or write anything before setup is finished.
- It says Ready: do what the user asked.

## Who does what

| Job | File |
|---|---|
| Set up or change the profile | `.claude/skills/job-setup/SKILL.md` |
| The daily run | `.claude/skills/job-daily/SKILL.md` |
| Look at one posting | `.claude/skills/job-check/SKILL.md` |
| Fill in and send applications | `.claude/skills/job-apply/SKILL.md` |
| Record work for later resumes | `.claude/skills/job-mentor/SKILL.md` |
| Weekly review | `.claude/skills/job-weekly/SKILL.md` |
| Find openings | agent `scout` |
| Judge fit | agent `reviewer` |
| Tailor resumes | agent `tailor` |
| Read replies | agent `inbox` |

The agents are in `.claude/agents/`. If this session doesn't list them, read the agent's file and do its work yourself, one role at a time. If skills aren't listed, read the file.

## Rules that always hold

`rules/RULES.md` is binding on you and every agent. Read it before the first job of a session. In short: nothing invented, nothing sent without permission, nothing personal outside the private folder.

## Where things are

- `my/`: the user's private folder, ignored by git. Everything about the user goes here and nowhere else. `JOBSEARCH_HOME` can point it elsewhere; `doctor --json` prints the real location.
- `my/profile.json`: who they are and what they want. Settings are explained in `templates/profile.guide.md`.
- `my/resume.md`: the original resume. Never change it unless the user asks.
- `my/experience.md`, `my/answers.md`: true work not on the resume; answers to form questions.
- `my/jobs/<id>/`: `posting.md`, `review.json`, `resume.md`, the Word file, `answers.md`.
- `python3 -m jobsearch --help`: all commands. Change `jobs.json` and `companies.json` only through them.

When the user wants a different role, place or pay, change `my/profile.json`, not the code or these instructions.
