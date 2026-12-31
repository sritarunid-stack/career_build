import contextlib
import io
import json
import os
import re
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from jobsearch import boards, cli, match, score, store

PROFILE = {
    "person": {"name": "Alex Example", "email": "alex@example.com"},
    "tracks": [{"name": "Nurse manager", "titles": ["Nurse Manager", "Clinical Lead"], "exclude_titles": ["Assistant"]},
               {"name": "Data", "titles": ["Data Analyst"]}],
    "exclude_titles": ["Intern"], "exclude_companies": ["Old Employer"],
    "location": {"places": ["Texas", "TX"], "remote": True, "remote_regions": ["US", "United States"]},
    "pay": {"minimum": 90000, "currency": "USD"}, "max_age_days": 30,
    "apply": {"mode": "ask", "minimum_score": 4.0, "daily_limit": 1},
}
RESUME = "# Alex Example\n\n## Experience\n### Clinical Lead, Mercy Clinic, 2019 to 2024\n- Led 12 nurses and cut wait times by 18%\n" + "- Kept records in Epic\n" * 30
POSTING = "We need a nurse manager who leads a team. " * 12


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(args))
    return code, out.getvalue() + err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        env = mock.patch.dict(os.environ, {"JOBSEARCH_HOME": self.dir.name})
        env.start()
        self.addCleanup(env.stop)
        run("init")
        self.save(PROFILE)
        store.write_text(store.path("resume.md"), RESUME)

    def save(self, p):
        store.write_json(store.path("profile.json"), p)

    def add(self, title="Nurse Manager", url="https://example.com/jobs/1"):
        f = store.path("p.txt")
        f.write_text(POSTING)
        run("add", "--company", "Acme", "--title", title, "--url", url, "--location", "Austin, TX", "--posting", str(f))
        return cli.job_id("Acme", url)

    def review(self, i, tailored="strong", **extra):
        reqs = [{"text": f"Requirement {n}", "must": n < 2, "original": "partial", "evidence": "Led 12 nurses",
                 "tailored": tailored} for n in range(4)]
        store.write_json(store.job_dir(i) / "review.json", {"requirements": reqs, **extra})
        return run("score", i)

    def ready(self, url="https://example.com/jobs/1"):
        i = self.add(url=url, title="Nurse Manager " + url[-1])
        run("status", i, "approved")
        store.write_text(store.job_dir(i) / "resume.md", RESUME)
        self.review(i)
        self.assertEqual(run("status", i, "ready")[0], 0)
        return i


class Matching(unittest.TestCase):
    def test_titles(self):
        self.assertEqual(match.track_for("Senior Nurse-Manager, ICU", PROFILE), "Nurse manager")
        self.assertEqual(match.track_for("DATA ANALYST II", PROFILE), "Data")
        for t in ("Assistant Nurse Manager", "Data Analyst Intern", "Data Analysts Lead", "Chef"):
            self.assertIsNone(match.track_for(t, PROFILE), t)
        self.assertIsNotNone(match.track_for("Internal Data Analyst", PROFILE))

    def test_places(self):
        ok = [("Austin, TX", False), ("Remote", True), ("Remote - US", False), ("", False), ("3 Locations", False),
              ("Hybrid; Dallas, Texas", False), ("Remote, United States", True)]
        for loc, r in ok:
            self.assertTrue(match.place_ok(loc, r, PROFILE), loc)
        for loc, r in [("Berlin", False), ("Remote - Germany", False), ("London", True)]:
            self.assertFalse(match.place_ok(loc, r, PROFILE), loc)

    def test_pay(self):
        def top(t, c="USD"):
            return match.top_pay({"text": t}, c)
        self.assertEqual(top("Pay: $80,000 - $110,000 a year"), 110000)
        self.assertEqual(top("$95K–$120K"), 120000)
        self.assertEqual(top("$110,000.00 to $150,500.00 USD"), 150500)
        self.assertEqual(top("£50,000 - £60,000", "GBP"), 60000)
        for t in ("$25 - $40 an hour", "We raised $50 million", "no pay stated"):
            self.assertIsNone(top(t), t)
        p = {"company": "A", "title": "Data Analyst", "location": "TX"}
        self.assertEqual(match.why_not({**p, "text": "$60,000 - $80,000"}, PROFILE), "pay")
        self.assertIsNone(match.why_not({**p, "text": "$80,000 - $95,000"}, PROFILE))
        self.assertEqual(match.why_not({**p, "company": "Old Employer Inc"}, PROFILE), "company excluded")
        self.assertEqual(match.why_not({**p, "posted": "2020-01-01"}, PROFILE), "too old")


class Boards(unittest.TestCase):
    def test_detect(self):
        for url, want in {
            "https://boards.greenhouse.io/acme": ("greenhouse", "acme"),
            "https://job-boards.greenhouse.io/acme/jobs/12": ("greenhouse", "acme"),
            "https://boards.greenhouse.io/embed/job_board?for=acme": ("greenhouse", "acme"),
            "https://jobs.lever.co/acme/123": ("lever", "acme"),
            "https://jobs.ashbyhq.com/Acme%20Co": ("ashby", "Acme Co"),
            "https://jobs.smartrecruiters.com/Acme1/744": ("smartrecruiters", "Acme1"),
            "https://acme.wd5.myworkdayjobs.com/en-US/Careers": ("workday", "acme.wd5.myworkdayjobs.com/Careers"),
        }.items():
            self.assertEqual(boards.detect(url), dict(zip(("type", "token"), want)), url)
        for url in ("https://acme.com/careers", "https://jobs.lever.co.evil.com/acme"):
            self.assertIsNone(boards.detect(url), url)

    def test_text(self):
        self.assertEqual(boards.text("&lt;p&gt;Hi &amp;amp; bye&lt;/p&gt;&lt;ul&gt;&lt;li&gt;One&lt;/li&gt;&lt;/ul&gt;"),
                         "Hi & bye\n\n- One")

    def read(self, kind, token, answers):
        def fetch(url, body=None):
            for part, a in answers:
                if part in url:
                    return a(body) if callable(a) else a
            raise AssertionError(url)
        with mock.patch.object(boards, "fetch", fetch), mock.patch.object(boards, "PAUSE", 0):
            return [boards.complete(p) for p in boards.openings({"type": kind, "token": token}, ["Data Analyst"])]

    def test_readers(self):
        j, = self.read("greenhouse", "a", [("boards/a/jobs", {"jobs": [
            {"title": "T", "absolute_url": "u", "content": "&lt;b&gt;x&lt;/b&gt;", "location": {"name": "TX"}}]})])
        self.assertEqual((j["text"], j["location"]), ("x", "TX"))
        j, = self.read("lever", "a", [("postings/a", [
            {"text": "T", "hostedUrl": "u", "categories": {"allLocations": ["A", "B"]}, "workplaceType": "remote",
             "descriptionPlain": "d", "lists": [{"text": "Must", "content": "<li>y</li>"}], "createdAt": 1790000000000,
             "salaryRange": {"max": 5, "currency": "USD", "interval": "per-year-salary"}}])])
        self.assertTrue(j["remote"] and j["pay"]["yearly"] and "- y" in j["text"])
        self.assertEqual(j["location"], "A; B")
        j, = self.read("ashby", "a", [("job-board/a", {"jobs": [
            {"title": "T", "jobUrl": "u", "location": "NY", "isRemote": True, "workplaceType": "Hybrid",
             "secondaryLocations": [{"location": "LA"}], "descriptionPlain": "d", "compensation": {"compensationTiers": [
                 {"components": [{"compensationType": "Salary", "interval": "1 YEAR", "maxValue": 9, "currencyCode": "USD"}]}]}},
            {"title": "Hidden", "jobUrl": "h", "isListed": False}]})])
        self.assertEqual((j["remote"], j["location"], j["pay"]["max"]), (False, "NY; LA", 9))
        j, = self.read("smartrecruiters", "a", [
            ("postings/7", {"jobAd": {"sections": {"q": {"title": "Q", "text": "<p>z</p>"}}}}),
            ("postings?", {"totalFound": 1, "content": [{"id": 7, "name": "T", "location": {"city": "X", "country": "us"}}]})])
        self.assertEqual((j["text"], j["location"]), ("Q\nz", "X, us"))

    def test_workday_pages(self):
        def page(b):
            n = 20 if b["offset"] == 0 else 5
            return {"total": 25 if not b["offset"] else 0,
                    "jobPostings": [{"title": "T", "externalPath": f"/job/{b['offset'] + k}"} for k in range(n)]}
        out = self.read("workday", "osv-a.wd5.myworkdayjobs.com/C", [
            ("cxs/osv_a/C/jobs", page),
            ("/job/", {"jobPostingInfo": {"jobDescription": "<p>d</p>", "location": "TX", "startDate": "2026-01-02"}})])
        self.assertEqual((len(out), out[0]["text"], out[0]["location"]), (25, "d", "TX"))

    def test_changed_shape_is_reported(self):
        with self.assertRaises(store.JobSearchError):
            self.read("greenhouse", "a", [("boards", {"jobs": [{"nope": 1}]})])


class Flow(Base):
    def test_scan_saves_once_and_reports_failures(self):
        run("board", "add", "Acme", "https://jobs.lever.co/acme")
        run("board", "add", "Broken", "https://jobs.lever.co/broken")
        run("board", "add", "Odd Site", "https://odd.example/careers")

        def openings(b, terms):
            if b["token"] == "broken":
                raise store.JobSearchError("slow down")
            for n, t in enumerate(("Data Analyst", "Data Analyst", "Chef")):
                yield {"title": t, "url": f"https://jobs.lever.co/acme/{n}", "location": "TX", "text": POSTING}
        with mock.patch.object(boards, "openings", openings):
            _, out = run("scan")
            self.assertIn("Acme: 1 new; left out 1 title", out)
            self.assertIn("PROBLEM: slow down", out)
            self.assertIn("Odd Site  https://odd.example/careers", out)
            _, again = run("scan", "--all")
            self.assertIn("Acme: 0 new", again)
        self.assertIsNone(store.companies()["broken"].get("last_checked"))

    def test_added_by_hand_once(self):
        i = self.add()
        self.assertIn("Already on file", run("add", "--company", "Acme", "--title", "X", "--url",
                                             "https://example.com/jobs/1?utm_source=a", "--posting", str(store.path("p.txt")))[1])
        self.assertEqual(list(store.jobs()), [i])

    def test_score_needs_evidence_and_does_the_sum(self):
        i = self.add()
        self.review(i)
        j = store.jobs()[i]
        self.assertEqual((j["score_original"], j["score_tailored"]), (3.0, 5.0))
        store.write_json(store.job_dir(i) / "review.json", {"requirements": [
            {"text": "a", "must": True, "original": "strong"}] * 3})
        code, out = run("score", i)
        self.assertEqual(code, 2)
        self.assertIn("without evidence", out)

    def test_nothing_goes_out_without_the_checks(self):
        i = self.add()
        self.assertEqual(run("status", i, "applied", "--evidence", "x")[0], 2)
        run("status", i, "approved")
        self.assertIn("no tailored resume", run("status", i, "ready")[1])
        store.write_text(store.job_dir(i) / "resume.md", RESUME.replace("18%", "45%"))
        self.review(i)
        self.assertIn("not in your files", run("status", i, "ready")[1])
        store.write_text(store.job_dir(i) / "resume.md", RESUME)
        self.review(i, blockers=["Needs a license"])
        self.assertIn("license", run("status", i, "ready")[1])
        self.review(i, tailored="partial")
        self.assertIn("under your 4.0", run("status", i, "ready")[1])
        self.review(i)
        self.assertEqual(run("status", i, "ready")[0], 0)
        self.assertIn("not approved", run("send-check", i)[1])
        run("approve", i)
        self.assertEqual(run("send-check", i)[0], 0)
        self.assertEqual(run("status", i, "applied")[0], 2)
        self.assertEqual(run("status", i, "applied", "--evidence", "Thank you for applying")[0], 0)

    def test_change_after_approval_blocks_sending(self):
        i = self.ready()
        run("approve", i)
        store.write_text(store.job_dir(i) / "resume.md", RESUME + "\n- Led nurses\n")
        self.assertIn("changed after it was scored", run("send-check", i)[1])
        self.review(i)
        self.assertIn("not approved", run("send-check", i)[1])
        run("approve", i)
        self.assertEqual(run("send-check", i)[0], 0)

    def test_daily_limit_and_auto(self):
        a, b = self.ready("https://example.com/jobs/1"), self.ready("https://example.com/jobs/2")
        self.save({**PROFILE, "apply": {**PROFILE["apply"], "mode": "auto"}})
        self.assertEqual(run("send-check", a)[0], 0)
        run("status", a, "applied", "--evidence", "ok")
        self.assertIn("limit of 1", run("send-check", b)[1])

    def test_doctor(self):
        self.assertEqual(run("doctor")[0], 0)
        self.save({**PROFILE, "tracks": []})
        self.assertIn("no role tracks", run("doctor")[1])

    def test_init_keeps_files(self):
        run("init")
        self.assertEqual(store.profile()["person"]["name"], "Alex Example")

    def test_ids_cannot_leave_the_folder(self):
        for bad in ("../x", "/etc", "a/b", ""):
            with self.assertRaises(store.JobSearchError):
                store.job_dir(bad)

    def test_documents(self):
        i = self.ready()
        _, out = run("docx", i)
        with zipfile.ZipFile(out.strip()) as z:
            self.assertIn("cut wait times by 18%", z.read("word/document.xml").decode())
        jobs = store.jobs()
        jobs[i]["title"] = "</script><b>x"
        store.write_json(store.path("jobs.json"), jobs)
        page = Path(run("dashboard")[1].strip()).read_text(encoding="utf-8")
        self.assertEqual(page.count("</script>"), 1)
        self.assertIn("sent", run("report")[1])
        run("log", "--found", "3", "--notes", "ok")
        self.assertIn(",3,", store.path("logs", "daily.csv").read_text())


class FactCheck(unittest.TestCase):
    def test_finds_inventions_only(self):
        src = ["Led 12 nurses at Mercy Clinic. Budget of $1,200,000. Used Epic and Excel. Cut waits 18%."]
        ok = "## Work History\n- Cut waits 18% leading 12 nurses\n- Tracked a $1,200,000 budget in Excel\n"
        self.assertEqual(score.fact_check(ok, src), [])
        bad = score.fact_check("- Led 40 nurses using Tableau and cut waits by 18%", src)
        self.assertEqual(len(bad), 2)


class Repo(unittest.TestCase):
    def test_every_agent_and_skill_is_usable(self):
        root = store.REPO
        files = list((root / ".claude/agents").glob("*.md")) + list((root / ".claude/skills").glob("*/SKILL.md"))
        self.assertEqual(len(files), 10)
        known = set(cli.parser()._subparsers._group_actions[0].choices)
        for f in files + [root / "CLAUDE.md", root / "README.md", root / "rules/RULES.md"]:
            body = f.read_text(encoding="utf-8")
            if f.parent != root and f.parent.name != "rules":
                name = re.search(r"^name: (.+)$", body, re.M).group(1)
                self.assertIn(name, (f.stem, f.parent.name))
                self.assertIn("description: ", body)
            for c in re.findall(r"-m jobsearch ([a-z][\w-]*)", body):
                self.assertIn(c, known, f)
        for p in re.findall(r"`((?:\.claude|rules|templates)/[\w./-]+\.\w+)`", (root / "CLAUDE.md").read_text()):
            self.assertTrue((root / p).exists(), p)

    def test_template_starts_empty(self):
        p = json.loads((store.TEMPLATES / "profile.example.json").read_text())
        self.assertFalse(any(p["person"].values()) or p["tracks"])
        self.assertEqual(p["apply"]["mode"], "ask")


if __name__ == "__main__":
    unittest.main()
