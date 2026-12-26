"""Pure device-mock qualification. All timings from the mock are meaningless."""
import csv
import pathlib
import struct
import subprocess
import sys
import tempfile
import wave

probe = pathlib.Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    root = pathlib.Path(tmp)
    for name, rate in [("drone.wav", 48000), ("hit.wav", 44100)]:
        with wave.open(str(root / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(struct.pack("<h", 1000) * 64)
    rows_total = 0
    profiles = 0
    for block in (2, 5, 10, 20):
        for depth in (2, 3, 4):
            args = [str(probe), str(block), str(depth), "2", str(root/"drone.wav"), str(root/"hit.wav")]
            text = subprocess.run(args, text=True, capture_output=True, check=True).stdout.splitlines()
            meta = {k: int(v) for k, v in (part.split("=", 1) for part in text[0][2:].split(", "))}
            rows = [{k:int(v) for k, v in row.items()} for row in csv.DictReader(text[2:])]
            assert meta["submitted"] == len(rows) == 2000 // block, meta
            profiles += 1
            rows_total += len(rows)
            assert meta["drain_candidates"] == meta["timeouts"] == meta["cursor_unavailable"] == 0, meta
            assert meta["rate"] == 48000 and meta["frames"] == 48 * block
            assert text[1].startswith("# marker_driver_cursor_ns_lower="), text[1]
            m = {k:int(v) for k,v in (part.split("=",1) for part in text[1][2:].split(", "))}
            assert 0 <= m["marker_driver_cursor_ns_lower"] <= m["upper"]
            last = 0
            for i, row in enumerate(rows):
                assert row["block"] == i and last <= row["played_frames"] <= i*meta["frames"], row
                last = row["played_frames"]
                assert row["pending_frames"] == i*meta["frames"]-row["played_frames"]
                assert 0 <= row["pending_frames"] <= (depth-1)*meta["frames"]
                assert 1 <= row["free_slots"] <= depth
    for bad in [
        [str(probe), "0","2","2", str(root/"drone.wav"), str(root/"hit.wav")],
        [str(probe), "5","5","2", str(root/"drone.wav"), str(root/"hit.wav")],
        [str(probe), "5","2","0", str(root/"drone.wav"), str(root/"hit.wav")],
        [str(probe), "5","2","2", str(root/"missing.wav"), str(root/"hit.wav")],
    ]:
        assert subprocess.run(bad, capture_output=True).returncode != 0, bad
    print(f"{profiles} FIFO mock profiles, {rows_total} exact queue/position rows, four refusal cases")
