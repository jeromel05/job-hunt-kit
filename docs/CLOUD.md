# Optional: run the scan in the cloud

With this setup, the scan runs twice a week on its own, even when your computer is off. It is more work to set up than the local scan, so get the local version working first ([SETUP.md](../SETUP.md)).

## Why it takes two parts

A scheduled Claude routine runs in a sandbox. The sandbox can reach Gmail, Google Drive and your tracker through connectors, but it **cannot open job boards from the command line**. Its web access goes through WebFetch, which summarises pages, cuts them off at about 100k characters and returns stale cached copies. In 20 test runs with WebFetch alone, 30–50% of link checks ended "unknown". So the work is split in two:

1. **A GitHub Action** (`.github/workflows/fetch-jobs.yml`) runs `scan/fetch_jobs.py` at 04:40 UTC on Mondays and Thursdays. It uploads the snapshot, together with `match_tracker.py`, into two files in a private folder in your Google Drive.
2. **The routine** runs a few hours later. It downloads both files through its Google Drive connector and otherwise does the same as the local scan.

The upload needs no stored key. Workload Identity Federation lets GitHub prove "this is the main branch of repo X". In return, Google issues a 10-minute token for a service account. That account has no project roles and can only edit the one folder you share with it.

## Steps

1. **Private GitHub repo.** Push this folder to a **private** repository on your account, and note its numeric id:
   `gh api repos/<you>/<repo> --jq .id`
2. **Drive folder.** In Google Drive, create a folder (e.g. `job-hunt-scan`). Upload two placeholder files into it, named exactly `jobs.json.gz` and `match_tracker.py`; any content will do. Note each file's id (the part after `/d/` in its "Copy link" URL). The service account can only *overwrite* these files, not create new ones, which is why they must already exist.
3. **Google Cloud.** Install the `gcloud` CLI, then run:
   ```bash
   gcloud config configurations create job-hunt --no-activate
   CLOUDSDK_ACTIVE_CONFIG_NAME=job-hunt gcloud auth login            # the Google account that owns the folder
   scan/setup_gcp_wif.sh <new-project-id> <repo numeric id>
   ```
   The script creates the project, the service account `job-scan-uploader` and the identity pool. It ends by printing `GCP_WIF_PROVIDER` and `GCP_SERVICE_ACCOUNT`. Safe to re-run.
4. **Share the Drive folder** with the service account's address (`job-scan-uploader@<project>.iam.gserviceaccount.com`) as **Editor**.
5. **Repo variables** (variables, not secrets – none of these values is secret):
   ```bash
   gh variable set GCP_WIF_PROVIDER    --body "<printed by the script>"
   gh variable set GCP_SERVICE_ACCOUNT --body "<printed by the script>"
   gh variable set GDRIVE_SNAPSHOT_ID  --body "<id of jobs.json.gz>"
   gh variable set GDRIVE_MATCHER_ID   --body "<id of match_tracker.py>"
   ```
   The workflow is skipped until `GCP_WIF_PROVIDER` is set.
6. **Test the upload.** Run `gh workflow run fetch-jobs.yml`, then `gh run watch`. Both Drive files should now show a new modified time. If fewer than 80% of the boards could be read, the run is marked as failed and GitHub emails you.
7. **Cloud prompt.** Ask Claude Code: *"Make scan/prompt-cloud.md from scan/prompt.md with the cloud changes in docs/CLOUD.md."* The changes are:
   - **Step 0:** `mkdir -p ~/scan && cd ~/scan && pwd`. There is no repository in the sandbox.
   - **Step 2:** replace the `fetch_jobs.py` block with the download block below, and run `match_tracker.py` from SCAN instead of REPO/scan (also in Step 3B).
   - **"check" decisions:** the sandbox's Bash has no web access, so use WebFetch only, no `curl`.
   - **Rules for all sources:** add "Bash is only for local files (it has no web access); the snapshot comes from Google Drive (Step 2); all other web access goes through WebSearch and WebFetch."

   The download block for Step 2:
   > Use the Google Drive connector (load it with ToolSearch "google drive download" if deferred): download_file_content with fileId "<id of jobs.json.gz>" and with fileId "<id of match_tracker.py>". The tool saves each file locally and prints the path. Copy them with Bash: `cp <path of jobs.json.gz> SCAN/jobs.json.gz && gunzip -f SCAN/jobs.json.gz` and `cp <path of match_tracker.py> SCAN/match_tracker.py`. (If the tool instead returns the content as base64 text, decode it with Python into the same two files.) If the files cannot be downloaded or decoded, do NOT change any link status this run: write the error to the log, skip Step 3B, and continue with 3A and 3C.
8. **The routine.** Create it at claude.ai/code/routines or in the Claude Desktop app, **not** through the API: routines created through the API were found not to get the ArtifactData tool.
   - Prompt: the contents of `scan/prompt-cloud.md`
   - Schedule: Monday and Thursday, a few hours after the Action (e.g. 08:15 your time)
   - Connectors: Gmail and Google Drive
   - Model: a Sonnet model is enough

   Start one run by hand. Then check the run's `scanlogs` entry, and that the dashboard's "Last scan" line updated.

## Keeping it in sync

- `scan/prompt-cloud.md` must match the routine's prompt exactly. When you change it, paste it into the routine again.
- Changes to `companies.toml` and `filters.toml` only need a push; the next Action run uses them.
- Changes to `match_tracker.py` reach the routine through Drive on the next Action run.
