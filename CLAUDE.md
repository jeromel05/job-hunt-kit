# CLAUDE.md – job hunt board

A self-filling job-search tracker: a dashboard published as a claude.ai artifact with a database, plus a scan (`scan/prompt.md`) that Claude Code runs to add and check roles. Start with `README.md`; setup is in `SETUP.md`, and the optional cloud routine in `docs/CLOUD.md`.

## How to change things

- **Dashboard:** edit `tracker/index.html`. Check the script first (`node --check` on the extracted `<script>`, or open the preview), then republish with the Artifact tool, using `url` = the user's dashboard URL (in Step 1 of `scan/prompt.md`). Read the artifact before republishing. Omit `capabilities` so `db` and `user` stay attached. For a new dashboard, load the artifact-capabilities skill and publish with the `db` and `user` capabilities.
- **Preview without Claude:** run `python3 tracker/demo/build_preview.py`, then open `tracker/demo/preview.html`. It serves demo data through a stand-in for `claude.use("db")`.
- **Tracker data:** use the ArtifactData tool. Every write to an existing document needs `if_version` from a fresh read. Fields and statuses are in `tracker/SCHEMA.md`.
- **Scan behaviour:** the profile and rules are in `scan/prompt.md`. Relevant titles and nearby locations are in `scan/filters.toml`, and the boards are in `scan/companies.toml`. Test boards with `python3 scan/fetch_jobs.py --only "<name>"`.
- **Running a scan:** follow `scan/prompt.md` step by step. Working files go to `scan/runs/<timestamp>/` (gitignored).

## Lessons from testing (about 25 runs)

- Never archive a role on the strength of one fetched page. WebFetch can return a stale cached copy of a page that no longer exists, and sometimes reports a failure without a status code. A role counts as closed only when its id is missing from the company's complete feed (Ashby, Greenhouse, Lever, Personio, Workable, Recruitee, Teamtailor, Pinpoint, join.com). Workday searches, sitemaps and HTML lists can be partial, so for those the posting page must also show the job is closed. `match_tracker.py` makes this decision.
- Template text is not a closed signal. join.com pages always contain "This job is no longer available", and elevenlabs.io pages contain "This role may have been filled". join.com also shows another company's job for an unknown id, so always match company and title.
- Personio: closed jobs return 404 with an empty "Career Site" page, and its `/xml` feed is authoritative. Companies re-post jobs under new ids; that counts as "moved", not "closed".
- Job aggregators (arbeitnow, stepstone, startup.jobs, …) keep dead postings for months. Confirm every new role on the company's own posting.
- LinkedIn cannot be fetched or scraped; don't write code that does. The scan reads LinkedIn job-alert emails through Gmail instead.
- Large Ashby feeds are cut off by WebFetch at about 100k characters. An id missing from a cut-off feed is no evidence; `fetch_jobs.py` reads feeds in full.
- Verify a board URL with `curl` before adding it, e.g. `https://api.ashbyhq.com/posting-api/job-board/<board>`, `https://boards-api.greenhouse.io/v1/boards/<board>/jobs`, `https://api.lever.co/v0/postings/<co>?mode=json`, `https://<co>.jobs.personio.de/xml`, `https://apply.workable.com/api/v1/widget/accounts/<co>`, `https://<co>.recruitee.com/api/offers/`.

## Privacy

The prompt holds the user's profile, and `scan/runs/` holds tracker exports and emails read during scans. Keep the repo private, keep `scan/runs/` and `tracker/snapshots/` out of git, and never commit secrets (`.env` is ignored).
