#!/bin/sh
# Each common-core program must compile and both executions must succeed
# with exactly the same stdout and stderr bytes (Bible §12).
# Usage: tests/common_check.sh path/to/fks
set -eu
FKS=${1:-fks}
status=0
found=0
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' 0
trap 'exit 1' HUP INT TERM
for f in "$(dirname "$0")"/common/*.fk; do
    [ -f "$f" ] || continue
    found=1
    name=$(basename "$f" .fk)
    # Outside the package: freak refuses files a hangar.toml doesn't list.
    cp "$f" "$tmp/"
    if ! (cd "$tmp" && FREAK_PLAIN=1 freak build "$name.fk") >"$tmp/build.out" 2>"$tmp/build.err"; then
        echo "FAIL  $f (FREAK build)"
        cat "$tmp/build.out" "$tmp/build.err"
        status=1
        continue
    fi
    native_status=0
    script_status=0
    "$tmp/$name" >"$tmp/native.out" 2>"$tmp/native.err" || native_status=$?
    "$FKS" "$f" >"$tmp/script.out" 2>"$tmp/script.err" || script_status=$?
    if [ "$native_status" -eq 0 ] && [ "$script_status" -eq 0 ] &&
       cmp -s "$tmp/native.out" "$tmp/script.out" && cmp -s "$tmp/native.err" "$tmp/script.err"; then
        echo "same  $f"
    else
        echo "DIFF  $f (FREAK exit $native_status; fks exit $script_status)"
        diff -u "$tmp/native.out" "$tmp/script.out" || :
        diff -u "$tmp/native.err" "$tmp/script.err" || :
        status=1
    fi
done
if [ "$found" -eq 0 ]; then
    echo "FAIL  no common-core fixtures found"
    status=1
fi
exit "$status"
