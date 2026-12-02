#!/usr/bin/env bash
set -euo pipefail

base="http://127.0.0.1:${HEALTHMEAL_PORT:-8080}"
api="$base/api"
code() { curl --max-time 10 -sS -o /dev/null -w '%{http_code}' "$@"; }
feedback() {
  curl --max-time 10 -sS "$@" -H 'Content-Type: application/json' \
    --data '{"meal_id":1,"feedback_type":"like"}' "$api/feedback"
}

for path in / /api/health /api/ready /api/metadata; do
  test "$(code "$base$path")" = 200
done
curl -fsS "$api/meals" | jq -e 'length == 80'
result=$(python3 backend/tests/verify_live_catalogue.py "$api")
printf '%s\n' "$result"
test "$result" = '10 profiles, 49 exact results. Full response SHA-256 6ff79df9ad776f9713ea07ef86550c3654c1f0c6386eaa80b420eb35a92424b1'
feedback --fail | jq -e '.status == "stored_in_database" and .stored_feedback_count == 1'
docker compose restart backend
for _ in {1..20}; do
  if [[ "$(code "$api/ready" 2>/dev/null || true)" == 200 ]]; then break; fi
  sleep 1
done
test "$(code "$api/ready")" = 200
feedback --fail | jq -e '.status == "stored_in_database" and .stored_feedback_count == 2'
docker compose stop db
test "$(code "$api/health")" = 200
test "$(code "$api/ready")" = 503
test "$(code "$api/meals")" = 200
test "$(feedback -o /dev/null -w '%{http_code}')" = 503
docker compose up -d --no-build --wait --wait-timeout 60 db
test "$(code "$api/ready")" = 200
feedback --fail | jq -e '.status == "stored_in_database" and .stored_feedback_count == 3'
request_id=$(curl -fsS -D - -o /dev/null "$api/metadata" |
  awk 'tolower($1) == "x-request-id:" { gsub(/\r/, "", $2); print $2 }')
test -n "$request_id"
for _ in {1..5}; do
  if docker compose logs --no-log-prefix backend | jq -es --arg id "$request_id" \
    'any(.[]; .event == "application.started") and any(.[]; .request_id == $id)' >/dev/null; then
    break
  fi
  sleep 1
done
docker compose logs --no-log-prefix backend | jq -es --arg id "$request_id" \
  'any(.[]; .event == "application.started") and any(.[]; .request_id == $id)'
sleep 6
python3 backend/tests/verify_live_security.py "$base"
