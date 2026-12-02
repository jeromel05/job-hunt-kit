#!/usr/bin/env python3
"""Fetch every company job board in scan/companies.toml and write one snapshot.

The scan routine can only reach the web through WebFetch, which summarises pages with a small model,
cuts them off around 100k characters, obeys robots.txt and gets rate-limited. This script does the
mechanical part with plain HTTP instead: it reads each board's full feed (JSON/XML APIs, sitemaps,
job pages) and lists every open job, so the routine only has to compare and judge.

  python3 scan/fetch_jobs.py                      # all companies -> scan/snapshot/jobs.json
  python3 scan/fetch_jobs.py --only "Prior Labs"  # one company, printed, nothing written
  python3 scan/fetch_jobs.py --out other.json
  python3 scan/fetch_jobs.py --check "Brand Designer"   # would this title pass scan/filters.toml?

Which titles count as relevant and which locations as nearby: scan/filters.toml.

Standard library only (Python 3.11+ for tomllib).
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import html
import json
import pathlib
import re
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

HERE = pathlib.Path(__file__).resolve().parent
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"

# What counts as relevant (job titles) and nearby (locations) lives in filters.toml, so each user can set
# their own. The routine still judges fit; this only decides which jobs are listed for it in full.
FILTERS = tomllib.loads((HERE / "filters.toml").read_text())
RELEVANT = re.compile(FILTERS["titles"]["relevant"], re.I)
EXCLUDE = re.compile(FILTERS["titles"]["exclude"], re.I)


# ---------- HTTP ----------
def http(url, data=None, headers=None, tries=3):
    hdrs = {"User-Agent": UA, "Accept-Language": "en,de;q=0.8", **(headers or {})}
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=hdrs)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt + 1 < tries:
                time.sleep(3 * (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {e.code}") from None
        except Exception as e:  # URLError, timeouts, SSL EOF, IncompleteRead: transient, retry
            if attempt + 1 < tries:
                time.sleep(3 * (attempt + 1))
                continue
            raise RuntimeError(f"{type(e).__name__}: {getattr(e, 'reason', e)}") from None


def get_json(url, **kw):
    return json.loads(http(url, **kw))


def job(id_, title, location="", url="", posted="", desc=""):
    return {"id": str(id_), "title": " ".join(str(title).split()), "location": " ".join(str(location or "").split()),
            "url": url, "posted": (posted or "")[:10], "description": desc or ""}


def text(htm, limit=2500):
    """Plain-text excerpt of an HTML (or already plain) job description."""
    t = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", htm or "", flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"[ \t\xa0]+", " ", t)
    t = re.sub(r"\s*\n\s*", "\n", t).strip()
    return t[:limit] + (" …" if len(t) > limit else "")


def ms_date(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%d") if ms else ""


# ---------- adapters: each returns (feed_url, [job, ...]) ----------
def ashby(c):
    u = f"https://api.ashbyhq.com/posting-api/job-board/{c['board']}"
    jobs = get_json(u)["jobs"]
    return u, [job(j["id"], j["title"], ", ".join([j.get("location") or ""] + [s.get("location", "") for s in j.get("secondaryLocations", [])]).strip(", "),
                   j.get("jobUrl"), j.get("publishedAt"), j.get("descriptionPlain")) for j in jobs if j.get("isListed", True)]


def greenhouse(c):
    u = f"https://boards-api.greenhouse.io/v1/boards/{c['board']}/jobs"
    return u, [job(j["id"], j["title"], (j.get("location") or {}).get("name"), j.get("absolute_url"),
                   j.get("first_published") or j.get("updated_at"), html.unescape(j.get("content") or ""))
               for j in get_json(u + "?content=true")["jobs"]]


def lever(c):
    host = "api.eu.lever.co" if c.get("eu") else "api.lever.co"
    u = f"https://{host}/v0/postings/{c['company']}?mode=json"
    return u, [job(j["id"], j["text"], (j.get("categories") or {}).get("location"), j.get("hostedUrl"), ms_date(j.get("createdAt")),
                   "\n".join([j.get("descriptionPlain") or ""] + [f"{x.get('text')}: {text(x.get('content'))}" for x in j.get("lists", [])]))
               for j in get_json(u)]


def personio(c):
    tld = c.get("tld", "de")
    u = f"https://{c['sub']}.jobs.personio.{tld}/xml?language=en"
    root = ET.fromstring(http(u))
    out = []
    for p in root.iter("position"):
        pid = p.findtext("id")
        desc = "\n".join(f"{d.findtext('name')}: {d.findtext('value')}" for d in p.iter("jobDescription"))
        out.append(job(pid, p.findtext("name"), p.findtext("office"), f"https://{c['sub']}.jobs.personio.{tld}/job/{pid}", p.findtext("createdAt"), desc))
    return u, out


def workable(c):
    u = f"https://apply.workable.com/api/v1/widget/accounts/{c['account']}"
    return u, [job(j["shortcode"], j["title"], ", ".join(x for x in (j.get("city"), j.get("country")) if x) + (" (remote)" if j.get("telecommuting") else ""),
                   j.get("url") or f"https://apply.workable.com/{c['account']}/j/{j['shortcode']}", j.get("published_on"))
               for j in get_json(u)["jobs"]]


def recruitee(c):
    u = f"https://{c['sub']}.recruitee.com/api/offers/"
    return u, [job(j["id"], j["title"], j.get("location"), j.get("careers_url"), j.get("published_at"),
                   (j.get("description") or "") + (j.get("requirements") or "")) for j in get_json(u)["offers"]]


def smartrecruiters(c):
    out, offset = [], 0
    while True:
        u = f"https://api.smartrecruiters.com/v1/companies/{c['company']}/postings?limit=100&offset={offset}"
        d = get_json(u)
        for j in d["content"]:
            loc = j.get("location") or {}
            out.append(job(j["id"], j["name"], ", ".join(x for x in (loc.get("city"), loc.get("country")) if x),
                           f"https://jobs.smartrecruiters.com/{c['company']}/{j['id']}", j.get("releasedDate")))
        offset += 100
        if offset >= d.get("totalFound", 0):
            return u.split("?")[0], out


def teamtailor(c):
    u = f"https://{c['sub']}.teamtailor.com/jobs.rss"
    root = ET.fromstring(http(u))
    out = []
    for it in root.iter("item"):
        link = it.findtext("link") or ""
        m = re.search(r"/jobs/(\d+)", link)
        loc = " ".join(x.text or "" for x in it.iter() if x.tag.endswith("city") or x.tag.endswith("location"))
        posted = ""
        if it.findtext("pubDate"):
            try:
                posted = dt.datetime.strptime(it.findtext("pubDate")[:16], "%a, %d %b %Y").strftime("%Y-%m-%d")
            except ValueError:
                pass
        out.append(job(m.group(1) if m else link, it.findtext("title"), loc, link, posted, it.findtext("description")))
    return u, out


def pinpoint(c):
    u = f"https://{c['sub']}.pinpointhq.com/postings.json"
    return u, [job(j["id"], j["title"], (j.get("location") or {}).get("name"), j.get("url"), "", j.get("description"))
               for j in get_json(u)["data"]]


def workday_date(s):
    """Workday says "Posted Today", "Posted Yesterday", "Posted 5 Days Ago" or "Posted 30+ Days Ago"."""
    s = (s or "").lower()
    days = 0 if "today" in s else 1 if "yesterday" in s else int(m.group(1)) if (m := re.search(r"(\d+)", s)) else None
    if days is None:
        return ""
    return (dt.date.today() - dt.timedelta(days=days)).isoformat() + ("+" if "+" in s else "")


def workday(c):
    base = f"https://{c['host']}/wday/cxs/{c['tenant']}/{c['site']}/jobs"
    seen = {}
    for q in c.get("search", [""]):
        offset = 0
        while True:
            body = json.dumps({"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": q}).encode()
            d = get_json(base, data=body, headers={"Content-Type": "application/json", "Accept": "application/json"})
            for p in d.get("jobPostings", []):
                path = p.get("externalPath", "")
                jid = (p.get("bulletFields") or [path.rsplit("_", 1)[-1]])[0]
                seen[jid] = job(jid, p.get("title"), p.get("locationsText"), f"https://{c['host']}/en-US/{c['site']}{path}",
                                workday_date(p.get("postedOn")))
            offset += 20
            if offset >= min(d.get("total", 0), 200):
                break
    return base + " (search: " + ", ".join(c.get("search", [])) + ")", list(seen.values())


def sitemap(c):
    """Career sites that list every job in sitemap.xml. c['job'] is a regex with named groups id and title;
    the default fits SAP SuccessFactors sites (/job/<Location>-<Title>/<id>/)."""
    u = c["url"]
    pat = re.compile(c.get("job", r"/job/(?P<title>[^/]+)/(?P<id>\d+)/?$"))
    out = []
    for loc in re.findall(r"<loc>([^<]+)</loc>", http(u)):
        loc = html.unescape(loc)
        m = pat.search(loc)
        if m:
            title = urllib.parse.unquote(m.group("title")).replace("-", " ")
            out.append(job(m.group("id"), title, "", loc))
    return u, out


def join(c):
    u = f"https://join.com/companies/{c['slug']}"
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', http(u), re.S)
    items = json.loads(m.group(1))["props"]["pageProps"]["pageData"]["jobs"]["items"]
    out = []
    for j in items:
        city = (j.get("city") or {}).get("cityName") if isinstance(j.get("city"), dict) else j.get("city")
        out.append(job(j["id"], j["title"], city or "", f"https://join.com/companies/{c['slug']}/{j['id']}-{j.get('idParam') or ''}".rstrip("-"),
                       j.get("createdAt")))
    return u, out


def html_links(c):
    """Generic: every link on the page that matches c['link'], with its link text as title."""
    u = c["url"]
    page = http(u)
    out = {}
    for m in re.finditer(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page, re.S | re.I):
        href = urllib.parse.urljoin(u, html.unescape(m.group(1)))
        if re.fullmatch(c["link"], href.split("?")[0].rstrip("/")):
            text = re.sub(r"<[^>]+>", " ", m.group(2))
            text = " ".join(html.unescape(text).split())
            if text and (href not in out or len(text) > len(out[href]["title"])):
                out[href] = job(href.rstrip("/").rsplit("/", 1)[-1], text, "", href)
    return u, list(out.values())


# Feeds that list every open job: a tracked id missing from them means the job is gone. Workday (keyword
# search), sitemaps and HTML pages can be partial, so a missing id there needs a second signal.
COMPLETE = {"ashby", "greenhouse", "lever", "personio", "workable", "recruitee", "smartrecruiters", "teamtailor", "pinpoint", "join"}

ADAPTERS = {"ashby": ashby, "greenhouse": greenhouse, "lever": lever, "personio": personio, "workable": workable,
            "recruitee": recruitee, "smartrecruiters": smartrecruiters, "teamtailor": teamtailor, "pinpoint": pinpoint,
            "workday": workday, "sitemap": sitemap, "join": join, "html": html_links}


def fetch(c):
    t0 = time.time()
    try:
        src, jobs = ADAPTERS[c["type"]](c)
        if c.get("filter"):
            f = re.compile(c["filter"], re.I)
            jobs = [j for j in jobs if f.search(" ".join((j["title"], j["location"], j["url"])))]
        for j in jobs:
            j["company"] = c["name"]
            j["relevant"] = bool(c.get("all_roles") or RELEVANT.search(j["title"])) and not EXCLUDE.search(j["title"])
            j["description"] = text(j["description"]) if j["relevant"] else ""
        return {"name": c["name"], "type": c["type"], "source": src, "domain": c.get("domain", ""), "ok": True,
                "complete": c["type"] in COMPLETE,
                "error": "", "count": len(jobs), "seconds": round(time.time() - t0, 1)}, jobs
    except Exception as e:  # one broken board must not stop the others
        return {"name": c["name"], "type": c["type"], "source": c.get("url") or c.get("board") or c.get("sub") or "",
                "domain": c.get("domain", ""), "ok": False, "complete": False, "error": str(e)[:200], "count": 0,
                "seconds": round(time.time() - t0, 1)}, []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="fetch one company by name and print its jobs")
    ap.add_argument("--out", default=str(HERE / "snapshot" / "jobs.json"))
    ap.add_argument("--check", metavar="TITLE", action="append", help="test job titles against filters.toml and exit")
    a = ap.parse_args()
    if a.check:
        for t in a.check:
            r, x = RELEVANT.search(t), EXCLUDE.search(t)
            verdict = "relevant" if r and not x else "dropped: matches `exclude` (%s)" % x.group(0) if x else "dropped: matches nothing in `relevant`"
            print(f"{t!r:45} {verdict}")
        return
    companies = tomllib.loads((HERE / "companies.toml").read_text())["company"]
    if a.only:
        companies = [c for c in companies if c["name"].lower() == a.only.lower()]
        if not companies:
            sys.exit(f"no company named {a.only!r}")
    with cf.ThreadPoolExecutor(8) as ex:
        results = list(ex.map(fetch, companies))
    status = [r[0] for r in results]
    jobs = [j for r in results for j in r[1]]
    if a.only:
        print(json.dumps(status[0], indent=1))
        for j in jobs:
            print(("*  " if j["relevant"] else "   ") + f"{j['id']:>12}  {j['title'][:70]:70} {j['location'][:30]:30} {j['posted']}")
        return
    snap = {"fetchedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "companiesOk": sum(s["ok"] for s in status), "companiesTotal": len(status),
            "locations": FILTERS.get("locations", {}), "companies": status, "jobs": jobs}
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snap, ensure_ascii=False, separators=(",", ":")))
    # compact human-readable copy
    md = [f"# Job snapshot {snap['fetchedAt']}", "", f"{snap['companiesOk']}/{snap['companiesTotal']} boards read.", "",
          "## Boards", "", "| company | ok | jobs | error |", "|---|---|---|---|"]
    md += [f"| {s['name']} | {'yes' if s['ok'] else 'NO'} | {s['count']} | {s['error']} |" for s in status]
    md += ["", "## Relevant postings", "", "| company | id | title | location | posted | url |", "|---|---|---|---|---|---|"]
    md += [f"| {j['company']} | {j['id']} | {j['title']} | {j['location']} | {j['posted']} | {j['url']} |" for j in jobs if j["relevant"]]
    out.with_name("relevant_jobs.md").write_text("\n".join(md) + "\n")
    for s in status:
        print(f"{'ok ' if s['ok'] else 'ERR'} {s['name'][:28]:28} {s['count']:>5} jobs  {s['seconds']:>5}s  {s['error']}")
    print(f"\n{snap['companiesOk']}/{snap['companiesTotal']} boards read, {len(jobs)} jobs, {sum(j['relevant'] for j in jobs)} relevant -> {out}")


if __name__ == "__main__":
    main()
