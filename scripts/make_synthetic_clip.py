"""Make a tiny 4-second test clip (a grey square sliding across a dark background).

This is ONLY for checking the sampling/storage plumbing. It is generated here, so it
has no third-party credit. It is NOT a realistic scene and is not used for real captions.

Usage:  python scripts/make_synthetic_clip.py data/synthetic_test.mp4
"""
import sys


def make_clip(out, w=320, h=240, fps=10, seconds=4):
    import cv2
    import numpy as np

    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for i in range(fps * seconds):
        frame = np.full((h, w, 3), 30, np.uint8)
        x = int(10 + (w - 80) * i / (fps * seconds))
        cv2.rectangle(frame, (x, 90), (x + 60, 150), (180, 180, 180), -1)
        writer.write(frame)
    writer.release()
    return out


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "data/synthetic_test.mp4"
    print("wrote", make_clip(target))
