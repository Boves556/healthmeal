#!/usr/bin/env bash
set -euo pipefail

mkdir -p reports/security
reports="$PWD/reports/security"
scratch=$(mktemp -d "$PWD/reports/security-scratch.XXXXXX")
trap 'rm -rf -- "$scratch"' EXIT

failed=0
check() {
  local name=$1
  local status=0
  shift
  "$@" || status=$?
  if (( status != 0 )); then
    printf '%s failed (exit %s)\n' "$name" "$status" >&2
    failed=1
  fi
}

git_dir=$(git rev-parse --path-format=absolute --git-common-dir)
check gitleaks docker run --rm -v "$git_dir:/repo/.git:ro" -w /repo \
  -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/repo \
  ghcr.io/gitleaks/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f \
  git --redact=100 --exit-code 23 --log-opts=--all /repo

audit_python() {
  docker run --rm healthmeal-backend:local python -m pip freeze > "$scratch/requirements.txt" || return
  docker run --rm --user "$(id -u):$(id -g)" -v "$scratch:/scan:ro" -v "$reports:/reports" --entrypoint sh \
    healthmeal-backend:local -ec '
      python -m venv /tmp/audit
      /tmp/audit/bin/python -m pip install --no-cache-dir "pip-audit==2.10.1"
      /tmp/audit/bin/pip-audit --cache-dir /tmp/audit-cache --strict --disable-pip --no-deps -r /scan/requirements.txt \
        --format json --output /reports/pip-audit.json
    '
}
check pip-audit audit_python

scan_image() {
  local name=$1
  local status=0
  docker image save -o "$scratch/image.tar" "healthmeal-$name:local" || return
  mkdir -p "$scratch/trivy" || return
  docker run --rm --user "$(id -u):$(id -g)" -v "$scratch:/scan:ro" -v "$reports:/reports" \
    -v "$scratch/trivy:/cache" aquasec/trivy:0.69.3 image \
    --cache-dir /cache --timeout 8m --scanners vuln --format json --output "/reports/trivy-$name.json" \
    --input /scan/image.tar || return
  jq -er '
    if .SchemaVersion != 2 then error("Invalid Trivy report") else
      [.Results[]? | .Target as $target | .Class as $class | .Vulnerabilities[]? |
        select(.Severity == "HIGH" or .Severity == "CRITICAL") |
        {target: $target, class: $class, id: .VulnerabilityID, package: .PkgName,
         installed: .InstalledVersion, fixed: .FixedVersion, severity: .Severity}]
    end' "$reports/trivy-$name.json" > "$reports/trivy-$name-gate.json" || return
  jq -e 'length == 0' "$reports/trivy-$name-gate.json" || status=$?
  if (( status != 0 )); then
    jq -c '.[]' "$reports/trivy-$name-gate.json"
  fi
  return "$status"
}
for image in backend frontend postgres; do
  check "Trivy $image" scan_image "$image"
done
exit "$failed"
