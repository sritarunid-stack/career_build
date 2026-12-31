"""Where one person's data lives, and safe reads and writes to it."""
import contextlib
import csv
import datetime as dt
import json
import os
import re
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TEMPLATES = REPO / "templates"


class JobSearchError(Exception):
    """A problem to show the user in plain words."""


def home():
    return Path(os.environ.get("JOBSEARCH_HOME") or REPO / "my").expanduser().resolve()


def path(*parts):
    return home().joinpath(*parts)


def today():
    return dt.date.today().isoformat()


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def read_json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except FileNotFoundError:
        if default is None:
            raise JobSearchError(f"{Path(p).name} is missing. Run the setup first.")
        return default
    except json.JSONDecodeError as e:
        raise JobSearchError(f"{p} is not valid JSON (line {e.lineno}: {e.msg}).")


def write_text(p, text):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, p)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def write_json(p, data):
    write_text(p, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


@contextlib.contextmanager
def lock(timeout=20, stale=120):
    """One writer at a time: agents may run side by side."""
    p = path(".lock")
    p.parent.mkdir(parents=True, exist_ok=True)
    end = time.time() + timeout
    while True:
        try:
            os.close(os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            with contextlib.suppress(OSError):
                if time.time() - p.stat().st_mtime > stale:
                    p.unlink()
                    continue
            if time.time() > end:
                raise JobSearchError(f"Another run is still writing. If none is, delete {p}.")
            time.sleep(0.05)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            p.unlink()


def profile():
    return read_json(path("profile.json"))


def jobs():
    return read_json(path("jobs.json"), {})


def companies():
    return read_json(path("companies.json"), {})


def slug(s, n=48):
    s = re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")
    return s[:n].rstrip("-") or "item"


def job_dir(job_id):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", job_id or ""):
        raise JobSearchError(f"Not a job id: {job_id}")
    return path("jobs", job_id)


def get_job(all_jobs, job_id):
    if job_id not in all_jobs:
        raise JobSearchError(f"No job with id {job_id}. Run: python3 -m jobsearch list")
    return all_jobs[job_id]


LOG_FIELDS = ["date", "found", "approved", "held", "skipped", "applied", "waiting", "limit", "notes"]


def append_log(row):
    p = path("logs", "daily.csv")
    p.parent.mkdir(parents=True, exist_ok=True)
    new = not p.exists()
    with open(p, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, LOG_FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in LOG_FIELDS})
