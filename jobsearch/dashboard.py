"""One private HTML page, saved on the user's computer, with every job and its state."""
import json

from . import store

FIELDS = ("id", "company", "title", "track", "location", "url", "status", "status_note", "score_original",
          "score_tailored", "found_on", "applied_on", "next_step", "next_step_on", "updated")


def build():
    jobs = store.jobs()
    rows = sorted(({k: j.get(k) for k in FIELDS} for j in jobs.values()),
                  key=lambda r: r["updated"] or "", reverse=True)
    boards = [{k: c.get(k) for k in ("company", "url", "active", "every_days", "last_checked", "last_found", "problem")}
              for c in store.companies().values()]
    data = json.dumps({"jobs": rows, "companies": boards, "made": store.now()}, ensure_ascii=False)
    page = (store.TEMPLATES / "dashboard.html").read_text(encoding="utf-8")
    out = store.path("dashboard.html")
    store.write_text(out, page.replace("/*DATA*/null", data.replace("<", "\\u003c")))
    return out
