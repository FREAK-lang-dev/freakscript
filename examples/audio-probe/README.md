# Experimental event-driven Windows audio queue qualification

The ordinary Windows game host still uses four 5 ms buffers and submits
between game frames. It does not claim an audible <20 ms response.
This separate device-only probe tests shorter/longer queues without window
pacing, and without an audio thread calling FREAK or changing system timer
resolution. It waits on native WinMM completion events and rechecks queue
ownership after resetting the event. The existing GUI polling path
and four-slot default remain unchanged.

Build on Windows with the qualified FREAK 0.16.1 + LLVM-MinGW UCRT toolchain:

```powershell
cd examples/audio-probe
.\build.ps1
.\src\main.exe 5 2 4 drone.wav hit.wav > result.csv
```

Arguments: block length in ms (2–20), queue depth 2–4, duration 2–10 s,
two explicitly admitted PCM16 WAV files. The first is a loop; the second
is a nonlooping marker, started at a deterministic midpoint of the
submission sequence. Low gain is set for each. Use quiet local test tones.
There is no disk I/O or printing in the timed playback loop after loading;
measurements are buffered in reserved lists, and printed after shutdown.

For a matched matrix (avoid interpreting first startup sample as a steady
state claim), repeat each block size (2, 5, 10, 20 ms) with depths 2, 3, 4
under the same device, format, load and system volume. Record driver/device,
Windows build, CPU, sound settings and whether the device uses USB,
Bluetooth, or wired output. Bluetooth in particular adds transport latency.
Use consistent profiles and keep failed/incomplete runs.

```powershell
foreach ($block in 2,5,10,20) {
  foreach ($depth in 2,3,4) {
    .\src\main.exe $block $depth 4 drone.wav hit.wav > "probe-$block-$depth.csv"
    if ($LASTEXITCODE -ne 0) { Write-Warning "Probe failed: $block/$depth" }
  }
}
python analyze.py probe-5-2.csv probe-5-4.csv
```

The analyzer accepts UTF-8, UTF-8 BOM and the UTF-16 BOM output of Windows PowerShell 5.

Interpretation:
- mix time, submit time, cursor query time, queue occupancy and timeout counts
  are separate. A drained queue while still producing is a **candidate**
  underrun, not a proven audible dropout.
- WinMM `waveOutGetPosition` only measures its stream cursor. The probe asks
  for TIME_SAMPLES, refuses fallback formats, regression, impossible
  positions and long sessions exceeding the counter. Negative cursor and
  pending values mean unavailable; no fabricated estimate.
- The bracket for the marker is bounded by the observations before and after
  the reported playback position crosses the marker's first queued sample.
  The lower bound is zero if no observation was made after its play request.
  Cursor position does not guarantee DAC, speaker, wireless, or audible
  latency. To establish physical end-to-end delay, use a calibrated
  synchronized capture/loopback setup with timestamped trigger and recorded
  output waveform. Do not equate this CSV bracket with physical latency.
- Select a low-latency profile only after checking repeated driver cursor
  samples, continuous playback, tails and audible dropout controls on
  real hardware. A small queue in the device-only probe is not necessarily
  safe for the window host's 16 ms pacing. A faster game pump will require
  an independently qualified frame-pacing change.

References: [Microsoft event callback](https://learn.microsoft.com/en-us/windows/win32/multimedia/using-an-callback-to-process-driver-messages),
[driver stream position](https://learn.microsoft.com/en-us/windows/win32/api/mmeapi/nf-mmeapi-waveoutgetposition).

Qualification: actual PE x86-64 cross-link with official LLVM-MinGW UCRT;
deterministic FIFO mock for all 12 profiles checks exact queue/position work
counts, wait-race and failure behavior. Mock timings are deliberately
not benchmark evidence. Live Windows hardware must be tested separately.
