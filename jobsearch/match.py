"""Decide which openings are worth reading, from the user's own profile."""
import datetime as dt
import re

ARRANGEMENT = re.compile(r"\b(fully|remote|hybrid|on-?site|in-?office|anywhere|work from home|wfh)\b|[^\w]+", re.I)
VAGUE_PLACE = re.compile(r"^\s*(\d+\s+locations?|multiple locations?|various.*)?\s*$", re.I)
SYMBOL = {"USD": "$", "CAD": "$", "AUD": "$", "GBP": "£", "EUR": "€", "INR": "₹"}


def has(phrase, text):
    """Whole-word, case-insensitive, any spacing or punctuation between words."""
    words = re.findall(r"\w+", phrase)
    if not words:
        return False
    return re.search(r"(?<!\w)" + r"[\W_]+".join(map(re.escape, words)) + r"(?!\w)", text or "", re.I) is not None


def track_for(title, profile):
    """The first role track that wants this title, or None."""
    if any(has(x, title) for x in profile.get("exclude_titles", [])):
        return None
    for t in profile.get("tracks", []):
        if any(has(x, title) for x in t.get("titles", [])) and not any(
            has(x, title) for x in t.get("exclude_titles", [])
        ):
            return t["name"]
    return None


def place_ok(location, remote, profile):
    """Unknown places pass: a reviewer reads the posting before anything is decided."""
    loc = profile.get("location", {})
    places = loc.get("places", [])
    text = location or ""
    is_remote = bool(remote) or has("remote", text)
    if is_remote:
        if not loc.get("remote", True):
            return False
        rest = ARRANGEMENT.sub(" ", text).strip()
        regions = loc.get("remote_regions", [])
        return not rest or not regions or any(has(p, text) for p in regions + places)
    if loc.get("remote_only"):
        return VAGUE_PLACE.match(text) is not None
    return not places or VAGUE_PLACE.match(text) is not None or any(has(p, text) for p in places)


def _amount(s):
    s = s.lower().replace(",", "").replace(" ", "")
    return float(s[:-1]) * 1000 if s.endswith("k") else float(s)


def top_pay(posting, currency):
    """Highest yearly pay the posting states in the user's currency, or None."""
    p = posting.get("pay")
    if p:
        return p.get("max") if p.get("currency") == currency and p.get("yearly") else None
    sym = SYMBOL.get(currency)
    if not sym:
        return None
    num = r"(\d{1,3}(?:,\d{2,3})+|\d{2,7}(?:\.\d+)?\s?[kK]?)(?:\.\d\d)?"
    s = re.escape(sym)
    tops = []
    for a, b in re.findall(rf"{s}\s?{num}\s*(?:[A-Z]{{3}}\s*)?(?:-|–|—|to|and)\s*(?:[A-Z]{{3}}\s*)?{s}?\s?{num}",
                           posting.get("text", "")):
        lo, hi = _amount(a), _amount(b)
        if lo < 1000 <= hi and hi >= 10000 and a.isdigit():
            lo *= 1000
        if 10000 <= lo <= hi < 1e8:
            tops.append(hi)
    return max(tops) if tops else None


def age_days(posted):
    try:
        return (dt.date.today() - dt.date.fromisoformat(str(posted)[:10])).days
    except ValueError:
        return None


def why_not(posting, profile):
    """A reason to leave this opening out, or None. Title and place come first: they need no posting text."""
    if any(has(c, posting["company"]) for c in profile.get("exclude_companies", [])):
        return "company excluded"
    if not track_for(posting["title"], profile):
        return "title"
    if not place_ok(posting.get("location"), posting.get("remote"), profile):
        return "place"
    age, limit = age_days(posting.get("posted")), profile.get("max_age_days")
    if limit and age is not None and age > limit:
        return "too old"
    pay = profile.get("pay", {})
    if pay.get("minimum"):
        top = top_pay(posting, pay.get("currency", "USD"))
        if top is not None and top < pay["minimum"]:
            return "pay"
    return None
