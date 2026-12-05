"""Build an IPS patch that repaints Black Gold's flag bumpers as plain red bumpers.

usage: make_patch.py STATE.ss ROM.gba OUT.ips EXPORT.png [EDITED.png]
EXPORT gets the top of the table at 1:1. With EDITED (a hand-painted copy of the
original art) only her pixels are used, and the automatic repaint is skipped.
STATE must be an mGBA save state with the top of the Black Gold table in BG0.
"""
import math
import sys

from PIL import Image

state, rom_path, out_path, preview_path = sys.argv[1:5]
s = open(state, 'rb').read()
rom = bytearray(open(rom_path, 'rb').read())
pal = s[0x800:0xC00]
vram = bytearray(s[0x1000:0x19000])
MAP = 0x8000  # BG0 screen base; 32x64 map in two 32x32 blocks

# Bumper centers in BG0 map pixels (the last two sit partly under the ramp).
BUMPERS = [(144, 25), (180, 31.5), (168.5, 62.5), (205, 68.5), (133.5, 62), (110, 31), (187, 96)]
RADIUS = 12.5


def rgb(i):
    c = pal[i * 2] | pal[i * 2 + 1] << 8
    return ((c & 31) << 3, (c >> 5 & 31) << 3, (c >> 10 & 31) << 3)


def entry(tx, ty):
    o = MAP + (ty // 32) * 0x800 + ((ty % 32) * 32 + tx) * 2
    return vram[o] | vram[o + 1] << 8


def locate(x, y):
    e = entry(x // 8, y // 8)
    sx, sy = x % 8, y % 8
    if e >> 10 & 1:
        sx = 7 - sx
    if e >> 11 & 1:
        sy = 7 - sy
    return e, (e & 1023) * 32 + sy * 4 + sx // 2, sx & 1


def get(x, y):
    e, off, hi = locate(x, y)
    return e >> 12, (vram[off] >> (4 * hi)) & 15


def put(x, y, idx):
    _, off, hi = locate(x, y)
    vram[off] = (vram[off] & (0x0F if hi else 0xF0)) | (idx << (4 * hi))


def is_flag_color(c):
    r, g, b = c
    blue = b > g + 40 and b > r + 40 and (r, g, b) != (0, 32, 88)
    pale = min(r, g, b) > 90 and max(r, g, b) - min(r, g, b) < 70
    return blue or pale


def nearest(bank, target):
    return min(range(1, 16), key=lambda i: sum((a - b) ** 2 for a, b in zip(rgb(bank * 16 + i), target)))


SHADES = [(0xF0, 0xF0, 0xE8), (0xF0, 0x78, 0x58), (0xD8, 0x28, 0x20), (0x88, 0x18, 0x18)]

orig_vram = bytes(vram)
changed_tiles = set()
hand_painted = len(sys.argv) > 5
for cx, cy in [] if hand_painted else BUMPERS:
    for y in range(int(cy - RADIUS), int(cy + RADIUS) + 2):
        for x in range(int(cx - RADIUS), int(cx + RADIUS) + 2):
            dx, dy = (x + 0.5 - cx) / RADIUS, (y + 0.5 - cy) / RADIUS
            d2 = dx * dx + dy * dy
            if d2 > 1:
                continue
            bank, idx = get(x, y)
            if not is_flag_color(rgb(bank * 16 + idx)):
                continue
            # Light from the upper left, like the table's other bumpers.
            light = 0.55 * math.sqrt(1 - d2) + 0.45 * (-dx - dy) / math.sqrt(2)
            shade = 0 if light > 0.78 else 1 if light > 0.5 else 2 if light > 0.05 else 3
            put(x, y, nearest(bank, SHADES[shade]))
            changed_tiles.add(entry(x // 8, y // 8) & 1023)

def render(y_end=128):
    img = Image.new('RGB', (256, y_end))
    for y in range(y_end):
        for x in range(256):
            b, i = get(x, y)
            img.putpixel((x, y), rgb(b * 16 + i))
    return img


auto = render()
if hand_painted:
    # Jaxi paints over the original art; each changed pixel takes the nearest color its tile's palette bank has.
    edited = Image.open(sys.argv[5]).convert('RGB')
    for y in range(auto.height):
        for x in range(auto.width):
            want = edited.getpixel((x, y))
            if want != auto.getpixel((x, y)):
                bank, _ = get(x, y)
                put(x, y, nearest(bank, want))
                changed_tiles.add(entry(x // 8, y // 8) & 1023)

# The table's tiles are compressed with the game's own codec, so rather than
# recompress them, a hook swaps in the repainted tiles after decompression.
# The decompress-then-DMA routine; USA has it at 0x0EE00, Europe at 0x0EA30.
ROUTINE = bytes.fromhex(
    '29601d4a11680b1a11681878087001330131'
    '1160601e0004040c002cf4d138680028c2d1')
HOOK = 0x300000  # free 0xFF space in both releases
if rom.count(ROUTINE) != 1:
    sys.exit('decompress routine not found; unsupported ROM?')
HOOK_SITE = rom.find(ROUTINE) + len(ROUTINE)  # ldr r0,[sp,#8]; cmp r0,#1, just before the DMA to VRAM
if rom[HOOK_SITE:HOOK_SITE + 4] != bytes.fromhex('02980128'):
    sys.exit('unexpected code at the hook site; unsupported ROM?')

table = b''
for t in sorted(changed_tiles):
    table += (t * 32).to_bytes(4, 'little') + orig_vram[t * 32:t * 32 + 32] + bytes(vram[t * 32:t * 32 + 32])
table += b'\xff' * 4

# Thumb; for each entry whose original bytes match the buffer, copy in the new ones.
code = [
    0xB5FE,          # push {r1-r7,lr}
    0x9C08,          # ldr r4,[sp,#32]      decompress buffer
    0x4D0E,          # ldr r5,[pc,#56]      table address (literal at +64)
    0x682E,          # loop: ldr r6,[r5]
    0x3601,          # adds r6,#1
    0xD014,          # beq done
    0x3E01,          # subs r6,#1
    0x1936,          # adds r6,r6,r4
    0x2700,          # movs r7,#0
    0x5DF1,          # cmp: ldrb r1,[r6,r7]
    0x1D2A,          # adds r2,r5,#4
    0x5DD3,          # ldrb r3,[r2,r7]
    0x4299,          # cmp r1,r3
    0xD10A,          # bne next
    0x3701,          # adds r7,#1
    0x2F20,          # cmp r7,#32
    0xD1F7,          # bne cmp
    0x2700,          # movs r7,#0
    0x2224,          # copy: movs r2,#36
    0x1952,          # adds r2,r2,r5
    0x5DD3,          # ldrb r3,[r2,r7]
    0x55F3,          # strb r3,[r6,r7]
    0x3701,          # adds r7,#1
    0x2F20,          # cmp r7,#32
    0xD1F8,          # bne copy
    0x3544,          # next: adds r5,#68
    0xE7E7,          # b loop
    0x980A,          # done: ldr r0,[sp,#40]   the replaced instructions
    0x2801,          # cmp r0,#1
    0xBCFE,          # pop {r1-r7}
    0xBD00,          # pop {pc}
    0x0000,          # pad so the literal lands word-aligned at +64
]
blob = b''.join(h.to_bytes(2, 'little') for h in code)
lit_at = ((HOOK + 4 + 4) & ~3) + 14 * 4  # pc-relative literal of the third instruction
assert lit_at - HOOK == len(blob), (hex(lit_at - HOOK), hex(len(blob)))
blob += (0x08000000 + HOOK + len(blob) + 4).to_bytes(4, 'little') + table

off = (0x08000000 + HOOK) - (0x08000000 + HOOK_SITE + 4)
bl = (0xF000 | (off >> 12) & 0x7FF).to_bytes(2, 'little') + (0xF800 | (off >> 1) & 0x7FF).to_bytes(2, 'little')
records = [(HOOK_SITE, bl), (HOOK, blob)]
for o, d in records:
    rom[o:o + len(d)] = d

with open(out_path, 'wb') as f:
    f.write(b'PATCH')
    for o, d in records:
        f.write(o.to_bytes(3, 'big') + len(d).to_bytes(2, 'big') + d)
    f.write(b'EOF')
open(out_path[:-4] + '.gba', 'wb').write(rom)
print(f'{len(changed_tiles)} tiles, hook {len(blob)} bytes')

render().save(preview_path)
