"""Convert a recorded keypoint sequence (from collect_keypoints.py) into a VisionSign animation file.

    python keypoints_to_animation.py data\\train\\HELLO\\1_0.npy --sign HELLO --fps 5 --out hello.json

The output (visionsign-anim/1) can be uploaded as an "animation" asset for the sign in the admin dashboard.
It animates hand positions only (hand shapes are shown as dots), so it is a real recording, not a schematic.
"""
import argparse
import json

import numpy as np

from common import _load

animation = _load("vs_animation", "app/vision/animation.py")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("npy", help="(T, 1662) keypoint sequence")
    p.add_argument("--sign", default="")
    p.add_argument("--fps", type=float, default=5.0, help="frame rate the sequence was recorded at")
    p.add_argument("--out", required=True)
    args = p.parse_args()
    anim = animation.keypoints_to_animation(np.load(args.npy), fps=args.fps, sign=args.sign.upper())
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(anim, f)
    print(f"Wrote {args.out} with {len(anim['keyframes'])} keyframes")


if __name__ == "__main__":
    main()
