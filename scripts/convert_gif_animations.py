"""Pré-converte os GIFs fornecidos para Textual usando Pillow (só na geração)."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageSequence


VIBEGOTCHI = {
    "idle": ("gom42cgom42cgom4", 337, 292),
    "happy": ("7by3707by3707by3", 330, 294),
    "angry": ("m9twejm9twejm9tw", 356, 300),
    "sad": ("2h9ffx2h9ffx2h9f", 357, 294),
    "sleepy": ("lniehilniehilnie", 349, 296),
    "affectionate": ("lxkvm4lxkvm4lxkv", 334, 275),
    "sick": ("47zm7m47zm7m47zm", 360, 292),
}
ASSETS = Path(__file__).resolve().parents[1] / "medias" / "ascii"


def cat_mask(frame, floor, height):
    # Centraliza pelo corpo, com base fixa mesmo quando aparecem os acessórios.
    gray = frame.convert("L").point(lambda light: 255 if light >= 135 else 0)
    scale = 260 / height
    width = round(472 / scale)
    crop_height = round(360 / scale)
    bottom = floor + round(8 / scale)
    return gray.crop((320 - width // 2, bottom - crop_height, 320 + width // 2, bottom))


def tree_mask(frame):
    red, green, blue = np.asarray(frame.convert("RGB"), dtype=np.int16).transpose(2, 0, 1)
    luminance = (red + 2 * green + blue) // 4 - 22
    foliage = np.where((green > blue + 3) & (green * 100 > 115 * red),
                       130 + 2 * (green - blue), 0)
    return Image.fromarray(np.maximum(luminance, foliage).clip(0, 255).astype(np.uint8))


def ascii_frame(image, size, ramp):
    cells = image.resize(size, Image.Resampling.BOX)
    width, height = size
    return "\n".join(
        "".join(ramp[cells.getpixel((x, y)) * len(ramp) // 256]
                for x in range(width))
        for y in range(height)
    )


def convert(source, transform, sizes, ramp):
    result = {size: [] for size in sizes}
    with Image.open(source) as gif:
        for frame in ImageSequence.Iterator(gif):
            image = transform(frame)
            duration = frame.info.get("duration") or 100
            for size, dimensions in sizes.items():
                art = ascii_frame(image, dimensions, ramp)
                frames = result[size]
                if frames and frames[-1][1] == art:
                    frames[-1][0] += duration
                else:
                    frames.append([duration, art])
    return result


def save(name, animations):
    (ASSETS / name).write_text(
        json.dumps(animations, separators=(",", ":")) + "\n", encoding="ascii",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, help="Pasta com os oito GIFs originais")
    args = parser.parse_args()
    ASSETS.mkdir(parents=True, exist_ok=True)
    cats = {}
    for state, (suffix, floor, height) in VIBEGOTCHI.items():
        source = args.sources / f"Gemini_Generated_Gif_{suffix}.gif"
        cats[state] = convert(source, lambda frame: cat_mask(frame, floor, height),
                              {"normal": (38, 14), "compact": (24, 9)}, " .:+#")
    save("vibegotchi.json", cats)
    save("christmas.json", {
        "tree": convert(args.sources / "Animação Natalina na Neve.gif", tree_mask,
                        {"normal": (40, 19), "compact": (24, 12)}, " .:*oO#@")
    })


if __name__ == "__main__":
    main()
