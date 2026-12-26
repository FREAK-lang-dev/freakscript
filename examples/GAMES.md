# Experimental FreakScript game host

This is an opt-in host, not a graphics API silently added to ordinary `fks`.
Game logic stays in FreakScript. The host owns the native window, keyboard
events and reusable RGBA buffer. No additional compiler/runtime, external
graphics library or JSON serialization is needed.

## Run

Windows (FREAK 0.16.1, V3.5 LLVM and the supported Windows toolchain):

```powershell
cd examples/game-window
.\build.ps1
.\src\main.exe ..\christmas-lantern.fks
```

The foreground window uses the existing Win32/GDI UI implementation. The build script compiles the small WinMM transport with the same supported LLVM-MinGW UCRT toolchain; pass `-RuntimeDir` if FREAK is not on its ordinary installed path. Arrows
or WASD move the lantern, Space brightens it, Escape stops the game.
The optional arguments after the file are logical width, height and integer
scale, e.g. `160 90 4`. Default output is 640×360. Linux and macOS do **not**
have a native std::ui window backend in this release.

Portable (including Linux) deterministic headless runner:

```sh
cd examples/game-headless
freak build --O2
./src/main ../christmas-lantern.fks 160 90 4 120
```

The headless runner simulates a 16 ms timestep with no device input. It measures
frame work, excluding time to initialize the VM and without display or sleep.
It does not establish window presentation or input-to-photon latency.

## Script contract

Define a top-level task `frame(width, height, dt_ms)`. Top-level initialization
runs once; the host calls frame repeatedly with persistent VM state. Return
`true` after exactly one `gfx::present(pixels, palette)` call, or `false` to stop.
A completed frame is published only after the callback returns successfully.

- `pixels`: row-major list of exactly width × height integer palette indices.
- `palette`: list of 1–256 integer colors encoded as 0xRRGGBB (0–16777215).
  Colors can change each frame. Expansion to opaque RGBA8 and integer
  nearest-neighbor scaling happen in native FREAK, not a script loop.
- `gfx::blit(dst, dw, dh, src, sw, sh, x, y, transparent)`: copy an indexed
  sprite into an existing framebuffer in place; returns the number of pixels
  written. Use -1 for opaque or an index 0–255 to skip. Signed coordinates
  clip safely, fully clipped operations write zero pixels, and source and
  destination must be distinct lists. Exact dimensions and complete source
  plus clipped-destination cells are checked before any write. Unrelated
  destination cells remain untouched; final presentation still checks the
  full framebuffer. Work is charged against the VM step budget (validation
  and candidate copies), and each list is capped at 1,048,576 cells.
- `input::down("left")`: held key, not an event pulse. Other admitted names:
  right, up, down, space, enter, escape and lowercase a–z. Unknown names
  are refused. Native key-up and focus loss release held state.
- `time::monotonic_ns()` and `time::monotonic_ms()`: elapsed-time clocks;
  do not compare with `time::now_ms()` (wall clock). The existing
  `time::sleep_ms(n)` remains available to hosts that grant time, but the
  window backend already paces the frame; no extra sleep is needed.

Example:

```fks
pilot mut pixels = []
pilot palette = [0, 16711680]
task frame(w, h, dt) {
    if input::down("escape") { give back false }
    if pixels.length() == 0 { repeat w*h times { pixels.push(0) } }
    if input::down("space") { pixels[0] = 1 }
    else { pixels[0] = 0 }
    gfx::present(pixels, palette)
    give back true
}
```

## Audio: optional preloaded WAV assets

The host now supports four independent, overlapping voices, linear volume,
looping, one-shot playback, stop and playback-state queries. Start the audio
demo from a directory containing two user-selected PCM16 files:

```powershell
cd examples/game-window
.\build.ps1
.\src\main.exe ..\audio-demo.fks 160 90 4 drone.wav hit.wav
```

Files must be 44.1 kHz or 48 kHz, mono or stereo, little-endian PCM16 WAV.
The native launcher explicitly preloads each path passed after the geometry;
its exact argument string is the asset name the script uses. File reads and
WAV parsing are bounded and happen before the first frame; the script cannot
load an arbitrary path. Unsupported/malformed WAVs fail before device open.
No audio assets means no device open. Look up `examples/audio-demo.fks` for a
loop with an overlapping stinger and Space-triggered playback.

Inside `frame`:

- `audio::play("drone.wav", 0.3, true)` schedules a voice and returns a positive
  handle, or 0 for an unknown asset, invalid volume or exhausted voice slots.
  Volume is a finite number in [0,1], quantized to 1/1000; loop is bool.
- `audio::stop(handle)` stops **future mixing** for that handle and returns
  true if it was active. Stale handles do not control subsequent voices.
- `audio::playing(handle)` reports whether a voice still has samples to mix,
  not whether the output hardware has physically played the last queued sample.
  The device might still contain previously queued audio after stop.
- Calls do not wait for playback to finish, allocate a new device or read audio
  files. PCM clips and voice state persist across frames. No background VM
  thread or callback touches FREAK-owned state.

Audio is mixed in FREAK to 48 kHz stereo signed PCM16 using integer-phase
linear interpolation, per-voice volume and saturating summation after all
voices. The mixer bounds each WAV to 16 MiB, total retained PCM to 32 MiB,
assets to 16, concurrent voices to 4, chunk count to 1024 and output blocks
to 4096 frames. Ordinary game scripts do not need an audio device.
The WinMM transport copies 5 ms blocks to four independent driver-owned
slots (at most 20 ms of application queue), never overwrites an in-flight
slot and never waits for a slot. Window/frame pacing, OS driver latency and
underruns still require hardware measurements; a queue target is not a
guarantee of <20 ms audible response. Driver open/reset/close may block.
Audio cannot be interrupted independently after already mixed into device
buffers; stop affects subsequent blocks. WAV decoding does not support
compressed audio or WAVE_FORMAT_EXTENSIBLE.

For portable qualification (no device required), after building the headless
runner, execute `sh tests/audio_smoke.sh examples/game-headless/src/main examples/audio-demo.fks`
from the repository root. It generates short, non-musical synthetic
PCM fixtures and validates 120 frame outputs plus exact mixed-output byte
counts.

## Embedding your own host

Import `game_load`, `game_step`, `game_set_key`, `game_clear_keys`,
`game_error` from the FreakScript package. Load with source/name/dimensions/
scale; poll input, update held keys and call `game_step(delta_ms, out)` with
a caller-owned reusable ByteBuffer. Status 0 means a complete RGBA frame,
1 means clean stop, 2 means error (see game_error); stopped/failed frames
have no bytes. The engine is single-VM and not reentrant. Host applications may admit a WAV buffer with
`game_audio_add(name, wav)`, or explicitly preload a file with
`game_audio_add_file(name, path)` after a successful game_load and before the
first frame. `game_audio_mix(frames, out)` provides bounded PCM blocks;
`game_audio_active()`, `game_audio_sample_rate()` and `game_audio_frame_bytes()`
let native transports consume that format without duplicating the mixer.

For other embedding APIs, `fks_arg_indexed_rgba(indexed_arg, palette_arg,
width, height, scale, out)` copies from two list arguments of a paused host
call. It checks bounds, exact sizes, all types and all indices first.
Malformed calls clear the destination and return false. A caller supplies
a live ByteBuffer and retains ownership; only read it after success.

The host caps the output at 1,048,576 pixels (4 MiB), scale at 8, and each
frame at 2 million VM instructions, 500,000 cells of compacted live arena at collection and successful frame/load boundaries, call depth 128 and
4,096 host calls. The timestep is clamped to 0–250 ms to avoid giant physics
steps after stalls. These are engineering limits, not a secure sandbox:
native calls, notably sleep, are not preempted by instruction budgets.
Only time is granted; arbitrary script filesystem/process/module operations
are excluded. WAV file reads are explicit launcher-side admissions. Use trusted local scripts.

## Qualification and limitations

The deterministic test suite exercises exact RGBA bytes, nearest-neighbor
scaling, malformed palette/size/argument types, invalid indices, failed
buffer reuse, held/released keys and focus loss, persistent VM state,
frame completion/refusal, blocked file access and time capability checks.
The native window entry is type-checked and its Windows LLVM IR is emitted
on Linux. The full audio-enabled PE x86-64 executable has also been linked
with the official LLVM-MinGW UCRT toolchain; the tested import table includes
WINMM.dll and the expected waveform output APIs. A real Windows GUI/input
and audio-device run remains to be performed. Mock WinMM controls exercise
buffer ownership, full queue refusal, buffer reuse and failed open/write/reset/
close paths. The actual device and driver latency remain unqualified. There
is no claim of certified 60 FPS, <20 ms audible response or platform-independent
window support.

A report-only benchmark, separate from deterministic acceptance, can be
run after `freak build tests/audio_test.fk --O2` using the generated test
executable with `--bench`: it reports nanoseconds for 1,000 checked 240-frame
blocks of four concurrent voices (two sample rates, mono and stereo) and
validates each sample outside the timed interval. The benchmark excludes
device I/O and window pacing. See [measurements](../bench/game-qualification/README.md).
