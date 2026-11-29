#!/usr/bin/env bash
# Walk through every feature of the validator. Run from the repository root:
#   ./scripts/demo.sh
# Press Enter between steps (or set DEMO_NO_PAUSE=1 to run straight through).

set -u
cd "$(dirname "$0")/.."

if command -v device-validator >/dev/null 2>&1; then
    DV=(device-validator)
else
    DV=(python3 -m device_validator)
    export PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}"
fi

step() {
    printf '\n\033[1;36m==> %s\033[0m\n' "$1"
    shift
    printf '$ device-validator %s\n' "$*"
    "${DV[@]}" "$@"
    printf '\033[2m(exit code %s)\033[0m\n' "$?"
    if [ -z "${DEMO_NO_PAUSE:-}" ]; then read -r -p "" _; fi
}

step "Version" --version
step "The built-in rule catalog" rules
step "A clean file: exit 0" check --file examples/clean.yaml
step "Type errors: exit 1, with path, rule ID, severity and a fix" check --file examples/errors.yaml
step "Broken YAML: exit 2, no crash, the file content is never echoed" check --file examples/broken.yaml
step "Secrets are masked" check --file examples/secrets.yaml --verbose
step "Unsafe YAML tags are rejected, never executed" check --file tests/fixtures/malformed/unsafe_tag.yaml
step "A YAML alias bomb is stopped" check --file tests/fixtures/malformed/alias_bomb.yaml
step "Warnings pass by default" check --file tests/fixtures/invalid/warnings_only.yaml
step "...and fail with --strict" check --file tests/fixtures/invalid/warnings_only.yaml --strict
step "A whole directory at once" check --file tests/fixtures/valid
step "JSON report for CI" check --file tests/fixtures/invalid/out_of_range.yaml --format json
step "A custom rules file for another plugin (SR-IOV)" check --rules-file examples/profiles/sriov-network.yaml --file examples/sriov-config.json
step "The same rules file catching mistakes" check --rules-file examples/profiles/sriov-network.yaml --file tests/fixtures/sriov/bad_config.json

printf '\n\033[1;36m==> Tests and coverage\033[0m\n'
python3 -m pytest -q --cov=device_validator --cov-fail-under=85
