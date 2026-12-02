# Setup

About 30–60 minutes, most of it spent on your profile and company list. You can do every step yourself, or open this folder in Claude Code and say *"Read SETUP.md and set this up with me"*.

## 1. Python

```bash
python3 --version        # needs 3.11 or newer (the scripts use tomllib)
```
On a Mac with an older version: `brew install python`, then use `python3.13` (or whatever version it installs) wherever this guide says `python3`.

## 2. Your profile: `scan/prompt.md`

Replace every `<<…>>` part:
- **Your name** in the first line.
- **Who I am:** 4–8 concrete sentences. The scan scores *fit* against this paragraph.
- **What I want:** seniority, domains in order of preference, team and culture, location rules, exclusions. The scan follows these literally, so write them as rules.
- **Step 3C:** about 8 example web searches for your field and city.
- **Step 1:** the artifact URL. You get it in step 4 below.

Shortcut: give Claude Code your CV and say *"Draft the Who I am and What I want sections of scan/prompt.md from this CV and ask me about my preferences."*

Keep everything else as it is unless you know why you're changing it. The rules on freshness, archiving and logging came from many test runs (see CLAUDE.md).

## 3. What to look for: `scan/filters.toml` and `scan/companies.toml`

**`filters.toml`** has two parts:
- **Titles:** a job counts as relevant if its title matches `relevant` **and does not match `exclude`**. The shipped example is for machine-learning roles, and its `exclude` list contains words that are the job in other fields (e.g. "designer", "art director", "brand", "specialist"). Review both lists, not just `relevant`.
- **Locations:** `near` decides which locations are marked as nearby. The example is for Berlin.

Keep both generous. A job the filter drops never reaches the scan. Test titles you expect to see (add German or other local-language titles too):
```bash
python3 scan/fetch_jobs.py --check "Brand Designer" --check "Grafikdesigner:in"
```
It says for each title whether it passes and, if not, which word dropped it.

**`companies.toml`** is an example list of about 65 companies, mostly ML and AI around Berlin. Replace it with the employers you care about.

### Find a company's board

Open the company's careers page and click a job. The job's URL usually shows which system the company uses:

| URL contains | Entry |
|---|---|
| `jobs.ashbyhq.com/<board>` | `type = "ashby"`, `board = "<board>"` |
| `boards.greenhouse.io/<board>` or `job-boards.greenhouse.io/<board>` | `type = "greenhouse"`, `board = "<board>"` |
| `jobs.lever.co/<company>` | `type = "lever"`, `company = "<company>"` |
| `<sub>.jobs.personio.de` | `type = "personio"`, `sub = "<sub>"` |
| `apply.workable.com/<account>` | `type = "workable"`, `account = "<account>"` |
| `<sub>.recruitee.com` | `type = "recruitee"`, `sub = "<sub>"` |
| `<sub>.teamtailor.com` | `type = "teamtailor"`, `sub = "<sub>"` |
| `join.com/companies/<slug>` | `type = "join"`, `slug = "<slug>"` |
| `<x>.myworkdayjobs.com` | `type = "workday"`, see the Bayer entry |
| Anything else | `type = "html"` with a regex for job links (see the GFZ entry), or `type = "sitemap"` |

Test every new or changed entry:
```bash
python3 scan/fetch_jobs.py --only "Company name"    # prints every job; * = relevant by filters.toml
python3 scan/fetch_jobs.py --out /tmp/snap/jobs.json # all boards; lists any that failed
```
Claude Code can do this for you: *"Add <company> to scan/companies.toml and test it."*

### Another field than machine learning

The dashboard, the scripts and the scan's rules work for any field. What is specific to machine learning is the content, in these places:

| Where | What to change |
|---|---|
| `scan/prompt.md` | Everything in `<<…>>`: who you are, what you want, the 8 example searches. For a creative field, say your disciplines (branding, editorial, motion, UX…), your tools, what your portfolio shows, and whether freelance or part-time work is fine. The scan scores *fit* from this text. |
| `scan/filters.toml` | Title words, **including the `exclude` list** (see above). [`scan/examples/filters-graphic-design.toml`](scan/examples/filters-graphic-design.toml) is a worked example for graphic design with English and German titles; copy it over `filters.toml` and adjust it. |
| `scan/companies.toml` | Delete the example boards and add your own. Remove every `all_roles = true` line you don't want: it lists every role of that company, whatever its title. Keep it for small studios and agencies whose titles don't follow a pattern. |
| LinkedIn alerts (step 5) | Searches for your own titles and city. |
| Screenshot and demo data | `docs/board.png` and `tracker/demo/demo-data.json` show ML roles. They are only demos; the dashboard itself has no field-specific text. |

**Finding employers.** Look for employers you'd like to work for: studios, agencies, in-house teams, publishers, product companies. Many use the systems in the table above, so check a job's URL on their careers page (the Personio, join.com, Workable and Recruitee boards are common among small German employers). Employers with a plain careers page can be read with `type = "html"`. Some employers don't publish jobs on a board the scan can read at all, or only post on platforms such as Behance, Dribbble or Instagram. The scan can't read those. For them you rely on your LinkedIn alerts and the web searches in Step 3C. The scan adds a role found that way only after it finds the employer's own posting, or marks it "Not verified" if it came from a LinkedIn email. Expect a design list to be shorter and less complete than the ML example, so check the scan log's `suggestedCompanies` after the first runs and add what turns up.

## 4. Your dashboard

In Claude Code, say:

> Publish tracker/index.html as a new artifact called "Job Hunt Board", with the `db` and `user` capabilities. Load the artifact-capabilities skill first.

Claude publishes the page to *your* claude.ai account and gives you its URL (`https://claude.ai/artifact/…`). The page starts private; only you can see it. Then:
- Put the URL into Step 1 of `scan/prompt.md`.
- Optionally change the subtitle in `tracker/index.html` (marked with a comment) and ask Claude to republish it. When republishing, it must leave out `capabilities`, so the database stays attached.

To look at the page before publishing: `python3 tracker/demo/build_preview.py`, then open `tracker/demo/preview.html`. It runs on invented demo data.

## 5. LinkedIn alerts (optional, recommended)

LinkedIn can't be read automatically, so the scan uses LinkedIn's own job-alert emails instead:
1. On LinkedIn, run a job search (your job title and city), turn on **Set alert**, and choose **daily** and **email**. Repeat for 2–4 searches.
2. In claude.ai, open Settings → Connectors and connect **Gmail** with the address that receives those emails.

The scan only searches and reads these emails; it never sends, labels or deletes anything.

## 6. First scan

In Claude Code, from this folder:

> Run the scan in scan/prompt.md.

The first run asks for permission to use ArtifactData, Gmail, WebSearch, WebFetch and a few Python commands. Allow them for this project, so later runs go through without stopping. A run usually takes a few minutes. Then open your dashboard.

Each run also writes a detailed log to the tracker's `scanlogs` collection: every candidate it considered and why it was kept or dropped, plus companies worth adding to your list. To read it, ask Claude Code: *"Show me the last scan log"*, or *"Which companies did the last scans suggest?"*.

## Using the board

| Status | Meaning |
|---|---|
| To review | Added by the scan; read it |
| To apply | You want to apply |
| Applied / Recruiter call / Interview / Offer | Set by you as things progress. The date is filled in when you choose Applied |
| Rejected / Skipped | Closed by you |
| Archived | Set by the scan when the posting went offline. The scan only archives "To review" and "To apply" roles |
| Watch | A role you want to keep in view |

"Mark seen" clears the NEW tag. Notes are saved when you click outside the box.

## Later

- **Change what you look for:** edit `scan/prompt.md`, `scan/filters.toml` or `scan/companies.toml`. The next run picks the changes up.
- **Back up your data:** *"Export the tracker collections with ArtifactData into tracker/snapshots/<today>/"* (gitignored).
- **Run it without your computer:** [docs/CLOUD.md](docs/CLOUD.md).
