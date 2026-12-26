# Experimental FreakScript game host

This is an opt-in host, not a graphics API silently added to ordinary `fks`.
Game logic stays in FreakScript. The host owns the native window, keyboard
events and reusable RGBA buffer. No additional compiler/runtime, external
graphics library or JSON serialization is needed.

## Run

Windows (FREAK 0.16.1, V3.5 LLVM and the supported Windows toolchain):

```powershell
cd examples/game-window
freak build --O2
.\src\main.exe ..\christmas-lantern.fks
```

The foreground window uses the existing Win32/GDI UI implementation. Arrows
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

## Embedding your own host

Import `game_load`, `game_step`, `game_set_key`, `game_clear_keys`,
`game_error` from the FreakScript package. Load with source/name/dimensions/
scale; poll input, update held keys and call `game_step(delta_ms, out)` with
a caller-owned reusable ByteBuffer. Status 0 means a complete RGBA frame,
1 means clean stop, 2 means error (see game_error); stopped/failed frames
have no bytes. The engine is single-VM and not reentrant.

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
Only time is granted; module-loading, filesystem and process operations
are excluded from the example host. Use trusted local scripts.

## Qualification and limitations

The deterministic test suite exercises exact RGBA bytes, nearest-neighbor
scaling, malformed palette/size/argument types, invalid indices, failed
buffer reuse, held/released keys and focus loss, persistent VM state,
frame completion/refusal, blocked file access and time capability checks.
The native window entry is type-checked and its Windows LLVM IR is emitted
on Linux. A real Windows GUI/input run remains to be performed. Audio and
overlapping, nonblocking playback are **not implemented**. There is no
claim of certified 60 FPS, low-latency audio or platform-independent window
support. A future audio backend needs independent device, lifetime, mixing,
latency and failure tests.
