#!/usr/bin/env bash
# Local deploy. CI runs the same steps through the shared Ahara workflow.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TF_DIR="${ROOT_DIR}/infrastructure/terraform"
STATE_BUCKET="${STATE_BUCKET:-tfstate-559098897826}"

(cd "${ROOT_DIR}/backend" && cargo lambda build --release --locked)
terraform -chdir="${TF_DIR}" init -reconfigure -backend-config="bucket=${STATE_BUCKET}"
terraform -chdir="${TF_DIR}" apply -auto-approve
