#!/usr/bin/env bash
set -euo pipefail

repository="$(git rev-parse --show-toplevel)"
revision="$(git rev-parse HEAD)"
consumer="$(mktemp -d)"
trap 'rm -rf "$consumer"' EXIT

cd "$consumer"
git init -q
cat > .pre-commit-config.yaml <<CONFIG
repos:
  - repo: "$repository"
    rev: "$revision"
    hooks:
      - id: no-tuple-returns
CONFIG

printf 'def result():\n    return [(1, 2)]\n' > example.py
git add .pre-commit-config.yaml example.py
status=0
uv tool run --from prek==0.5.12 prek run --all-files > hook.log 2>&1 || status=$?
cat hook.log
test "$status" -eq 1
grep -F 'example.py:2:5: NTR001' hook.log

printf 'def result():\n    return [1, 2]\n' > example.py
uv tool run --from prek==0.5.12 prek run --all-files
