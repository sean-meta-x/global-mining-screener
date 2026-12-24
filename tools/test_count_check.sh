#!/usr/bin/env bash
# fix34 B3 / fix34h: a PR may not collect fewer tests than its base. Both counts must be one positive integer
# each (empty, multi-line, non-numeric or 0 = a broken count -> FAIL, never a silent pass).
#   HEAD_N=<this PR's count> BASE_N=<base's count> bash tools/test_count_check.sh
# (environment, not arguments: a multi-line value survives intact on every platform)
set -u
head_n="${HEAD_N-}"
base_n="${BASE_N-}"
re='^[1-9][0-9]*$'
nl=$'\n'
cr=$'\r'
for v in "$head_n" "$base_n"; do
  case "$v" in
    *"$nl"*|*"$cr"*) echo "::error title=test count::a test count spans several lines: '$v'"; exit 1 ;;
  esac
done
if ! [[ "$head_n" =~ $re ]]; then
  echo "::error title=test count::this PR's test count is not a positive integer: '$head_n'"; exit 1
fi
if ! [[ "$base_n" =~ $re ]]; then
  echo "::error title=test count::the base's test count is not a positive integer: '$base_n'"; exit 1
fi
echo "collected: this PR $head_n, base $base_n"
if (( head_n < base_n )); then
  echo "::error title=test count::$head_n collected, base had $base_n"; exit 1
fi
