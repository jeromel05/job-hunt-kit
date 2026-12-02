#!/usr/bin/env bash
# One-time Google Cloud setup for the keyless Drive upload of the board snapshot (Workload Identity Federation).
# No service-account key is created: GitHub's OIDC token for this repo's main branch is exchanged for a
# short-lived token of a service account that has no project roles and can only edit what is shared with it
# (the Drive folder job-hunt-scan).
#
# Runs in its own gcloud configuration "job-hunt" with your personal Google account (the one that owns the
# Drive folder), so any other gcloud configuration (e.g. a work account) is never touched:
#   gcloud config configurations create job-hunt --no-activate
#   CLOUDSDK_ACTIVE_CONFIG_NAME=job-hunt gcloud auth login <your personal Google address>
#   REPO_ID=$(gh api repos/<owner>/<repo> --jq .id)
#   scan/setup_gcp_wif.sh <project-id> $REPO_ID   # creates the project if it does not exist
# Safe to re-run: every step checks what already exists.
set -euo pipefail
export CLOUDSDK_ACTIVE_CONFIG_NAME=job-hunt
PROJECT=${1:?usage: setup_gcp_wif.sh <project-id> <github-repo-numeric-id>}
REPO_ID=${2:?usage: setup_gcp_wif.sh <project-id> <github-repo-numeric-id>}   # survives renames and transfers
SA_NAME=job-scan-uploader
SA="$SA_NAME@$PROJECT.iam.gserviceaccount.com"

account=$(gcloud config get-value account 2>/dev/null)
if [ -z "$account" ]; then echo "Log in first: CLOUDSDK_ACTIVE_CONFIG_NAME=job-hunt gcloud auth login" >&2; exit 1; fi
echo "Account: $account"

gcloud projects describe "$PROJECT" >/dev/null 2>&1 || gcloud projects create "$PROJECT" --name="job-hunt-scan"
gcloud config set project "$PROJECT" >/dev/null
NUM=$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')

gcloud services enable iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com drive.googleapis.com

gcloud iam service-accounts describe "$SA" >/dev/null 2>&1 ||
  gcloud iam service-accounts create "$SA_NAME" --display-name="Job scan Drive uploader (keyless, no roles)"

gcloud iam workload-identity-pools describe github --location=global >/dev/null 2>&1 ||
  gcloud iam workload-identity-pools create github --location=global --display-name="GitHub Actions"

gcloud iam workload-identity-pools providers describe job-hunt --location=global --workload-identity-pool=github >/dev/null 2>&1 ||
  gcloud iam workload-identity-pools providers create-oidc job-hunt --location=global --workload-identity-pool=github \
    --display-name="job-hunt repo (main)" \
    --issuer-uri="https://token.actions.githubusercontent.com" \
    --attribute-mapping="google.subject=assertion.sub,attribute.repository_id=assertion.repository_id,attribute.ref=assertion.ref" \
    --attribute-condition="assertion.repository_id=='$REPO_ID' && assertion.ref=='refs/heads/main'"

gcloud iam service-accounts add-iam-policy-binding "$SA" --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/projects/$NUM/locations/global/workloadIdentityPools/github/attribute.repository_id/$REPO_ID" \
  --condition=None >/dev/null

keys=$(gcloud iam service-accounts keys list --iam-account="$SA" --managed-by=user --format='value(name)')
if [ -n "$keys" ]; then echo "WARNING: user-managed keys exist for $SA – delete them: $keys" >&2; fi

echo
echo "GCP_WIF_PROVIDER=projects/$NUM/locations/global/workloadIdentityPools/github/providers/job-hunt"
echo "GCP_SERVICE_ACCOUNT=$SA"
