# Optional indexed PNG sprite-sheet packer

The game host loads **explicitly selected local `.fksheet` files** once, before the first frame. The default headless and Windows game hosts do not contain a PNG decoder or link zlib. Use this optional FREAK-native converter at asset production time. Native custom embedders may also call `png_decode(source, output)` (distinct caller-owned ByteBuffers) and then explicitly admit the decoded sheet with `game_sprite_add(name, output)`. No script file access is granted.

## Admitted profile

PNG 8-bit indexed color (type 3), noninterlaced, standard compression/filter method 0, 1–256 RGB palette entries, opaque pixels or **one** fully transparent palette entry. Partial alpha, RGB(A), lower bit depths, Adam7 and APNG are not supported. The parser validates chunk boundaries, ordering, CRCs, palette indices, all five filter modes, zlib Adler-32, exact decompressed length and exact consumption of one zlib stream. Unknown ancillary metadata is ignored after CRC validation; color-management transforms are not applied. Unsupported critical chunks are refused. This is a deliberately constrained asset profile, not a general image viewer, full PNG validator or authenticity mechanism.

Bounds: input ≤16 MiB, chunk count ≤4096, cumulative IDAT ≤4 MiB, width/height ≤4096 and total pixels ≤1,048,576. The output is FKS1: magic `FKS1`, little-endian u32 width, height, palette count, transparent index (`0xffffffff` for no transparency), then exact RGB triples and unsigned row-major pixel indices. Wire fields and palette width are intentional fixed format requirements; the parser/loader/independent Python checks must be updated together if a future version changes them. The file is not a signature or authenticated file format.

The converter does not overwrite existing output. It stages the fully validated sheet in a temporary directory on the current filesystem and uses checked no-replace rename. Run in the destination filesystem; a failed move across filesystems is refused. No power-loss durability claim is made.

## Build

Use FREAK 0.16.1 or later with its matching native runtime headers and a compatible C toolchain. The compression/checksum adapter is small native C; PNG parsing, unfiltering, validation and sheet generation are FREAK. No custom inflater is used. Linux example with an official zlib 1.4 source archive (https://zlib.net/):

```sh
# From examples/png-pack; set these to the exact approved installations.
# ZLIB_DIR contains the unpacked, verified zlib-1.4 source archive.
# FREAK_RUNTIME contains freak_runtime.h for the FREAK compiler in PATH.
printf '%s  %s\n' 02dd159783677a749c04adbdd02b55b8a2bcc7e054f51b76b549199a916ad584 zlib-1.4.tar.gz | sha256sum -c -
mkdir -p build
for f in adler32 crc32 inflate inftrees inffast zutil uncompr; do
  cc -O2 -I"$ZLIB_DIR" -c "$ZLIB_DIR/$f.c" -o "build/$f.o" || exit 1
done
ar rcs build/libfks-z.a build/adler32.o build/crc32.o build/inflate.o build/inftrees.o build/inffast.o build/zutil.o build/uncompr.o
cc -std=c11 -O2 -Wall -Wextra -Werror -I"$FREAK_RUNTIME" -I"$ZLIB_DIR" -c native/zlib_bridge.c -o build/zlib_bridge.o
freak build --llvm --O2 --link=build/zlib_bridge.o --link=build/libfks-z.a -o build/fks-png-pack
python3 test_png.py build/fks-png-pack
# Optional second argument: independently built path to fks-game-headless
```

Windows x86-64: use matching LLVM-MinGW UCRT clang and llvm-ar instead of cc/ar to build the same zlib objects and adapter; build the FREAK converter using `freak build --llvm-text --target=windows-x64 --O2 --link=build/zlib_bridge.o --link=build/libfks-z.a -o build/fks-png-pack.exe`, with `FREAK_CLANG` set to the matching x86-64 Windows target compiler. Windows runtime execution/device use must be qualified on Windows; cross-linking alone is not certification.

The official PNG reference is https://www.w3.org/TR/2025/REC-png-3-20250624/. zlib API reference: https://zlib.net/manual.html. The zlib source is an optional dependency under its own license; pin and verify the archive, preserve its license when distributing a binary, and track its security updates. The local package/normal script VM is not linked with it.

## Usage

```sh
fks-png-pack sprites.png sprites.fksheet
# Pass sprites.fksheet as an additional argument to the game example.
```

The native host admits up to 16 distinct named sheets with combined stored bytes ≤8 MiB. Names are exact strings, not script-resolved paths. The file loader checks the entire binary shape and all palette indices and the host takes an independent copy. Loading another game clears previous sheet admissions. Per-frame crop budget is 262,144 pixels and any individual crop is bounded to 65,536 pixels. `asset::crop` returns a script-owned list `[width, height, transparent, palette, pixels]`: RGB888 `palette`, row-major palette indices, transparency `-1` for opaque. Cache the crop outside repeated rendering in a script-global variable during the first frame. A native custom host may explicitly add a decoded sheet after `game_load` and before the first frame.

```text
pilot mut sprite = nobody
task frame(w,h,dt) {
    if sprite == nobody { sprite = asset::crop("sprites.fksheet", 0, 0, 16, 16) }
    pilot canvas = gfx::buffer(w * h, 0)
    gfx::blit(canvas, w, h, sprite[4], sprite[0], sprite[1], 0, 0, sprite[2])
    gfx::present(canvas, sprite[3])
    give back true
}
```

No graphics/audio capability is enabled for ordinary scripts by this package.

For larger/repeated crops, `asset::pixels(name,x,y,width,height)` returns a VM-owned packed `PixelBuffer` with the same validated palette indices. Cache palette and transparent-index metadata from `asset::crop` (a 1×1 crop suffices to obtain palette metadata), then use the packed buffer directly with `gfx::blit`. Both crop calls share the per-frame crop budget. The native adapter copies bytes into a fresh bounded VM-owned buffer; neither host-owned storage nor pointers are exposed to scripts.
