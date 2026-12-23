#!/usr/bin/env python3
"""Writes examples/apps/songs/bells.wav, the sound that comes with the disk for
wav (examples/apps/wav.aa): eight bells down a scale and a chord, 22050 Hz, 16
bits, one channel.

    python3 tools/mkwav.py
"""
import math, os, struct

RATE = 22050
NOTES = [(0.0, 79), (0.4, 76), (0.8, 74), (1.2, 72), (1.6, 69), (2.0, 67), (2.4, 64), (2.8, 62), (3.2, 60), (3.2, 67), (3.2, 72), (3.2, 76)]
PARTS = [(0.5, 0.25, 2.0), (1, 0.5, 1.6), (2, 0.3, 1.1), (2.4, 0.2, 0.8), (3, 0.12, 0.6), (4.5, 0.08, 0.35)]      # x pitch, loudness, seconds to fade


def samples():
    n = int(RATE * 5.5); out = [0.0] * n
    for at, note in NOTES:
        f, first = 440 * 2 ** ((note - 69) / 12), int(at * RATE)
        for x, loud, fade in PARTS:
            for i in range(first, n):
                t = (i - first) / RATE
                out[i] += loud * math.exp(-3 * t / fade) * min(1, t * 300) * math.sin(2 * math.pi * f * x * t)
    top = max(map(abs, out))
    return [round(v / top * 30000 * min(1, (n - i) / 2000)) for i, v in enumerate(out)]


def data():
    s = samples(); body = struct.pack(f"<{len(s)}h", *s)
    return b"RIFF" + struct.pack("<I", 36 + len(body)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, RATE, RATE * 2, 2, 16) + b"data" + struct.pack("<I", len(body)) + body


if __name__ == "__main__":
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples/apps/songs/bells.wav")
    with open(path, "wb") as f: f.write(data())
    print(path, os.path.getsize(path), "bytes")
