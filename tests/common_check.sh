#!/bin/sh
# Builds each tests/common/*.fk with FREAK and runs it under fks too; the
# outputs must match (bible §12). usage: tests/common_check.sh path/to/fks
FKS=${1:-fks}
status=0
tmp=$(mktemp -d)
for f in "$(dirname "$0")"/common/*.fk; do
    name=$(basename "$f" .fk)
    # outside the package: freak refuses files a hangar.toml doesn't list
    cp "$f" "$tmp/"
    (cd "$tmp" && FREAK_PLAIN=1 freak build "$name.fk" >/dev/null 2>&1)
    a=$("$tmp/$name" 2>&1)
    b=$("$FKS" "$f" 2>&1)
    if [ "$a" = "$b" ]; then echo "same  $f"; else echo "DIFF  $f"; echo "--- freak"; echo "$a"; echo "--- fks"; echo "$b"; status=1; fi
done
rm -rf "$tmp"
exit $status
