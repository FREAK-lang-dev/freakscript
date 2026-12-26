#!/usr/bin/env python3
"""Independent Python PNG generator and byte-exact converter tests."""
import binascii
import pathlib
import random
import struct
import subprocess
import sys
import tempfile
import zlib

SIG = b'\x89PNG\r\n\x1a\n'
PAL = bytes([0, 0, 0, 255, 0, 0, 0, 255, 0])

def chunk(tag, data):
    body = tag + data
    return struct.pack('>I', len(data)) + body + struct.pack('>I', binascii.crc32(body))

def hdr(w=3, h=2, depth=8, color=3, compression=0, filter_method=0, interlace=0):
    return chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, depth, color, compression, filter_method, interlace))

def paeth(a, b, c):
    return min((a,b,c), key=lambda x: abs(a+b-c-x))

def filtered(pixels, w, h, filters):
    result = bytearray()
    for y in range(h):
        kind = filters[y % len(filters)]
        result.append(kind)
        for x in range(w):
            at = y*w+x
            a = pixels[at-1] if x else 0
            b = pixels[at-w] if y else 0
            c = pixels[at-w-1] if x and y else 0
            pred = [0,a,b,(a+b)//2,paeth(a,b,c)][kind]
            result.append((pixels[at]-pred)&255)
    return bytes(result)

def sheet(w,h,palette,t,pixels):
    return struct.pack('<4sIIII', b'FKS1', w,h,len(palette)//3,t) + palette + pixels

def main():
    exe = str(pathlib.Path(sys.argv[1]).resolve())
    n = 0
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        def case(name, png, expected=None):
            nonlocal n
            src, dst = d / (name+'.png'), d / (name+'.fksheet')
            src.write_bytes(png)
            result = subprocess.run([exe,str(src),str(dst)], cwd=d, capture_output=True, timeout=5)
            if expected is not None:
                assert result.returncode == 0, (name,result.stderr,result.stdout)
                assert dst.read_bytes() == expected, name
            else:
                assert result.returncode != 0 and not dst.exists(), (name,result.returncode,result.stderr)
            n += 1
        rng = random.Random(177)
        for w,h in [(1,1),(3,2),(31,17),(257,9)]:
            palette = PAL if w<10 else bytes(range(256))*3
            pixels=bytes(rng.randrange(len(palette)//3) for _ in range(w*h))
            for k in range(5):
                compressed = zlib.compress(filtered(pixels,w,h,[k]))
                a = hdr(w,h)+chunk(b'PLTE',palette)+chunk(b'tRNS',b'\xff\x00')+chunk(b'tEXt',b'Name\0FreakGrep')
                data=chunk(b'IDAT',compressed[:3])+chunk(b'IDAT',b'')+chunk(b'IDAT',compressed[3:])
                case(f'{w}-{h}-filter{k}', SIG+a+data+chunk(b'IEND',b''), sheet(w,h,palette,1,pixels))
        pixels=bytes([0,1,2,2,1,0])
        raw=filtered(pixels,3,2,[0,4])
        compressed=zlib.compress(raw)
        base=SIG+hdr()+chunk(b'PLTE',PAL)
        end=chunk(b'IEND',b'')
        valid=base+chunk(b'IDAT',compressed)+end
        case('opaque',valid,sheet(3,2,PAL,0xffffffff,pixels))
        for name,val in [('bad-signature',b'badpng!!'+valid[8:]), ('tail',valid+b'\0'),('truncated',valid[:-1]),('bad-crc', valid[:-1]+bytes([valid[-1]^1])),('missing-PLTE',SIG+hdr()+chunk(b'IDAT',compressed)+end), ('duplicate-PLTE',base+chunk(b'PLTE',PAL)+chunk(b'IDAT',compressed)+end),('bad-palette-length',SIG+hdr()+chunk(b'PLTE',PAL[:-1])+chunk(b'IDAT',compressed)+end),('bad-index',base+chunk(b'IDAT',zlib.compress(b'\x00\x00\x01\x03\x00\x02\x01\x00'))+end),('bad-filter',base+chunk(b'IDAT',zlib.compress(bytes([5])+raw[1:]))+end),('bad-adler',base+chunk(b'IDAT',compressed[:-1]+bytes([compressed[-1]^1]))+end),('extra-stream',base+chunk(b'IDAT',compressed+compressed)+end),('extra-byte',base+chunk(b'IDAT',compressed+b'\0')+end),('short-output',base+chunk(b'IDAT',zlib.compress(raw[:-1]))+end),('long-output',base+chunk(b'IDAT',zlib.compress(raw+b'\0'))+end),('unknown-critical',base+chunk(b'ABCD',b'')+chunk(b'IDAT',compressed)+end),('apng',base+chunk(b'acTL',struct.pack('>II',1,0))+chunk(b'IDAT',compressed)+end),('trns-partial',base+chunk(b'tRNS',b'\x80')+chunk(b'IDAT',compressed)+end),('trns-multiple',base+chunk(b'tRNS',b'\0\0')+chunk(b'IDAT',compressed)+end),('trns-too-long',base+chunk(b'tRNS',b'\xff'*4)+chunk(b'IDAT',compressed)+end),('trns-before-plte',SIG+hdr()+chunk(b'tRNS',b'\0')+chunk(b'PLTE',PAL)+chunk(b'IDAT',compressed)+end),('trns-after-data',base+chunk(b'IDAT',compressed)+chunk(b'tRNS',b'\0')+end),('separated-idat',base+chunk(b'IDAT',compressed[:5])+chunk(b'tEXt',b'a\0b')+chunk(b'IDAT',compressed[5:])+end),('reserved-bit',base+chunk(b'abcd',b'')+chunk(b'IDAT',compressed)+end),('bad-tag',base+chunk(b'ab!D',b'')+chunk(b'IDAT',compressed)+end),('duplicate-header',base+hdr()+chunk(b'IDAT',compressed)+end),('empty-idat',base+chunk(b'IDAT',b'')+end),('missing-iend',base+chunk(b'IDAT',compressed)),('bad-iend',base+chunk(b'IDAT',compressed)+chunk(b'IEND',b'x'))]:
            case(name,val)
        for name, badhdr in [('zero-dim',hdr(w=0)),('huge-dim',hdr(w=5000)),('huge-pixels',hdr(w=2000,h=2000)),('rgb',hdr(color=2)),('rgba',hdr(color=6)),('depth-4',hdr(depth=4)),('bad-compression',hdr(compression=1)),('bad-filter-method',hdr(filter_method=1)),('interlaced',hdr(interlace=1))]:
            case(name,SIG+badhdr+chunk(b'PLTE',PAL)+chunk(b'IDAT',compressed)+end)
        src=d/'opaque.png'; dst=d/'existing.fksheet'; dst.write_bytes(b'preserve')
        p=subprocess.run([exe,str(src),str(dst)],cwd=d,capture_output=True,timeout=5)
        assert p.returncode!=0 and dst.read_bytes()==b'preserve'
        n+=1
        assert not list(d.glob('fks-png-pack-*')), 'staged directory leaked'
        if len(sys.argv) > 2:
            headless = str(pathlib.Path(sys.argv[2]).resolve())
            case('game',base+chunk(b'tRNS',b'\0')+chunk(b'IDAT',compressed)+end,sheet(3,2,PAL,0,pixels))
            script = d/'sprite.fks'
            script.write_text('''pilot mut sprite = nobody
pilot mut palette = nobody
task frame(w,h,dt) {
 if sprite == nobody {
  pilot crop = asset::crop("game.fksheet", 1,0,2,2)
  assert(crop[0]==2 and crop[1]==2 and crop[2]==0)
  palette = crop[3]
  sprite = asset::pixels("game.fksheet", 1,0,2,2)
  assert(type_of(sprite)=="PixelBuffer" and sprite[0]==1 and sprite[1]==2 and sprite[2]==1 and sprite[3]==0)
 }
 pilot canvas = gfx::buffer(w*h,0)
 assert(gfx::blit(canvas,w,h,sprite,2,2,0,0,0)==3)
 gfx::present(canvas,palette)
 give back true
}
''')
            args = [headless,str(script),'2','2','1','4']
            p=subprocess.run(args+['game.fksheet'],cwd=d,capture_output=True,timeout=5)
            assert p.returncode==0 and b'frames 4, final bytes 16' in p.stdout, p
            n+=1
            p=subprocess.run(args,cwd=d,capture_output=True,timeout=5)
            assert p.returncode!=0 and b'unadmitted sprite crop' in p.stderr, p
            n+=1
            (d/'invalid.fksheet').write_bytes((d/'game.fksheet').read_bytes()[:-1])
            p=subprocess.run(args+['invalid.fksheet'],cwd=d,capture_output=True,timeout=5)
            assert p.returncode!=0 and b'admit sprite sheet' in p.stderr, p
            n+=1
    print(f'{n}/{n} PNG exact and refusal controls passed')
if __name__=='__main__': main()
