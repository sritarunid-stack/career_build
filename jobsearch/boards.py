"""Read public job boards. Read-only: nothing here signs in or applies."""
import datetime as dt
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import __version__
from .store import JobSearchError

UA = f"career_build/{__version__} (personal job search)"
PAUSE = 0.4
PATTERNS = [
    ("greenhouse", r"^(?:job-)?boards(?:-api)?(?:\.eu)?\.greenhouse\.io$", r"^/(?:v1/boards/)?([\w-]+)"),
    ("lever", r"^(?:jobs|api)\.lever\.co$", r"^/(?:v0/postings/)?([\w.-]+)"),
    ("ashby", r"^(?:jobs|api)\.ashbyhq\.com$", r"^/(?:posting-api/job-board/)?([^/]+)"),
    ("smartrecruiters", r"^(?:jobs|careers|api)\.smartrecruiters\.com$", r"^/(?:v1/companies/)?([\w-]+)"),
]


def detect(url):
    """{'type', 'token'} for a board this engine can read, or None."""
    u = urllib.parse.urlsplit(url if "://" in url else "https://" + url)
    host = (u.hostname or "").lower()
    if host.endswith(".myworkdayjobs.com"):
        parts = [p for p in u.path.split("/") if p]
        if parts[:2] == ["wday", "cxs"]:
            parts = parts[3:]
        elif parts and re.fullmatch(r"[a-z]{2}-[A-Z]{2}", parts[0]):
            parts = parts[1:]
        return {"type": "workday", "token": f"{host}/{parts[0]}"} if parts else None
    if host in ("boards.greenhouse.io", "job-boards.greenhouse.io") and u.path.startswith("/embed"):
        token = urllib.parse.parse_qs(u.query).get("for", [""])[0]
        return {"type": "greenhouse", "token": token} if re.fullmatch(r"[\w-]+", token) else None
    for kind, hosts, path in PATTERNS:
        m = re.match(path, u.path)
        if re.match(hosts, host) and m:
            return {"type": kind, "token": urllib.parse.unquote(m.group(1))}
    return None


def fetch(url, body=None):
    headers = {"User-Agent": UA, "Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    host = urllib.parse.urlsplit(url).hostname
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise JobSearchError("the board was not found; check its address")
        if e.code == 429:
            raise JobSearchError("the site asked us to slow down; try again later")
        raise JobSearchError(f"{host} answered with error {e.code}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise JobSearchError(f"could not reach {host} ({getattr(e, 'reason', e)})")
    except ValueError:
        raise JobSearchError(f"{host} did not return job data")


def text(s):
    """HTML, escaped or not, to readable plain text."""
    s = s or ""
    if "&lt;" in s:
        s = html.unescape(s)
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", s)
    s = re.sub(r"(?i)<li\b[^>]*>", "\n- ", s)
    s = re.sub(r"(?i)<(br|/p|/div|/h\d|/ul|/ol|/tr)\b[^>]*>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    return re.sub(r"\s*\n\s*\n\s*", "\n\n", re.sub(r" ?\n ?", "\n", s)).strip()


def _q(s):
    return urllib.parse.quote(str(s), safe="")


def _ms(v):
    return dt.datetime.fromtimestamp(v / 1000, dt.timezone.utc).date().isoformat() if v else None


def greenhouse(token, _searches):
    for j in fetch(f"https://boards-api.greenhouse.io/v1/boards/{_q(token)}/jobs?content=true").get("jobs", []):
        yield {
            "title": j["title"], "url": j["absolute_url"], "text": text(j.get("content")),
            "location": (j.get("location") or {}).get("name", ""),
            "posted": j.get("first_published"),
        }


def lever(token, _searches):
    skip = 0
    while True:
        page = fetch(f"https://api.lever.co/v0/postings/{_q(token)}?mode=json&limit=100&skip={skip}")
        for j in page:
            c, pay = j.get("categories") or {}, j.get("salaryRange")
            body = [j.get("descriptionPlain") or text(j.get("description"))]
            body += [f"{x.get('text', '')}\n{text(x.get('content'))}" for x in j.get("lists") or []]
            body.append(j.get("additionalPlain") or text(j.get("additional")))
            yield {
                "title": j["text"], "url": j["hostedUrl"], "text": "\n\n".join(b for b in body if b),
                "location": "; ".join(c.get("allLocations") or [c.get("location") or ""]),
                "remote": j.get("workplaceType") == "remote", "posted": _ms(j.get("createdAt")),
                "pay": pay and {"max": pay.get("max"), "currency": pay.get("currency"),
                                "yearly": "year" in str(pay.get("interval"))},
            }
        if len(page) < 100:
            return
        skip += 100
        time.sleep(PAUSE)


def ashby(token, _searches):
    data = fetch(f"https://api.ashbyhq.com/posting-api/job-board/{_q(token)}?includeCompensation=true")
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        pay = None
        comp = j.get("compensation") or {}
        parts = [c for t in comp.get("compensationTiers") or [] for c in t.get("components") or []]
        for c in parts or comp.get("summaryComponents") or []:
            if c.get("compensationType") == "Salary" and c.get("maxValue"):
                pay = {"max": c["maxValue"], "currency": c.get("currencyCode"),
                       "yearly": "YEAR" in str(c.get("interval"))}
        places = [j.get("location") or ""] + [x.get("location", "") for x in j.get("secondaryLocations") or []]
        yield {
            "title": j["title"], "url": j["jobUrl"], "posted": j.get("publishedAt"), "pay": pay,
            "text": j.get("descriptionPlain") or text(j.get("descriptionHtml")),
            "location": "; ".join(p for p in places if p),
            "remote": j["workplaceType"].lower() == "remote" if j.get("workplaceType") else bool(j.get("isRemote")),
        }


def smartrecruiters(token, _searches):
    base, offset = f"https://api.smartrecruiters.com/v1/companies/{_q(token)}/postings", 0
    while True:
        page = fetch(f"{base}?limit=100&offset={offset}")
        items = page.get("content", [])
        for j in items:
            loc = j.get("location") or {}
            yield {
                "title": j["name"], "url": f"https://jobs.smartrecruiters.com/{_q(token)}/{j['id']}",
                "location": loc.get("fullLocation") or ", ".join(
                    str(loc[k]) for k in ("city", "region", "country") if loc.get(k)),
                "remote": bool(loc.get("remote")), "posted": j.get("releasedDate"),
                "detail": lambda i=j["id"]: _smart_text(fetch(f"{base}/{_q(i)}")),
            }
        offset += len(items)
        if not items or offset >= page.get("totalFound", 0):
            return
        time.sleep(PAUSE)


def _smart_text(d):
    s = (d.get("jobAd") or {}).get("sections") or {}
    return "\n\n".join(f"{v.get('title', '')}\n{text(v.get('text'))}" for v in s.values() if v.get("text"))


def workday(token, searches):
    host, site = token.split("/", 1)
    tenant = host.split(".")[0].replace("-", "_")  # the host cannot hold the underscore the id may have
    base = f"https://{host}/wday/cxs/{_q(tenant)}/{_q(site)}"
    seen = set()
    for term in searches or [""]:
        offset = total = 0
        while offset <= total and offset < 200:
            page = fetch(f"{base}/jobs", {"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": term})
            items = page.get("jobPostings", [])
            total = max(total, page.get("total") or 0)  # later pages can report 0
            for j in items:
                p = j.get("externalPath")
                if not p or p in seen:
                    continue
                seen.add(p)
                yield {
                    "title": j.get("title", ""), "url": f"https://{host}/{site}{p}",
                    "location": j.get("locationsText", ""), "posted": None,
                    "detail": lambda p=p: _workday_text(fetch(base + p)),
                }
            offset += 20
            time.sleep(PAUSE)
            if len(items) < 20:
                break


def _workday_text(d):
    i = d.get("jobPostingInfo") or {}
    places = [i.get("location")] + (i.get("additionalLocations") or [])
    return {"text": text(i.get("jobDescription")), "posted": i.get("startDate"),
            "location": "; ".join(p for p in places if p)}


READERS = {f.__name__: f for f in (greenhouse, lever, ashby, smartrecruiters, workday)}


def openings(board, searches):
    try:
        yield from READERS[board["type"]](board["token"], searches)
    except (KeyError, TypeError, AttributeError) as e:
        raise JobSearchError(f"the board sent data in a shape this version does not know ({e!r})")


def complete(posting):
    """Fetch the full text where the list did not carry it."""
    get = posting.pop("detail", None)
    if get:
        time.sleep(PAUSE)
        d = get()
        posting.update({k: v for k, v in d.items() if v} if isinstance(d, dict) else {"text": d})
    return posting
