# Tracker schema

The dashboard artifact's database (`tracker/index.html`, published with the `db` and `user` capabilities).

## Collection `jobs` (doc id = lowercase company-role slug, max 60 chars)

| Field | Type | Notes |
|---|---|---|
| role, company, location, domain | string | |
| fit | number 0–10 | profile match to requirements |
| fun | number 0–10 | mission, creativity, team size, vibe |
| status | string | see list below |
| dateApplied | string | `DD.MM.YYYY` or "" |
| cv | string | "Yes" if a tailored CV exists, else "" |
| next | string | next step |
| why, caveats | string | 1–2 sentences each |
| salary, applicants, posted | string | as shown on the posting, else "" |
| link | string | posting URL |
| notes | string | your own notes (edited in the dashboard) |
| isNew | bool | set by the scan, cleared by "Mark seen" |
| source | string | e.g. `scan 2026-10-22`, `manual` |
| addedAt | string | ISO 8601 |
| altLink | string | company's own posting when `link` is LinkedIn or an aggregator |
| lastChecked | string | ISO 8601, last link check by the scan |
| linkStatus | string | `open`, `closed` or `unknown` – result of the last link check; the dashboard tags `unknown` roles "Link not verified" |
| archivedAt, archivedReason | string | set when the scan archives a closed posting |

**Overall score** (computed in the page) = 0.6 × fit + 0.4 × fun. The scan only adds roles with overall ≥ 4.5.

**Status values:** To review, To apply, Applied, Recruiter call, Interview, Offer, Rejected, Skipped, Archived, Watch.
`Archived` = the posting is no longer online. The scan only archives `To review` and `To apply` roles; applied roles are never touched. Change the status back by hand to restore one.

**Dashboard filters:** "Hide skipped, rejected & archived" (on by default) and "Hide already applied" (off by default). A role counts as applied when `dateApplied` is set or its status is Applied, Recruiter call, Interview, Offer or Rejected.

## Collection `watch`

Companies with no fitting opening yet (shown under "Watch list"): `company`, `location`, `what` (what they do), `note`, `link` (careers page), `contacted` (bool, ticked in the dashboard).

## Document `meta/scan`

`lastRun` (ISO timestamp), `added`, `checked`, `archived` (numbers), `summary` (one sentence). Written by the scan at the end of each run.

## Collection `scanlogs` (doc id = run start time, e.g. `2026-10-22T15-38-05Z`)

`startedAt`, `finishedAt`, `gmail {emailsRead, listingsSeen, error}`, `boards {snapshotFetchedAt, boardsOk, boardsTotal, failed, candidatesListed, candidatesScored}`,
`searches [{query, pagesOpened, usefulPostings}]`, `candidates [{company, role, source, decision, reason, fit, fun, url}]`,
`linkCheck [{docId, decision (open/found/moved/closed/unknown), evidence, url}]`, `suggestedCompanies [{company, url, why}]`, `errors []`.

## Backups

There is no public API. To back up the data, ask Claude Code: "export the tracker collections with ArtifactData into tracker/snapshots/YYYY-MM-DD/" (that folder is gitignored – it holds your personal data).
