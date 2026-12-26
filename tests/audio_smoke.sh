#!/bin/sh
set -eu
host=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
demo=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT HUP INT TERM
cd "$dir"
# Short, non-musical synthetic signals solely for fixture qualification.
python3 - <<'PY'
import struct,wave
for name,rate,frames,value in (("drone.wav",48000,64,1000),("hit.wav",44100,128,-2000)):
    with wave.open(name,"wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<h",value)*frames)
PY
out=$("$host" "$demo" 4 4 1 120 drone.wav hit.wav)
printf '%s\n' "$out"
printf '%s\n' "$out" | grep '^frames 120, final bytes 64, frame work '
printf '%s\n' "$out" | grep '^audio bytes 368640$'
