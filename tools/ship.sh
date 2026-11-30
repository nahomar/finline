#!/bin/zsh
# Commit and push FINline only if every test passes. Usage: ship.sh <message file> <paths...>
cd "$(dirname "$0")/.." || exit 1
msg=$1; shift
.venv/bin/python -m pytest -q > /tmp/finline-pytest.txt 2>&1
code=$?
tail -1 /tmp/finline-pytest.txt
if [ $code -ne 0 ]; then echo "TESTS FAILED: not committed"; grep -E "^FAILED|^ERROR" /tmp/finline-pytest.txt | head; exit 1; fi
git add "$@" && git commit -q -F "$msg" && git push -q origin HEAD 2>&1 | tail -1
git log --oneline | head -1
