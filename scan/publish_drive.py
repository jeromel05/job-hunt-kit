#!/usr/bin/env python3
"""Upload the snapshot to the private Google Drive folder the scan routine reads (used by .github/workflows/fetch-jobs.yml).

  GDRIVE_TOKEN=<OAuth access token with Drive scope> GDRIVE_SNAPSHOT_ID=<file id> GDRIVE_MATCHER_ID=<file id> \
    python3 scan/publish_drive.py <snapshot dir>

The routine's sandbox can only reach the web through an allowlist (no gists, no private repos), but its Google Drive
connector is not behind that proxy. So the snapshot goes into two existing files in your private Drive folder
(e.g. "job-hunt-scan"), which is shared with the service account as editor. Files are updated in place (a service
account cannot own files in a personal Drive), so their ids – and the routine's prompt – never change.

No key exists anywhere: in the workflow, Workload Identity Federation turns GitHub's OIDC token for this repo's
main branch into a service-account access token that expires within the hour (see scan/README.md).

Exits 1 after uploading if fewer than 80% of the boards were read, so the workflow run shows as failed
(GitHub then emails the owner) while the routine still gets the boards that did work.
Standard library only.
"""
import gzip
import json
import os
import pathlib
import sys
import urllib.request

FILES = {  # ids of the two placeholder files you created in the Drive folder (repo variables in the workflow)
    "jobs.json.gz": os.environ["GDRIVE_SNAPSHOT_ID"],
    "match_tracker.py": os.environ["GDRIVE_MATCHER_ID"],
}

snap_dir = pathlib.Path(sys.argv[1])
snapshot = (snap_dir / "jobs.json").read_bytes()
payload = {
    "jobs.json.gz": (gzip.compress(snapshot, 9), "application/gzip"),
    "match_tracker.py": (pathlib.Path(__file__).with_name("match_tracker.py").read_bytes(), "text/x-python"),
}
for name, (data, mime) in payload.items():
    req = urllib.request.Request(f"https://www.googleapis.com/upload/drive/v3/files/{FILES[name]}?uploadType=media",
                                 data=data, method="PATCH",
                                 headers={"Authorization": f"Bearer {os.environ['GDRIVE_TOKEN']}", "Content-Type": mime})
    with urllib.request.urlopen(req, timeout=60) as r:
        print(f"uploaded {name}: {len(data)} bytes (HTTP {r.status})")

snap = json.loads(snapshot)
print(f"{snap['companiesOk']}/{snap['companiesTotal']} boards read, {len(snap['jobs'])} jobs, fetched {snap['fetchedAt']}")
for c in snap["companies"]:
    if not c["ok"]:
        print(f"  failed: {c['name']}: {c['error']}")
if snap["companiesOk"] < 0.8 * snap["companiesTotal"]:
    sys.exit("fewer than 80% of the boards could be read – check fetch_jobs.py adapters")
