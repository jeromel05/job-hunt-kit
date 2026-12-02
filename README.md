# Job hunt board

A job-search tracker that fills itself. You run a scan in Claude Code twice a week. It reads the job boards of the companies you list, your LinkedIn job-alert emails and a few web searches, then scores each role against your profile. Good matches go into a dashboard that lives in your claude.ai account. It also archives roles whose posting has gone offline.

![The dashboard with demo data: status counts, filters and roles ranked by fit and fun](docs/board.png)

*(The screenshot shows invented demo data.)*

## What you get

- **Dashboard** (`tracker/index.html`): a page published as a claude.ai artifact, with its own small database. It has three views:
  - **Ranked:** sorted by overall = 0.6 × fit + 0.4 × fun.
  - **Pipeline:** columns from "To review" to "Offer".
  - **Watch list:** companies to keep an eye on.

  Each role has a status, notes, a "why it fits" and a "caveats" line. New roles from the scan are tagged NEW.
- **Scan** (`scan/prompt.md`): the instructions Claude follows on each run. It reads three sources:
  1. **Company boards.** Every board in `scan/companies.toml`, read in full through its public API (Ashby, Greenhouse, Lever, Personio, Workable, Recruitee, Teamtailor, Workday and others). This takes about 10–30 seconds for 60+ companies.
  2. **LinkedIn job-alert emails** in your Gmail. LinkedIn is never scraped.
  3. **About 8 web searches**, to discover new companies.

  New roles count only if they are still open on the company's own site. Tracked roles whose posting has gone offline are archived.
- **Filters** (`scan/filters.toml`): which job titles count as relevant and which locations count as nearby. It is a coarse pre-filter; the scan judges fit itself.

## What you need

- A Claude subscription with Claude Code. You can use Claude Code in the terminal, the desktop app or VS Code.
- Python 3.11 or newer. On a Mac: `brew install python`.
- Optional: the Gmail connector enabled in claude.ai (Settings → Connectors), for LinkedIn job alerts.

## Set it up

Open this folder in Claude Code and say:

> Read SETUP.md and set this up for me.

Claude will guide you through these steps:
1. Fill in your profile in the prompt.
2. Adjust the filters and the company list.
3. Publish your dashboard.
4. Run the first scan.

[SETUP.md](SETUP.md) has the same steps written out if you want to do them yourself.

After that, a scan is one sentence in Claude Code, for example on Monday and Thursday mornings:

> Run the scan in scan/prompt.md.

Want it to run on its own, with your computer off? [docs/CLOUD.md](docs/CLOUD.md) sets up a scheduled cloud routine plus a GitHub Action. This is optional and takes more setup.

## Files

| Path | What |
|---|---|
| `tracker/index.html` | The dashboard page (published as a claude.ai artifact) |
| `tracker/SCHEMA.md` | Fields and status values of the dashboard's database |
| `tracker/demo/` | Demo data and `build_preview.py`, to open the page in a browser without Claude |
| `scan/prompt.md` | The scan instructions; fill in the `<<…>>` parts |
| `scan/filters.toml` | Relevant job titles and nearby locations |
| `scan/companies.toml` | The company job boards to read (an example list; make it yours) |
| `scan/fetch_jobs.py` | Reads every board into one snapshot (standard library only) |
| `scan/match_tracker.py` | Compares the snapshot with your tracker: still open, moved, closed, or new |
| `scan/publish_drive.py`, `scan/setup_gcp_wif.sh`, `.github/workflows/` | Only for the optional cloud setup |
| `CLAUDE.md` | Notes for Claude Code: how the pieces fit, and lessons learned |

## Privacy

Once you fill in the prompt, this folder holds your profile, and the scan's working files hold your tracker data. `scan/runs/` and `tracker/snapshots/` are gitignored. If you push this folder to GitHub, keep the repository private.
