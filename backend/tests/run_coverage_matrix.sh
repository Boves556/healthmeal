#!/bin/sh
set -eu

mode=${1:-}
case "$mode" in
    csv|combined) shift ;;
    *) printf '%s\n' 'Usage: sh tests/run_coverage_matrix.sh csv|combined [pytest arguments]' >&2; exit 2 ;;
esac
if [ "$mode" = combined ]; then
    case "${HEALTHMEAL_TEST_DB_NAME:-}" in
        ?*_test) ;;
        *) printf '%s\n' 'Set HEALTHMEAL_TEST_DB_NAME to an isolated _test database.' >&2; exit 2 ;;
    esac
    test "${POSTGRES_DB:-}" = "$HEALTHMEAL_TEST_DB_NAME"
fi

reports=${TEST_REPORT_DIR:-reports/backend-$mode}
mkdir -p "$reports"
export COVERAGE_FILE="$reports/.coverage"
export CATALOGUE_SOURCE=csv
unset HEALTHMEAL_MIGRATION_DB_TEST HEALTHMEAL_SEED_DB_TEST HEALTHMEAL_CATALOGUE_DB_TEST HEALTHMEAL_FEEDBACK_DB_TEST
coverage erase

run_suite() {
    name=$1
    shift
    coverage run --parallel-mode -m pytest -q -p no:cacheprovider --junitxml="$reports/$name.xml" "$@"
}

run_suite csv "$@"
if [ "$mode" = combined ]; then
    HEALTHMEAL_MIGRATION_DB_TEST=1 run_suite migration tests/test_database_migration.py "$@"
    HEALTHMEAL_SEED_DB_TEST=1 run_suite seed tests/test_seed_catalogue.py "$@"
    HEALTHMEAL_CATALOGUE_DB_TEST=1 HEALTHMEAL_FEEDBACK_DB_TEST=1 run_suite postgres "$@"
fi
coverage combine
coverage report -m
coverage xml -o "$reports/coverage.xml"
coverage json -o "$reports/coverage.json"
