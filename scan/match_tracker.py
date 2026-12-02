#!/usr/bin/env python3
"""Compare tracked roles with a fetch_jobs.py snapshot and decide, per role, open / moved / closed / unknown.

  python3 scan/match_tracker.py --jobs <dir of tracker job JSON files> --snapshot scan/snapshot/jobs.json
  python3 scan/match_tracker.py --jobs <dir> --snapshot <file> --new   # relevant postings not in the tracker yet

The jobs dir is what ArtifactData "list" writes with out_dir (one <doc_id>.json per job, fields at the top
level or under "data"). Prints a JSON list of decisions; nothing is written to the tracker.

Rules (the feeds are complete, unlike WebFetch copies, so a missing id is real evidence):
- open    the role's id is in its company's feed
- moved   id gone, but the same company lists a near-identical title under another id -> new url
- found   a LinkedIn/aggregator-only role whose title is on the company's own board -> link to it
- closed  the company's feed lists every open job (complete), the id is gone and no similar title is listed
- check   same, but the feed may be partial (Workday search, sitemap, HTML page): confirm on the posting page
- unknown no feed for the company, the feed failed this time, or only a similar (not near-identical) title
If the snapshot is older than --max-age-hours, every decision is "unknown".
"""
import argparse
import datetime as dt
import difflib
import json
import pathlib
import re

ACTIVE = {"To review", "To apply"}
ID_PATTERNS = [
    r"jobs\.ashbyhq\.com/[^/]+/([0-9a-f\-]{36})",
    r"(?:greenhouse\.io/[^/]+/jobs|gh_jid=)/?(\d+)",
    r"lever\.co/[^/]+/([0-9a-f\-]{36})",
    r"personio\.(?:de|com)/job/(\d+)",
    r"workable\.com/(?:[^/]+/)?j/([A-Z0-9]+)",
    r"join\.com/companies/[^/]+/(\d+)",
    r"zalando\.com/\w+/jobs/(\d+)",
    r"/job/[^/]+/(\d+)/?$",                  # SuccessFactors
    r"careers/positions/(\d+)",              # SumUp website -> Greenhouse id
    r"elevenlabs\.io/careers/([0-9a-f\-]{36})",
    r"myworkdayjobs\.com/.*_(JR?\d+)",
    r"pfizer\.com/.*/job/(\d+)",
    r"/(\d{4,})(?:[-/?#]|$)",                # generic numeric id (GFZ, Charité, ...)
]


def norm(t):
    t = re.sub(r"\((?:[mwfdx]\s*/\s*)+[mwfdx]\)|\(all genders?\)|\(f_m_x\)|\(.*?gender.*?\)", " ", t or "", flags=re.I)
    return " ".join(re.sub(r"[^\w]+", " ", t.lower()).split())


def similar(a, b):
    a, b = norm(a), norm(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    short, long_ = sorted((a, b), key=len)
    if len(short) > 12 and short in long_:
        # "… Inference" vs "… Inference - Germany" is the same job; "Senior Applied Scientist" inside
        # "Senior Applied Scientist – Deep Learning – Size & Fit" may not be
        return 0.95 if len(short) / len(long_) >= 0.6 else 0.75
    return difflib.SequenceMatcher(None, a, b).ratio()


def ids_in(url):
    if not url or "linkedin.com" in url:  # LinkedIn ids are not company-board ids
        return []
    out = []
    for p in ID_PATTERNS:
        out += re.findall(p, url or "")
    return out


def company_key(name):
    return norm(re.sub(r"\(.*?\)|gmbh|\bag\b|\bse\b|inc\.?|ltd\.?", " ", name or "", flags=re.I))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", required=True)
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--max-age-hours", type=float, default=36)
    ap.add_argument("--new", action="store_true", help="list relevant postings that are not in the tracker yet")
    a = ap.parse_args()
    snap = json.loads(pathlib.Path(a.snapshot).read_text())
    fetched = dt.datetime.strptime(snap["fetchedAt"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    age = (dt.datetime.now(dt.timezone.utc) - fetched).total_seconds() / 3600
    stale = age > a.max_age_hours
    status = {c["name"]: c for c in snap["companies"]}
    # "near"/"far_only" come from scan/filters.toml via the snapshot (this script may run without the repo)
    locs = snap.get("locations") or {}
    near_re = re.compile(locs.get("near", "."), re.I)
    far_re = re.compile(locs.get("far_only", "(?!)"), re.I)
    by_company = {}
    for j in snap["jobs"]:
        by_company.setdefault(j["company"], []).append(j)

    def board_for(role):
        """The snapshot company whose name or job urls match this tracked role."""
        urls = " ".join((role.get("link") or "", role.get("altLink") or ""))
        url_ids = set(ids_in(role.get("link")) + ids_in(role.get("altLink")))
        for name, jobs in by_company.items():
            if any(j["id"] in url_ids for j in jobs):
                return name
        key = company_key(role.get("company"))
        for name in status:
            k = company_key(name)
            if k and key and (k == key or k.split()[0] == key.split()[0]):
                return name
        return None

    tracked = []
    for f in sorted(pathlib.Path(a.jobs).glob("*.json")):
        d = json.loads(f.read_text())
        tracked.append((d.get("id") or f.stem, d.get("data", d)))

    if a.new:
        # every tracked role counts here, whatever its status (Archived, Rejected, Skipped included)
        known_ids = {i for _, r in tracked for i in ids_in(r.get("link")) + ids_in(r.get("altLink"))}
        by_name = {}
        for _, r in tracked:
            by_name.setdefault(board_for(r), []).append(r.get("role") or "")
        out = []
        for j in snap["jobs"]:
            if not j["relevant"] or j["id"] in known_ids:
                continue
            dup = next((t for t in by_name.get(j["company"], []) if similar(t, j["title"]) >= 0.8), None)
            if dup:
                continue
            near = bool(near_re.search(j["location"])) and not far_re.search(j["location"])
            out.append({**j, "locationOk": near, "domain": status[j["company"]].get("domain", "")})
        out.sort(key=lambda j: (not j["locationOk"], j["company"], j["title"]))
        print(json.dumps({"fetchedAt": snap["fetchedAt"], "ageHours": round(age, 1), "candidates": out}, ensure_ascii=False, indent=1))
        return

    decisions = []
    for doc_id, role in tracked:
        if role.get("status") not in ACTIVE:
            continue
        name = board_for(role)
        base = {"docId": doc_id, "company": role.get("company"), "role": role.get("role"),
                "link": role.get("link"), "altLink": role.get("altLink") or "", "board": name or ""}
        if stale:
            decisions.append({**base, "decision": "unknown", "evidence": f"snapshot is {age:.0f} h old"})
            continue
        if not name:
            decisions.append({**base, "decision": "unknown", "evidence": "no company board in companies.toml"})
            continue
        if not status[name]["ok"]:
            decisions.append({**base, "decision": "unknown", "evidence": f"{name} feed failed: {status[name]['error']}"})
            continue
        jobs = by_company.get(name, [])
        tracked_ids = set(ids_in(role.get("link")) + ids_in(role.get("altLink")))
        hit = next((j for j in jobs if j["id"] in tracked_ids), None)
        best = max(jobs, key=lambda j: similar(role.get("role"), j["title"]), default=None)
        score = similar(role.get("role"), best["title"]) if best else 0
        on_board = any(h in (role.get("link") or "") + (role.get("altLink") or "") for h in
                       ("ashbyhq", "greenhouse", "lever.co", "personio", "workable", "join.com", "recruitee",
                        "teamtailor", "myworkdayjobs", "jobs.sonova", "jobs.zalando", "sumup.com", "elevenlabs.io"))
        if hit:
            decisions.append({**base, "decision": "open", "evidence": f"id {hit['id']} in {name} feed", "url": hit["url"]})
        elif score >= 0.9:
            kind = "moved" if on_board and tracked_ids else "found"
            decisions.append({**base, "decision": kind, "url": best["url"],
                              "evidence": f"{'id not in feed; ' if tracked_ids else ''}same title on {name} board: {best['title']!r} ({score:.2f})"})
        elif score >= 0.6 and best:
            decisions.append({**base, "decision": "unknown", "url": best["url"],
                              "evidence": f"{'id not in ' + name + ' feed; ' if tracked_ids else ''}similar title, check by hand: {best['title']!r} ({score:.2f})"})
        elif on_board or tracked_ids:
            near = f"; closest title {best['title']!r} ({score:.2f})" if best else ""
            complete = status[name].get("complete")
            decisions.append({**base, "decision": "closed" if complete else "check",
                              "evidence": f"{name} {'feed' if complete else 'partial feed (' + status[name]['type'] + ')'} read "
                                          f"({len(jobs)} jobs), id {sorted(tracked_ids) or '-'} not in it{near}"})
        else:
            decisions.append({**base, "decision": "unknown", "evidence": f"LinkedIn-only; not on {name} board (closest {best['title']!r} {score:.2f})" if best else f"LinkedIn-only; {name} board empty"})
    print(json.dumps(decisions, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
