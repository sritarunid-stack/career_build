# What each profile setting means

`my/profile.json` holds these. The `job-setup` skill fills it in from a conversation; you can ask Claude to change any of it later.

| Setting | Meaning |
|---|---|
| `person` | Used on resumes and forms. Name and email are required. |
| `tracks` | The kinds of role you want. One entry per kind; see below. |
| `exclude_titles` | Words that rule a title out in every track, such as `Intern`. |
| `exclude_companies` | Never shown, such as your current employer. |
| `location.places` | Words to find in a posting's location: `Chicago`, `IL`, `Illinois`, `United States`. Empty means anywhere. List both the short and long form. |
| `location.remote` | `true` to include remote jobs. |
| `location.remote_only` | `true` to leave out everything else. |
| `location.remote_regions` | Regions a remote job may name: `US`, `United States`, `Americas`. A job that only says "Remote" is always kept. |
| `pay.minimum` | Yearly amount, or `null`. A job is left out only when the top of its stated range is lower. Jobs without stated pay are kept. |
| `max_age_days` | Leave out postings older than this. |
| `work_authorization` | Where you may work, and whether you need sponsorship. Used to spot postings that rule you out. |
| `page_size` | `letter` or `a4`. |
| `apply.mode` | `ask`: you approve every application. `auto`: Claude may send those that pass every check. |
| `apply.minimum_score` | The tailored resume must reach this, out of 5. |
| `apply.daily_limit` | Most applications in a day, or `null`. |
| `inbox.enabled` | Track replies through a connected mailbox. |
| `inbox.rejections` | `label`, `archive` or `trash`. |

## A role track

```json
{
  "name": "Data product manager",
  "titles": ["Data Product Manager", "Product Manager, Data", "Analytics Product Manager"],
  "exclude_titles": ["Director"],
  "emphasis": "Lead with owning the reporting platform and its roadmap",
  "resume": null
}
```

- `titles`: a job matches when its title contains one of these, in any capitalization.
- `emphasis`: what a tailored resume should lead with for this kind of role.
- `resume`: a separate starting resume for this track, such as `resumes/data-pm.md`. `null` uses `resume.md`.
