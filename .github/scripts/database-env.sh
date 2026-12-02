#!/usr/bin/env bash
set -euo pipefail

scope=${1:?}
project="healthmeal-ci-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}-$scope"
database="healthmeal_${scope}_test"
printf 'COMPOSE_PROJECT_NAME=%s\nPOSTGRES_DB=%s\nHEALTHMEAL_TEST_DB_NAME=%s\n' \
  "$project" "$database" "$database" >> "${GITHUB_ENV:?}"
for key in POSTGRES_PASSWORD DB_MIGRATION_PASSWORD DB_APP_PASSWORD; do
  value=$(openssl rand -hex 24)
  printf '::add-mask::%s\n' "$value"
  printf '%s=%s\n' "$key" "$value" >> "$GITHUB_ENV"
done
