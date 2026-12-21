#!/bin/sh
# Times each bench/*.fks under fks (and python3 when present), best of 3.
# usage: bench/run.sh path/to/fks
FKS=${1:-fks}
dir=$(dirname "$0")
best() { b=999999; for _ in 1 2 3; do s=$(date +%s%N); "$@" >/dev/null; e=$(( ($(date +%s%N)-s)/1000000 )); [ $e -lt $b ] && b=$e; done; echo $b; }
printf '%-12s %8s %8s\n' bench fks python3
for f in "$dir"/*.fks; do
    n=$(basename "$f" .fks)
    a=$(best "$FKS" "$f")
    p=-; [ -f "$dir/$n.py" ] && command -v python3 >/dev/null && p=$(best python3 "$dir/$n.py")
    printf '%-12s %6sms %6sms\n' "$n" "$a" "$p"
done
