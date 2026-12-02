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

[SETUP.md](SETUP.md) has the same steps written out if you want to do them yourself. It also has a checklist for fields other than machine learning, with a worked example for graphic design: the example lists and filters are for ML in Berlin and need replacing.

After that, a scan is one sentence in Claude Code, for example on Monday and Thursday mornings:

> Run the scan in scan/prompt.md.

Want it to run on its own, with your computer off? [docs/CLOUD.md](docs/CLOUD.md) sets up a scheduled cloud routine plus a GitHub Action. This is optional and takes more setup.

## Without Claude

Partly. Two things need Claude (or another capable language model), and nothing in this repo can replace them:
- **The dashboard as a live tracker.** The page is published to claude.ai, which provides its database.
- **The judgement in the scan.** Scoring fit and fun against your profile, reading LinkedIn alert emails, and the discovery web searches are done by Claude.

Everything mechanical works with plain Python 3.11 or newer and a browser, so you can run a manual version of the same workflow:

1. **Make it yours.** Edit `scan/companies.toml` and `scan/filters.toml` as described in [SETUP.md](SETUP.md) (steps 1 and 3). `scan/prompt.md` is for Claude, so you can ignore it.
2. **Read all boards.**
   ```bash
   python3 scan/fetch_jobs.py --out scan/snapshot/jobs.json
   ```
   This writes `scan/snapshot/relevant_jobs.md`, a table of every relevant posting at every board. It is readable as it is, and you can sort and filter it in any editor.
3. **List only the postings you haven't seen.** Keep one tiny JSON file per role you have looked at, whatever you decided about it, in a folder `scan/tracked/`:
   ```json
   {"company": "Acme", "role": "Data Scientist", "link": "https://jobs.example.com/123", "status": "To review"}
   ```
   `company` must match the `name` in `companies.toml`. Then:
   ```bash
   mkdir -p scan/tracked
   python3 scan/match_tracker.py --jobs scan/tracked --snapshot scan/snapshot/jobs.json --new > scan/snapshot/new.json
   python3 -c "import json; [print(c['company'], '|', c['title'], '|', c['location'], '|', c['url']) for c in json.load(open('scan/snapshot/new.json'))['candidates'] if c['locationOk']]"
   ```
   The second command prints the new postings in your nearby locations. Without `--new`, the same script tells you for each tracked role with status "To review" or "To apply" whether it is still open, was re-posted, or is closed.
4. **Track your applications.** Run `python3 tracker/demo/build_preview.py --local` and open `tracker/local.html` in a browser. It is the same dashboard, with an empty tracker that is saved in your browser (not in the repo). Add roles with the "Add a role by hand" form. Clearing the browser's site data deletes them, so back them up by running `localStorage.getItem("job-hunt-local")` in the browser's developer console and saving the output.

Repeat steps 2 and 3 whenever you like, for example from a scheduled job (`cron` on a Mac or Linux, Task Scheduler on Windows). Scoring is up to you.

## Files

| Path | What |
|---|---|
| `tracker/index.html` | The dashboard page (published as a claude.ai artifact) |
| `tracker/SCHEMA.md` | Fields and status values of the dashboard's database |
| `tracker/demo/` | Demo data and `build_preview.py`, to open the page in a browser without Claude |
| `scan/prompt.md` | The scan instructions; fill in the `<<…>>` parts |
| `scan/filters.toml` | Relevant job titles and nearby locations. `scan/examples/` has an example for graphic design |
| `scan/companies.toml` | The company job boards to read (an example list; make it yours) |
| `scan/fetch_jobs.py` | Reads every board into one snapshot (standard library only) |
| `scan/match_tracker.py` | Compares the snapshot with your tracker: still open, moved, closed, or new |
| `scan/publish_drive.py`, `scan/setup_gcp_wif.sh`, `.github/workflows/` | Only for the optional cloud setup |
| `CLAUDE.md` | Notes for Claude Code: how the pieces fit, and lessons learned |

## Privacy

Once you fill in the prompt, this folder holds your profile, and the scan's working files hold your tracker data. `scan/runs/`, `scan/tracked/`, `scan/snapshot/` and `tracker/snapshots/` are gitignored. If you push your filled-in copy to GitHub, keep that repository private.

## License

[MIT](LICENSE)
