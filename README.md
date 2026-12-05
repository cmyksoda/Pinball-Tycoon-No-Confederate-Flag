# Pinball Tycoon: No Confederate Flag

An IPS patch for Pinball Tycoon on the Game Boy Advance. On the Black Gold table, the seven bumpers at the top display the Confederate flag. The patch repaints them as plain red studded bumpers and leaves the rest of the game alone.

| Before | After |
| --- | --- |
| ![Black Gold with the Confederate flag bumpers](screenshots/before.png) | ![Black Gold with plain red bumpers](screenshots/after.png) |

## Using the patch

1. Download the IPS for your region from the [latest release](../../releases/latest).
2. Apply it to your own dump of the ROM with any IPS patcher, such as [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/) or Flips. Many emulators, mGBA among them, can also load an IPS that sits next to the ROM with the same name.

Each patch only fits its own ROM:

| Patch | Game code | CRC32 | SHA-1 |
| --- | --- | --- | --- |
| `Pinball Tycoon (USA) (No Confederate Flag).ips` | A2TE | `1c4d3fdf` | `fac76a646d112a775f9877b53f1386716d968a79` |
| `Pinball Tycoon (Europe) (No Confederate Flag).ips` | A2TP | `5d52be1e` | `7fe9334b8fa8930393e70732be8187d00bb95236` |

## How it works

The table is a tiled background, and the flags are painted into its tiles. The game stores those tiles with its own compression, so the patch doesn't edit them where they sit. Instead, it adds a small routine in free ROM space, called just before the game copies the unpacked tiles into video memory. The routine swaps in the repainted tiles, and only when a tile's original bytes match exactly, so no other table or screen can change.

## Building the patch

`make_patch.py` builds the IPS from three inputs: the USA or European ROM, an uncompressed mGBA save state taken with the top of Black Gold on screen, and `bumpers-painted.png`, the hand-painted art for the top of the table. It needs Python 3 and Pillow.

```sh
python3 make_patch.py STATE.ss "Pinball Tycoon (USA).gba" out.ips export.png bumpers-painted.png
```

It also writes the patched ROM next to `out.ips`, and the repainted top of the table to `export.png`.

## License

Pinball Tycoon: No Confederate Flag is free software under the [GNU General Public License, version 3 or later](LICENSE).

This project isn't affiliated with the makers or publishers of Pinball Tycoon.

---

*This project was made with AI assistance. For more information, see [my AI usage statement](https://github.com/cmyksoda/cmyksoda/blob/main/AI_USAGE.md).*
