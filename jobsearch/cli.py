"""python3 -m jobsearch <command>"""
import argparse
import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import boards, dashboard, docx, match, score, store
from .store import JobSearchError

# where a job can go from each state
SENT = ("applied", "responded", "assessment", "interview", "offer", "hired")
FLOW = {
    "found": ("approved", "held", "skipped", "closed"),
    "held": ("approved", "skipped", "closed"),
    "approved": ("ready", "held", "skipped", "closed"),
    "ready": ("applied", "approved", "held", "skipped", "closed"),
    "skipped": ("found",),
    "closed": ("found",),
    **{s: SENT + ("rejected", "withdrawn", "closed") for s in SENT},
    "rejected": SENT,
    "withdrawn": SENT,
}


def say(x=""):
    print(x)


def key(url):
    """One posting, one key, whatever tracking its link carries."""
    u = re.sub(r"[?#].*$", "", url.strip()) if "gh_jid=" not in url else re.sub(r"^(.*?)\?.*?(gh_jid=\d+).*$", r"\1?\2", url)
    return u.rstrip("/").lower()


def job_id(company, url):
    return f"{store.slug(company, 24)}-{hashlib.sha1(key(url).encode()).hexdigest()[:6]}"


def twin(p, jobs):
    """The same opening already on file: same link, or same title and place at the same company."""
    k = tuple(store.slug(p.get(f) or "", 200) for f in ("company", "title", "location"))
    for j in jobs.values():
        if key(j["url"]) == key(p["url"]) or k == tuple(
                store.slug(j.get(f) or "", 200) for f in ("company", "title", "location")):
            return j["id"]
    return None


def put(p, jobs, prof, source):
    i = job_id(p["company"], p["url"])
    d = store.job_dir(i)
    store.write_text(d / "posting.md", f"# {p['title']}\n\n{p['company']} | {p.get('location') or 'place not stated'}\n"
                                       f"{p['url']}\n\n{p.get('text') or ''}\n")
    jobs[i] = {
        "id": i, "company": p["company"], "title": p["title"], "url": p["url"], "location": p.get("location") or "",
        "track": match.track_for(p["title"], prof), "posted": str(p.get("posted") or "")[:10] or None,
        "source": source, "status": "found", "found_on": store.today(), "updated": store.now(),
        "history": [{"at": store.now(), "status": "found"}],
    }
    return i


# ---- commands ---------------------------------------------------------------

def init(a):
    h = store.home()
    for d in ("jobs", "logs", "resumes"):
        (h / d).mkdir(parents=True, exist_ok=True)
    for src, dst in (("profile.example.json", "profile.json"), ("experience.example.md", "experience.md"),
                     ("answers.example.md", "answers.md")):
        if (h / dst).exists():
            say(f"kept     {dst}")
        else:
            shutil.copy(store.TEMPLATES / src, h / dst)
            say(f"created  {dst}")
    for name in ("jobs.json", "companies.json"):
        if not (h / name).exists():
            store.write_json(h / name, {})
    say(f"Your private folder: {h}")


def profile_problems(p):
    out = []
    person, tracks = p.get("person", {}), p.get("tracks", [])
    for f in ("name", "email"):
        if not str(person.get(f, "")).strip():
            out.append(f"person.{f} is empty")
    if not tracks:
        out.append("no role tracks: add at least one kind of role")
    names = [t.get("name") for t in tracks]
    if len(set(names)) != len(names) or not all(names):
        out.append("every role track needs its own name")
    for t in tracks:
        if not [x for x in t.get("titles", []) if x.strip()]:
            out.append(f"track {t.get('name')!r} has no job titles")
        r = t.get("resume")
        if r and not store.path(r).exists():
            out.append(f"track {t.get('name')!r} names a resume that is not there: {r}")
    s = p.get("apply", {})
    if s.get("mode", "ask") not in ("ask", "auto"):
        out.append("apply.mode must be ask or auto")
    if not isinstance(s.get("minimum_score", 4.0), (int, float)) or not 1 <= s.get("minimum_score", 4.0) <= 5:
        out.append("apply.minimum_score must be from 1 to 5")
    pay = p.get("pay", {}).get("minimum")
    if pay is not None and not isinstance(pay, (int, float)):
        out.append("pay.minimum must be a yearly number, or null")
    return out


def _ignored():
    """False if git would publish the private folder, None if that can't happen or can't be checked."""
    h = store.home()
    if store.REPO not in h.parents or not shutil.which("git"):
        return None
    r = subprocess.run(["git", "-C", str(store.REPO), "check-ignore", "-q", str(h / "profile.json")],
                       capture_output=True)
    return {0: True, 1: False}.get(r.returncode)


def doctor(a):
    todo, note = [], []
    if not store.path("profile.json").exists():
        todo.append("no profile yet: run the setup")
    else:
        todo += profile_problems(store.profile())
        r = store.path("resume.md")
        if not r.exists() or len(r.read_text(encoding="utf-8").split()) < 80:
            todo.append("resume.md is missing or nearly empty")
        if not any(c.get("active") for c in store.companies().values()):
            note.append("no companies are watched yet")
    if _ignored() is False:
        todo.insert(0, "PRIVATE FILES ARE NOT IGNORED BY GIT: do not commit until .gitignore covers your folder")
    if a.online:
        for name, url in (("Greenhouse", "https://boards-api.greenhouse.io/v1/boards/greenhouse"),
                          ("Lever", "https://api.lever.co/v0/postings/leverdemo?mode=json&limit=1"),
                          ("Ashby", "https://api.ashbyhq.com/posting-api/job-board/ashby")):
            try:
                boards.fetch(url)
                say(f"reached  {name}")
            except JobSearchError as e:
                note.append(f"{name}: {e}")
    if a.json:
        say(json.dumps({"ready": not todo, "to_do": todo, "notes": note, "folder": str(store.home())}))
    else:
        for x in todo:
            say(f"to do    {x}")
        for x in note:
            say(f"note     {x}")
        if not todo:
            say("Ready.")
    return 1 if todo else 0


def board(a):
    with store.lock():
        all_c = store.companies()
        if a.do == "list":
            for c in sorted(all_c.values(), key=lambda c: c["company"].lower()):
                state = "" if c["active"] else "  paused"
                state += "  read by the scout" if not c.get("board") else ""
                say(f"{c['company']:<28} every {c['every_days']}d  last {(c.get('last_checked') or 'never')[:10]}"
                    f"  new {c.get('last_found') if c.get('last_found') is not None else '-'}{state}"
                    + (f"  problem: {c['problem']}" if c.get("problem") else ""))
            if not all_c:
                say("No companies yet.")
            return 0
        if not a.company:
            raise JobSearchError("Name the company.")
        i = store.slug(a.company)
        if a.do == "add":
            if not a.url or not re.match(r"https?://", a.url):
                raise JobSearchError("Give the company's careers page link, starting with https://")
            b = boards.detect(a.url)
            all_c[i] = {**all_c.get(i, {}), "company": a.company, "url": a.url, "board": b, "active": True,
                        "every_days": max(1, a.every), "problem": None}
            say(f"Added {a.company}: " + (f"read directly ({b['type']})" if b else "the scout agent reads this page"))
        else:
            if i not in all_c:
                raise JobSearchError(f"{a.company} is not on the list.")
            if a.do == "remove":
                del all_c[i]
            elif a.do == "checked":
                all_c[i].update(last_checked=store.now(), last_found=a.found, problem=a.problem)
            else:
                all_c[i]["active"] = a.do == "resume"
            say(f"{a.company}: {a.do} done")
        store.write_json(store.path("companies.json"), all_c)


def is_due(c):
    if not c.get("active"):
        return False
    age = match.age_days(c.get("last_checked"))
    return age is None or age >= c.get("every_days", 1)


def scan(a):
    prof = store.profile()
    bad = profile_problems(prof)
    if bad:
        raise JobSearchError("The profile is not finished: " + "; ".join(bad))
    terms = sorted({t for tr in prof["tracks"] for t in tr["titles"]})
    todo = {i: c for i, c in store.companies().items()
            if (store.slug(a.company) == i if a.company else c.get("active") and (a.all or is_due(c)))}
    if a.company and not todo:
        raise JobSearchError(f"{a.company} is not on the list.")
    by_hand, total = [], 0
    for i, c in sorted(todo.items()):
        if not c.get("board"):
            by_hand.append(c)
            continue
        known, new, left, problem = store.jobs(), [], {}, None
        try:
            for p in boards.openings(c["board"], terms):
                p["company"] = c["company"]
                why = match.why_not(p, prof)
                if not why and not twin(p, known):
                    p = boards.complete(p)
                    why = match.why_not(p, prof)  # full text can add pay, date and place
                    if not why:
                        new.append(p)
                if why:
                    left[why] = left.get(why, 0) + 1
        except JobSearchError as e:
            problem = str(e)
        with store.lock():
            jobs, added = store.jobs(), []
            for p in new:
                if not twin(p, jobs):
                    added.append(put(p, jobs, prof, c["board"]["type"]))
            store.write_json(store.path("jobs.json"), jobs)
            cs = store.companies()
            if i in cs:
                cs[i]["problem"] = problem
                cs[i]["last_found"] = len(added)
                if not problem:
                    cs[i]["last_checked"] = store.now()
                store.write_json(store.path("companies.json"), cs)
        total += len(added)
        say(f"{c['company']}: {len(added)} new" + (f"; left out {', '.join(f'{n} {w}' for w, n in left.items())}" if left else "")
            + (f"; PROBLEM: {problem}" if problem else ""))
        for x in added:
            say(f"  {x}  {jobs[x]['title']}  ({jobs[x]['location'] or 'place not stated'})")
    say(f"{total} new in all.")
    if by_hand:
        say("For the scout agent, which reads these pages itself:")
        for c in by_hand:
            say(f"  {c['company']}  {c['url']}")


def add(a):
    prof = store.profile()
    body = (sys.stdin.read() if a.posting == "-" else Path(a.posting).read_text(encoding="utf-8")).strip()
    if len(body.split()) < 40:
        raise JobSearchError("Save the full posting text, not a summary: it is what the review is based on.")
    p = {"company": a.company, "title": a.title, "url": a.url, "location": a.location, "text": body, "posted": a.posted}
    with store.lock():
        jobs = store.jobs()
        same = twin(p, jobs)
        if same:
            say(f"Already on file: {same} ({jobs[same]['status']})")
            return 0
        i = put(p, jobs, prof, a.source)
        store.write_json(store.path("jobs.json"), jobs)
    why = match.why_not(p, prof)
    say(f"Added {i}" + (f"  (outside the profile: {why})" if why else ""))


def list_(a):
    jobs = [j for j in store.jobs().values() if not a.status or j["status"] in a.status]
    jobs.sort(key=lambda j: (-(j.get("score_tailored") or j.get("score_original") or 0), j["company"].lower()))
    if a.json:
        say(json.dumps(jobs, ensure_ascii=False))
        return
    for j in jobs:
        s = "/".join("-" if v is None else str(v) for v in (j.get("score_original"), j.get("score_tailored")))
        say(f"{j['id']:<32} {j['status']:<11} {s:<8} {j['company']}: {j['title']}"
            + (f"  [{j['status_note']}]" if j.get("status_note") else ""))
    say(f"{len(jobs)} job(s). Scores: original/tailored, out of 5.")


def show(a):
    j = store.get_job(store.jobs(), a.id)
    say(json.dumps(j, indent=2, ensure_ascii=False))
    say(f"Files: {store.job_dir(a.id)}")


def score_(a):
    store.profile()
    card = store.read_json(store.job_dir(a.id) / "review.json")
    with store.lock():
        jobs = store.jobs()
        j = store.get_job(jobs, a.id)
        score.apply(j, card)
        j["updated"] = store.now()
        store.write_json(store.path("jobs.json"), jobs)
    say(f"Original {j['score_original']}, tailored {j['score_tailored'] or 'not scored yet'} out of 5")
    for k, label in (("blockers", "Blocker"), ("missing_musts", "Missing must-have"), ("questions", "Question for the user")):
        for x in j[k]:
            say(f"  {label}: {x}")


def status(a):
    prof = store.profile()
    with store.lock():
        jobs = store.jobs()
        j = store.get_job(jobs, a.id)
        old, new = j["status"], a.status
        if new != old and new not in FLOW[old]:
            raise JobSearchError(f"A job at {old} can go to: {', '.join(FLOW[old])}")
        if new == "ready" and old != new:
            why = score.why_not_ready(j, prof)
            if why:
                raise JobSearchError("Not ready: " + "; ".join(why))
        if new == "applied" and old == "ready":
            if not a.evidence:
                raise JobSearchError("Applied needs --evidence: what the confirmation page or email said.")
            j["applied_on"] = a.on or store.today()
            j["evidence"] = a.evidence
        if new != old and new in ("approved", "held", "found"):
            j["user_ok"] = None  # an approval covers what was shown then
        j["status"], j["updated"] = new, store.now()
        j["status_note"] = a.note or (j.get("status_note") if new == old else None)
        if a.next:
            j["next_step"], j["next_step_on"] = a.next, a.by
        j["history"].append({k: v for k, v in {"at": store.now(), "status": new, "note": a.note,
                                               "evidence": a.evidence}.items() if v})
        store.write_json(store.path("jobs.json"), jobs)
    say(f"{a.id}: {old} -> {new}")


def approve(a):
    prof = store.profile()
    with store.lock():
        jobs = store.jobs()
        for i in a.ids:
            j = store.get_job(jobs, i)
            why = score.why_not_ready(j, prof) if j["status"] == "ready" else [f"its status is {j['status']}, not ready"]
            if why:
                raise JobSearchError(f"{i} can't be approved yet: {'; '.join(why)}")
            j["user_ok"], j["updated"] = {"at": store.now(), "resume": score.resume_mark(j)}, store.now()
        store.write_json(store.path("jobs.json"), jobs)
    say(f"Approved to send: {', '.join(a.ids)}")


def send_check(a):
    jobs = store.jobs()
    why = score.why_not_send(store.get_job(jobs, a.id), store.profile(), jobs)
    say("Clear to send." if not why else "Do not send: " + "; ".join(why))
    return 1 if why else 0


def factcheck(a):
    p = store.job_dir(a.id) / "resume.md"
    if not p.exists():
        raise JobSearchError(f"No tailored resume at {p}")
    found = score.fact_check(p.read_text(encoding="utf-8"), score.sources())
    for x in found:
        say(x)
    say(f"{len(found)} to fix." if found else "Every number and name is in your own files.")
    return 1 if found else 0


def docx_(a):
    prof = store.profile()
    src = store.job_dir(a.id) / "resume.md" if a.id else store.path("resume.md")
    if not src.exists():
        raise JobSearchError(f"No resume at {src}")
    name = re.sub(r"\W+", "_", prof["person"].get("name", "")).strip("_") or "Resume"
    if a.id:
        name += "_" + (re.sub(r"\W+", "_", store.get_job(store.jobs(), a.id)["company"]).strip("_"))
    out = src.with_name(f"{name}.docx")
    docx.convert(src.read_text(encoding="utf-8"), out, prof.get("page_size", "letter"))
    say(str(out))


def log(a):
    with store.lock():
        store.append_log({**vars(a), "date": store.today()})
    say("Logged.")


def report(a):
    since = (dt.date.today() - dt.timedelta(days=a.days)).isoformat()
    jobs = list(store.jobs().values())
    sent = [j for j in jobs if (j.get("applied_on") or "") >= since]
    moved = [(h, j) for j in jobs for h in j["history"] if h["at"][:10] >= since]
    say(f"Last {a.days} days, since {since}")
    say(f"Found {sum(j['found_on'] >= since for j in jobs)}, sent {len(sent)}")
    for s in ("approved", "held", "skipped", "responded", "assessment", "interview", "offer", "rejected"):
        n = len({j["id"] for h, j in moved if h["status"] == s})
        if n:
            say(f"  {s}: {n}")
    tracks = {}
    for j in sent:
        tracks[j.get("track") or "other"] = tracks.get(j.get("track") or "other", 0) + 1
    for t, n in sorted(tracks.items()):
        say(f"  sent for {t}: {n}")
    scored = [j for j in sent if j.get("score_tailored")]
    if scored:
        say("  average score {:.1f} original, {:.1f} tailored".format(
            *(sum(j[k] for j in scored) / len(scored) for k in ("score_original", "score_tailored"))))
    gaps = {}
    for j in jobs:
        if j["found_on"] >= since:
            for m in j.get("missing_musts", []):
                gaps.setdefault(store.slug(m, 80), [m, 0])[1] += 1
    for m, n in sorted(gaps.values(), key=lambda x: -x[1])[:8]:
        say(f"  must-have you were missing: {m} ({n})")
    waiting = [j for j in jobs if j["status"] in ("ready", "held")]
    for j in waiting:
        say(f"  waiting ({j['status']}): {j['id']}  {j['company']}: {j['title']}"
            + (f"  [{j['status_note']}]" if j.get("status_note") else ""))


def dash(a):
    say(str(dashboard.build()))


def privacy(a):
    """Before anyone pushes: is any of the user's own data in files git would publish?"""
    if _ignored() is False:
        raise JobSearchError("Your private folder is not ignored by git. Do not push.")
    person = store.read_json(store.path("profile.json"), {"person": {}})["person"]
    needles = {str(v).strip().lower() for v in person.values() if len(str(v).strip()) > 5}
    r = subprocess.run(["git", "-C", str(store.REPO), "ls-files", "-co", "--exclude-standard", "-z"],
                       capture_output=True, text=True)
    if r.returncode:
        raise JobSearchError("This folder is not a git repository, so there is nothing to check.")
    hits = 0
    for f in filter(None, r.stdout.split("\0")):
        try:
            body = (store.REPO / f).read_text(encoding="utf-8").lower()
        except (UnicodeDecodeError, OSError):
            continue
        for n in needles:
            if n in body:
                hits += 1
                say(f"{f} contains your detail: {n}")
    say("Do not push until these are gone." if hits else "Nothing of yours is in the files git would publish.")
    return 1 if hits else 0


def parser():
    p = argparse.ArgumentParser(prog="python3 -m jobsearch", description="Your job search, on your computer.")
    s = p.add_subparsers(dest="cmd", required=True, metavar="command")

    def cmd(name, fn, text):
        c = s.add_parser(name, help=text, description=text)
        c.set_defaults(fn=fn)
        return c

    cmd("init", init, "create your private folder; keeps what is there")
    c = cmd("doctor", doctor, "what is still missing")
    c.add_argument("--json", action="store_true")
    c.add_argument("--online", action="store_true", help="also test the job boards")
    c = cmd("board", board, "companies to watch")
    c.add_argument("do", choices=["add", "list", "pause", "resume", "remove", "checked"])
    c.add_argument("company", nargs="?")
    c.add_argument("url", nargs="?")
    c.add_argument("--every", type=int, default=1, help="days between checks")
    c.add_argument("--found", type=int, help="with checked: new matches")
    c.add_argument("--problem", help="with checked: what could not be read")
    c = cmd("scan", scan, "read the boards that are due")
    c.add_argument("--all", action="store_true", help="also those not due yet")
    c.add_argument("--company")
    c = cmd("add", add, "save one opening by hand")
    for f in ("company", "title", "url"):
        c.add_argument("--" + f, required=True)
    c.add_argument("--posting", required=True, help="text file with the full posting, or - for standard input")
    c.add_argument("--location", default="")
    c.add_argument("--posted")
    c.add_argument("--source", default="by hand")
    c = cmd("list", list_, "jobs on file")
    c.add_argument("--status", nargs="+", choices=list(FLOW))
    c.add_argument("--json", action="store_true")
    cmd("show", show, "everything on one job").add_argument("id")
    cmd("score", score_, "score a job from its review.json").add_argument("id")
    c = cmd("status", status, "move a job")
    c.add_argument("id")
    c.add_argument("status", choices=list(FLOW))
    c.add_argument("--note")
    c.add_argument("--evidence")
    c.add_argument("--on", help="date applied, YYYY-MM-DD")
    c.add_argument("--next", help="next step")
    c.add_argument("--by", help="date of the next step")
    cmd("approve", approve, "record that the user approved sending").add_argument("ids", nargs="+")
    cmd("send-check", send_check, "may this one be sent now?").add_argument("id")
    cmd("factcheck", factcheck, "find claims that are not in your files").add_argument("id")
    cmd("docx", docx_, "make the Word file").add_argument("id", nargs="?")
    c = cmd("log", log, "record a daily run")
    for f in store.LOG_FIELDS[1:]:
        c.add_argument("--" + f, default="")
    cmd("report", report, "what happened lately").add_argument("--days", type=int, default=7)
    cmd("dashboard", dash, "build your private page")
    cmd("privacy-check", privacy, "check that nothing of yours would be published")
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    a = parser().parse_args(argv)
    try:
        return a.fn(a) or 0
    except JobSearchError as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 2
