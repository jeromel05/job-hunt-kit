# Job hunt board

A job-search tracker that fills itself. Twice a week you tell Claude Code to run a scan. It reads the job boards of the companies you care about, your LinkedIn job-alert emails and a few web searches, then scores each role against your profile. Good matches land in a dashboard in your claude.ai account, with a short reason for and against each. Roles whose posting has gone offline are archived for you.

![The dashboard with demo data: status counts, filters and roles ranked by fit and fun](docs/board.png)

*All screenshots show invented demo data.*

## Why use it

- **No more refreshing career pages.** The scan reads every board on your list in one go. 67 boards take about ten seconds.
- **No dead links.** A new role is only added once it is confirmed on the company's own site. Roles that disappear later are archived, with the evidence.
- **Triage in seconds.** Every role arrives with reasons for and against, so you can see at a glance which ones deserve your time.
- **You set the rules.** Your profile, preferences and exclusions are plain text. Change a sentence and the next scan follows it.
- **You stay in charge.** The scan never applies, contacts anyone, or changes anything in Gmail. It only reads, and writes to your tracker.

## What a role looks like

Every role the scan adds comes with a fit score (how well your profile matches the posting), a fun score (mission, team size, vibe), and two short paragraphs written for you:

![An expanded role: scores, why it fits, gaps and caveats, notes and status](docs/board-detail.png)

- **Why it fits** says what in the posting matches your profile.
- **Gaps and caveats** is the honest part: requirements you don't clearly meet, a salary below your level, a posting the scan couldn't verify.
- The line below them shows what the posting listed (salary, posted date) and when the scan last checked that the link is still open.

You change the status as you go (To review → To apply → Applied → Recruiter call → Interview → Offer, or Skipped / Rejected), keep notes per role, and click "Mark seen" to clear the NEW tag. The **Pipeline** view shows the same roles as columns:

![The pipeline view: roles in columns from To review to Offer](docs/board-pipeline.png)

There is also a **Watch list** for companies with no fitting opening yet.

## How a scan works

You say "Run the scan in `scan/prompt.md`" and Claude works through these steps without further input, usually in a few minutes:

1. **Reads your tracker**, so it never adds a role you already have, whatever its status.
2. **Reads every company board** on your list through its public API (Ashby, Greenhouse, Lever, Personio, Workable, Recruitee, Workday and others).
3. **Checks the roles you track.** A role whose id has disappeared from a board that lists every open job gets archived, unless the company re-posted it under a new id. In that case the link is updated. Where a board can't prove a role is gone, the scan also looks at the posting page and archives only if that agrees. Roles you've applied to are never touched.
4. **Finds new roles** on those boards. Your title and location filters sort out the obviously wrong ones.
5. **Reads your LinkedIn alert emails** from the last five days. LinkedIn itself is never scraped.
6. **Runs about eight web searches** to find companies that aren't on your list. It confirms each role on the company's own posting; aggregator listings that can't be confirmed are dropped.
7. **Scores and adds.** A role needs 0.6 × fit + 0.4 × fun of at least 4.5. At most 15 are added per run, best first.
8. **Writes a log** of every candidate it considered and why it was kept or dropped, plus companies worth adding to your list.

The run ends with a short report like this one:

```
Added (3)
- Machine Learning Engineer, Medical Imaging – Lumen Health – board (fit 8.5, fun 8)
- Data Scientist, Forest Monitoring – Fernwald – board (fit 7, fun 9)
- Research Engineer, Audio ML – Tidepool Audio – LinkedIn alert (not verified: read before applying)

Archived (1)
- Research Scientist – Quarry Labs: id no longer in the company's job feed (all open jobs read), no similar title listed

Considered and dropped: 31 board postings (location or field), 4 duplicates, 2 aggregator listings that were already expired
Sources that failed: 1 of 67 boards (read again next time)
```

*(Invented companies. The scores are Claude's judgement against the profile you write, so treat them as a first sort and not a verdict.)*

## What's in the box

- **Dashboard** (`tracker/index.html`): a page published as a claude.ai artifact, with its own small database. Ranked, Pipeline and Watch list views, search, filters and per-role notes.
- **Scan** (`scan/prompt.md`): the instructions Claude follows on each run, in plain text.
- **Filters** (`scan/filters.toml`): which job titles count as relevant and which locations count as nearby. A coarse pre-filter; the scan judges fit itself.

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
