"""Turn a reviewer's line-by-line reading into a score, and decide what may be sent.

The reviewer judges each requirement and quotes its evidence. The arithmetic is done here,
so the same reading always gives the same score.
"""
import hashlib
import re

from . import store
from .store import JobSearchError

LEVELS = {"strong": 1.0, "partial": 0.5, "missing": 0.0}


def _total(reqs, key):
    weight = sum(2 if r["must"] else 1 for r in reqs)
    got = sum((2 if r["must"] else 1) * LEVELS[r[key]] for r in reqs)
    return round(1 + 4 * got / weight, 1)


def check(card):
    reqs = card.get("requirements")
    if not isinstance(reqs, list) or len(reqs) < 3:
        raise JobSearchError("The review needs at least 3 requirements taken from the posting.")
    for i, r in enumerate(reqs, 1):
        if not r.get("text") or not isinstance(r.get("must"), bool):
            raise JobSearchError(f"Requirement {i} needs a text, and must: true or false.")
        for k in ("original", "tailored"):
            if k == "tailored" and k not in r:
                continue
            if r.get(k) not in LEVELS:
                raise JobSearchError(f"Requirement {i}: {k} must be strong, partial or missing.")
            if r[k] != "missing" and not str(r.get("evidence", "")).strip():
                raise JobSearchError(f"Requirement {i} is marked {r[k]} without evidence from the resume.")
    tailored = [("tailored" in r) for r in reqs]
    if any(tailored) and not all(tailored):
        raise JobSearchError("Score the tailored resume on every requirement, or on none.")
    return reqs, all(tailored)


def resume_mark(job):
    """Changes whenever the tailored resume does, so a score or an approval covers only what was looked at."""
    p = store.job_dir(job["id"]) / "resume.md"
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.exists() else None


def apply(job, card):
    reqs, has_tailored = check(card)
    job["score_original"] = _total(reqs, "original")
    job["score_tailored"] = _total(reqs, "tailored") if has_tailored else None
    job["scored_resume"] = resume_mark(job) if has_tailored else None
    job["blockers"] = [str(b) for b in card.get("blockers", []) if b]
    job["missing_musts"] = [r["text"] for r in reqs if r["must"] and r.get("tailored", r["original"]) == "missing"]
    job["questions"] = [str(q) for q in card.get("questions", []) if q]


# ---- fact check -------------------------------------------------------------

NUMBER = re.compile(r"(?<![\w.])[$€£₹]?\d[\d,]*(?:\.\d+)?\s?(?:%|[kKmMbB]\b|\+)?")
NAME = re.compile(r"\b[A-Z][\w&.+#-]*(?:\s+[A-Z][\w&.+#-]*)*")


def _num(s):
    return re.sub(r"[\s,+]", "", s).lower().rstrip(".")


def _plain(s):
    return re.sub(r"[*_`#>|]|^\s*[-•]\s*", " ", s, flags=re.M)


def fact_check(resume, sources):
    """Numbers and mid-sentence names in a tailored resume that the person's own files do not contain.

    It cannot judge meaning. It catches invented figures, tools and employers; an agent still reads the rest.
    """
    src = _plain("\n".join(sources))
    known, low = {_num(n) for n in NUMBER.findall(src)}, src.lower()
    issues = []
    resume = re.sub(r"^##\s.*$", "", resume, flags=re.M)  # section headings are not claims
    for line in _plain(resume).splitlines():
        for n in NUMBER.findall(line):
            if _num(n) not in known:
                issues.append(f"number not in your files: {n.strip()}  (in: {line.strip()[:90]})")
        for m in NAME.finditer(line):
            words = m.group().rstrip(".").split()
            before = line[: m.start()].rstrip()
            if not before or before[-1] in ".:!?":
                words = words[1:]  # sentence case, not a name
            for w in words:
                w = w.strip(".,-")
                if len(w) > 1 and not re.search(rf"(?<!\w){re.escape(w.lower())}(?!\w)", low):
                    issues.append(f"name not in your files: {w}  (in: {line.strip()[:90]})")
    return list(dict.fromkeys(issues))


def sources():
    out = []
    for name in ("resume.md", "experience.md"):
        p = store.path(name)
        if p.exists():
            out.append(p.read_text(encoding="utf-8"))
    out += [p.read_text(encoding="utf-8") for p in sorted(store.path("resumes").glob("*.md"))]
    if not out:
        raise JobSearchError("There is no resume.md to check against. Run the setup first.")
    prof = store.profile()
    return out + [" ".join(str(v) for v in prof.get("person", {}).values())]


# ---- what may be sent -------------------------------------------------------

def why_not_ready(job, profile):
    """Every reason this application may not be prepared for sending."""
    d, why = store.job_dir(job["id"]), []
    floor = profile.get("apply", {}).get("minimum_score", 4.0)
    if job.get("score_tailored") is None:
        why.append("the tailored resume has not been scored")
    elif job["score_tailored"] < floor:
        why.append(f"the tailored resume scores {job['score_tailored']}, under your {floor}")
    if job.get("blockers"):
        why.append("blocker: " + "; ".join(job["blockers"]))
    if job.get("questions"):
        why.append("waiting for your answer: " + "; ".join(job["questions"]))
    resume = d / "resume.md"
    if not resume.exists():
        why.append("there is no tailored resume")
    else:
        if job.get("score_tailored") is not None and job.get("scored_resume") != resume_mark(job):
            why.append("the tailored resume changed after it was scored")
        found = fact_check(resume.read_text(encoding="utf-8"), sources())
        if found:
            why.append(f"{len(found)} claim(s) in the resume are not in your files; run factcheck {job['id']}")
    return why


def why_not_send(job, profile, jobs):
    why = why_not_ready(job, profile)
    if job["status"] != "ready":
        why.insert(0, f"its status is {job['status']}, not ready")
    rules = profile.get("apply", {})
    if rules.get("mode", "ask") != "auto" and (job.get("user_ok") or {}).get("resume") != resume_mark(job):
        why.append("you have not approved sending it")
    cap = rules.get("daily_limit")
    if cap and sum(j.get("applied_on") == store.today() for j in jobs.values()) >= cap:
        why.append(f"your limit of {cap} a day is reached")
    return why
