"""Pré-converte o GIF da árvore de Natal para ASCII usando Pillow."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageSequence


ASSETS = Path(__file__).resolve().parents[1] / "medias" / "ascii"
TREE_ROWS = (3, 5, 7, 9, 11, 13, 16, 19, 21, 24, 27, 30, 34, 39, 44, 50, 56)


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


def convert(source):
    with Image.open(source) as gif:
        # As células do terminal são aproximadamente duas vezes mais altas que largas.
        sizes = [(round(2 * rows * gif.width / gif.height), rows) for rows in TREE_ROWS]
        result = {f"{width}x{height}": [] for width, height in sizes}
        for frame in ImageSequence.Iterator(gif):
            image = tree_mask(frame)
            duration = frame.info.get("duration") or 100
            for width, height in sizes:
                art = ascii_frame(image, (width, height), " .:*oO#@")
                frames = result[f"{width}x{height}"]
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
    parser.add_argument("sources", type=Path, help="Pasta com o GIF da árvore de Natal")
    args = parser.parse_args()
    ASSETS.mkdir(parents=True, exist_ok=True)
    save("christmas.json", {"tree": convert(args.sources / "Animação Natalina na Neve.gif")})


if __name__ == "__main__":
    main()
