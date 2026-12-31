---
name: job-apply
description: Fill in and submit applications that are ready. Use when the user approves jobs or says "send them".
---

# Apply

1. Run `python3 -m jobsearch list --status ready`.
2. **Permission.** In `ask` mode, show each job with its score, resume and form answers, and wait. Record only what they approved: `python3 -m jobsearch approve <id> …`. "Send them all" covers what you just showed, nothing later.
3. For each job, best first:
   1. Open the employer's own posting. If it is gone, mark it `closed`.
   2. Fill the form from the profile, the tailored resume and the answers. Upload the Word file. If upload isn't possible, ask the user to attach it.
   3. A question without an answer: don't guess. Hold the job, collect the question, go on to the next.
   4. A login, new account, code, CAPTCHA, payment or signature: stop there and hand over that step.
   5. Read the whole form back. Check the name, email, phone, resume file and company.
   6. `python3 -m jobsearch send-check <id>`. Submit only if it is clear.
   7. After the confirmation page or email: `python3 -m jobsearch status <id> applied --evidence "what it said"`. No confirmation: leave it `ready`, note what happened, and don't submit twice.
4. Save new answers in `my/answers.md`, except those rule 8 keeps out of files.

**No browser in this session?** Give the user a packet for each job: the link, the Word file and the answers in form order. When they say it is sent, record it with their words as the evidence.

Report what was sent, what is waiting for them, and all open questions together.
