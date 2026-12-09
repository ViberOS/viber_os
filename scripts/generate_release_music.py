"""Gera as três composições instrumentais originais da versão 1.3.0."""

import wave
from pathlib import Path

import numpy as np


RATE = 22050
OUTPUT = Path(__file__).resolve().parents[1] / "medias" / "sons" / "musicas"
SCORES = {
    "Estacao de Sinais": (
        86, "keys", (57, 53, 60, 55, 57, 53, 62, 52),
        ((69, 67, 64, 60), (62, 65, 64, 67), (67, 72, 76, 74), (71, 74, 76, 67),
         (69, 72, 79, 81), (77, 76, 72, 69), (74, 77, 81, 76), (71, 68, 64, 69)),
    ),
    "Linha do Horizonte": (
        112, "pulse", (57, 53, 53, 48, 50, 55, 46, 48),
        ((69, 76, 79, 77), (76, 72, 74, 71), (72, 77, 81, 79), (76, 79, 84, 79),
         (81, 84, 89, 88), (86, 82, 79, 77), (77, 82, 86, 84), (79, 76, 72, 74)),
    ),
    "Luzes na Neve": (
        94, "bells", (62, 57, 59, 55, 62, 55, 57, 62),
        ((74, 81, 78, 79), (83, 81, 76, 78), (78, 83, 85, 81), (79, 74, 71, 76),
         (78, 81, 86, 90), (88, 86, 83, 79), (81, 76, 73, 76), (78, 81, 85, 86)),
    ),
}


def place(target, offset, samples, amplitude):
    index = round(offset * RATE)
    count = min(len(samples), len(target) - index)
    if count > 0:
        target[index:index + count] += samples[:count] * amplitude


def note(pitch, seconds, instrument):
    t = np.arange(round(RATE * seconds)) / RATE
    phase = 2 * np.pi * 440 * 2 ** ((pitch - 69) / 12) * t
    attack = 0.025
    if instrument == "bells":
        out = sum(amplitude * np.sin(phase * multiple) * np.exp(-t * decay)
                  for amplitude, multiple, decay in ((0.76, 1, 2), (0.26, 2.01, 4), (0.14, 3.98, 9), (0.07, 6.2, 14)))
        attack = 0.008
    elif instrument == "pulse":
        out = sum(np.sin(phase * harmonic) / harmonic ** 1.35 for harmonic in range(1, 7)) * np.exp(-1.3 * t)
        out *= 0.92 + 0.08 * np.sin(2 * np.pi * 5.2 * t)
    elif instrument == "keys":
        out = (np.sin(phase) * 0.72 + np.sin(phase * 1.004) * 0.2
               + np.sin(phase * 2.997) * 0.16 * np.exp(-t * 6)) * np.exp(-t * 2.3)
    else:
        out = (np.sin(phase) + 0.13 * np.sin(phase * 2)) * np.exp(-t * 1.3)
    release = 0.18
    return out * np.minimum(1, t / attack) * np.clip((seconds - t) / release, 0, 1)


def percussion(target, start, beat, intensity, rng):
    t = np.arange(round(0.17 * RATE)) / RATE
    kick = np.sin(2 * np.pi * (43 * t + 1.15 * (1 - np.exp(-t * 42)))) * np.exp(-t * 25)
    noise = rng.uniform(-1, 1, len(t))
    snare = (noise * 0.7 + np.sin(2 * np.pi * 146 * t) * 0.3) * np.exp(-t * 27)
    hat = (noise - np.roll(noise, 1)) * np.exp(-t * 63)
    for offset in (0.0, 2.5):
        place(target, start + beat * offset, kick, intensity)
    for offset in (1, 3):
        place(target, start + beat * offset, snare, intensity * 0.57)
    for offset in (0.5, 1.5, 2.5, 3.5):
        place(target, start + beat * offset, hat, intensity * 0.31)


def compose(tempo, lead, roots, melody):
    beat = 60 / tempo
    mix = np.zeros(round(RATE * beat * (4 * len(roots) + 2)))
    rng = np.random.default_rng(130)
    for bar, (root, motif) in enumerate(zip(roots, melody)):
        start = bar * 4 * beat
        quality = {"keys": (3, 4, 4, 4, 3, 4, 3, 4),
                   "pulse": (3, 4, 4, 4, 3, 3, 4, 4),
                   "bells": (4, 4, 3, 4, 4, 4, 4, 4)}[lead][bar]
        for offset in (0, 1.5, 2.75):
            place(mix, start + beat * offset, note(root - 12, beat * 1.2, "bass"), 0.23)
        for tick, interval in enumerate((0, 7, 12 + quality, 12, 7, 12 + quality, 19, 12)):
            place(mix, start + beat * tick / 2, note(root + interval, beat * 1.35, "keys"), 0.14)
        for offset, pitch in zip((0, 1, 2.25, 3), motif):
            phrase = note(pitch, beat * 1.9, lead)
            place(mix, start + beat * offset, phrase, 0.22)
            place(mix, start + beat * (offset + 0.72), phrase, 0.041)
        if lead != "bells":
            percussion(mix, start, beat, 0.26 if lead == "keys" else 0.35, rng)
    place(mix, beat * 4 * len(roots), note(melody[-1][-1], beat * 2, lead), 0.18)
    mix[-round(RATE * 0.3):] *= np.linspace(1, 0, round(RATE * 0.3))
    return np.round(mix / max(abs(mix)) * 28000).astype("<i2")


def main():
    for name, score in SCORES.items():
        samples = compose(*score)
        with wave.open(str(OUTPUT / f"{name}.wav"), "wb") as target:
            target.setnchannels(1)
            target.setsampwidth(2)
            target.setframerate(RATE)
            target.writeframes(samples.tobytes())


if __name__ == "__main__":
    main()
