---
name: job-setup
description: Set up this job search for a new person, or change their roles, places, pay, resume or companies. Use on first use, when doctor lists things to do, or when the user says what they are looking for has changed.
---

# Setup

Goal: a working search for **this** person in one sitting. Ask little, infer from the resume, and confirm. Use a question form if the session has one.

## 1. Check the ground

- Python 3.9 or later: `python3 --version` (`py --version` on Windows). Nothing else needs installing.
- `python3 -m jobsearch init`. It keeps anything already there.
- If this folder will disappear when the session ends (a temporary cloud workspace), say so before going on, and suggest opening the folder in Claude Code or the Claude desktop app.

## 2. Resume

Ask for their resume: a file, or pasted text. Convert it to `my/resume.md` with **every** fact kept word for word: `# Name`, a contact line, `##` sections, `###` per role, `-` bullets. Don't improve it. Show it and ask whether anything is wrong or missing.

If they have more than one resume, save the others in `my/resumes/`.

## 3. What they want

Suggest answers from the resume, and let them correct you:

1. **Kinds of role.** Offer 2 to 4 tracks that fit their history, plus any they name. For each, work out 4 to 10 titles employers really use, and what to lead with. Say plainly when a track is a stretch.
2. **Places**, and whether remote or hybrid is fine. Save short and long forms ("TX", "Texas", "Austin").
3. **Lowest yearly pay**, if any, and the currency.
4. **Where they may work**, and whether they need sponsorship.
5. **Never show**: companies such as their current employer, and titles.
6. **Sending.** Default `ask`: they approve each one. Explain `auto` only if they ask for it, and set it only if they choose it in their own words.

Write `my/profile.json`, following `templates/profile.guide.md`. Read the main points back in a few lines and fix what they change.

## 4. Companies

Ask for companies they'd like, and have the `scout` agent suggest 10 to 20 more for their tracks and places. Add the ones they agree to with `python3 -m jobsearch board add "Company" <careers link>`. Prefer the job board's own link, which the scan reads directly.

## 5. Try it

- `python3 -m jobsearch doctor --online`. If the boards can't be reached, this session's network blocks them. Say so: the scan will work in Claude Code on their own computer, and meanwhile the scout can read pages with web tools.
- `python3 -m jobsearch scan`. Few or odd results usually mean titles or places are too narrow or too wide. Adjust with them.
- Take the best one or two through the `job-check` skill, so they see a real result.

## 6. Offer, don't assume

- **A daily run**, if this session can schedule tasks. The task's prompt: "In the job search folder, follow `.claude/skills/job-daily/SKILL.md`." It needs the computer on if the folder is there.
- **Reply tracking**, if a mailbox is connected. Set `inbox.enabled` and ask what to do with rejections.
- **A dashboard**: `python3 -m jobsearch dashboard` makes a private page to open in a browser.

Finish by telling them what they can say: "run my job search", "check this job: <link>", "send the ones I approved", "how is my search going?"
