# Career Build

A team of Claude agents that runs your job search from your own computer. They find openings, judge how well you fit, tailor your resume without inventing anything, help you apply, and track replies.

It starts out knowing nothing about you. Setup is a conversation: you give Claude your resume and say which roles, places and pay you want, and everything after that follows your profile.

## Install

You need [Claude Code](https://claude.com/claude-code) or the Claude desktop app, and Python 3.9 or later. There is nothing else to install.

Paste this into Claude:

> Clone https://github.com/sritarunid-stack/career_build into a folder called career_build in my home folder, read its CLAUDE.md, and set it up for me.

Or do it yourself:

```bash
git clone https://github.com/sritarunid-stack/career_build ~/career_build
cd ~/career_build
claude "Set up my job search"
```

## Use

Open the folder in Claude and say what you want:

| Say | What happens |
|---|---|
| "Run my job search" | Searches, scores, tailors, and shows you what is ready |
| "Check this job: *link*" | An honest verdict on one posting |
| "Send the ones I approved" | Fills in the forms and submits them |
| "I also want program manager roles in Denver" | Changes your profile |
| "I built something new at work" | Records it for later resumes |
| "How is my search going?" | What is working, what isn't, what to change |

Claude can also run the search every day, if your version can schedule tasks.

## The agents

| Agent | Does |
|---|---|
| **Advisor** | Runs the others, decides, and talks to you |
| **Scout** | Reads careers pages and suggests companies |
| **Reviewer** | Scores you against each requirement, with evidence |
| **Tailor** | Rewrites your resume for one job, from true facts only |
| **Inbox** | Reads replies and updates the tracker, if you connect a mailbox |
| **Mentor** | Interviews you about work your resume leaves out |

The scan reads Greenhouse, Lever, Ashby, SmartRecruiters and Workday job boards directly. The scout reads other careers pages.

## What it will not do

- **Invent.** A program compares the numbers and names in each tailored resume with your own files, and a second agent reads the rest.
- **Send without permission.** You approve each application. You can switch to automatic sending, and every check still applies.
- **Handle passwords.** It stops at logins, codes, CAPTCHAs and new accounts, and hands them to you.
- **Pretend it was sent.** A job counts as applied only after a confirmation.

## Your data

Your resume, profile and applications live in `my/`, which git ignores, so they aren't published if you share or fork this repository. Claude reads those files to do the work, under your own Claude account's terms. Your details go to an employer only when you apply.

Two people sharing a computer can each have a folder: set `JOBSEARCH_HOME` to a different path, such as `my-alex`.

To delete everything about you, delete `my/`.

## Update

Ask Claude to "update Career Build", or run `git pull`. Your `my/` folder isn't touched.

## Limits

- Some careers sites block automated reading. The report says which ones, and you can paste a posting instead.
- Submitting forms needs a browser Claude can use. Without one you get the resume and answers, ready to paste.
- Scores measure how a resume matches a posting. They don't predict an interview.
- Check each site's terms and local rules. You are responsible for what is sent in your name.

## Contribute

Run the tests with `python3 -m unittest discover tests`. Before you push, run `python3 -m jobsearch privacy-check`. Never put a real person's details in an issue, test or example.

A new job board is one function in `jobsearch/boards.py` and one test.

## Related

[career-ops](https://github.com/career-ops-hq/career-ops) is a larger open-source job search tool with many more job sources. This is a separate project that shares none of its code.

MIT License.
