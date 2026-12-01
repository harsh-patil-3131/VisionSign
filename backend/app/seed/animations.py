"""Schematic animations for the 15 roadmap signs (visionsign-anim/1).

These were authored by the VisionSign team from the written instructions in content.py. They show the
approximate hand position, path and hand shape only - no facial expression or finger detail - and are
NOT verified by a Deaf / ASL expert. They are marked `schematic: true` and the signs stay unverified.

Canvas: 100 x 100, signer facing the viewer. Signer's RIGHT (dominant) hand = viewer's left (x < 50).
Landmarks: forehead/temple ~(41,17), chin (47,32), mouth (47,34), chest (45,55), rest R (34,78) L (66,78).
"""
from app.vision.animation import FORMAT

NOTE = "Schematic animation authored by the VisionSign team; approximate, not verified by an ASL expert."
REST_R = {"x": 34, "y": 78, "shape": "flat", "rot": 0}
REST_L = {"x": 66, "y": 78, "shape": "flat", "rot": 0}


def H(x, y, shape="flat", rot=0):
    return {"x": x, "y": y, "shape": shape, "rot": rot}


def anim(sign: str, frames: list[tuple]) -> dict:
    """frames: (t, right, left) with right/left either a hand dict or None (= resting)."""
    kfs = [{"t": 0.0, "right": REST_R, "left": REST_L}]
    for t, right, left in frames:
        kfs.append({"t": t, "right": right or REST_R, "left": left or REST_L})
    last = kfs[-1]["t"]
    kfs.append({"t": round(last + 0.5, 2), "right": REST_R, "left": REST_L})
    return {"format": FORMAT, "sign": sign, "schematic": True, "note": NOTE, "keyframes": kfs}


def _circle(cx, cy, r, shape, t0, dt):
    pts = [(0, -1), (1, 0), (0, 1), (-1, 0), (0, -1)]
    return [(round(t0 + i * dt, 2), H(cx + dx * r, cy + dy * r, shape), None) for i, (dx, dy) in enumerate(pts)]


ANIMATIONS = {
    "HELLO": anim("HELLO", [(0.4, H(41, 17, "flat", -10), None), (0.7, H(41, 17, "flat", -10), None), (1.2, H(24, 20, "flat", -30), None)]),
    "THANK YOU": anim("THANK YOU", [(0.4, H(47, 32, "flat"), None), (0.6, H(47, 32, "flat"), None), (1.2, H(40, 50, "flat", 30), None)]),
    "YES": anim("YES", [(0.4, H(36, 45, "fist"), None), (0.6, H(36, 49, "fist", 20), None), (0.8, H(36, 45, "fist"), None),
                        (1.0, H(36, 49, "fist", 20), None), (1.2, H(36, 45, "fist"), None)]),
    "NO": anim("NO", [(0.4, H(37, 42, "v"), None), (0.6, H(37, 42, "o"), None), (0.8, H(37, 42, "v"), None), (1.0, H(37, 42, "o"), None)]),
    "PLEASE": anim("PLEASE", [(0.4, H(45, 51, "flat", 90), None)] + _circle(45, 55, 4, "flat", 0.6, 0.25)),
    "GOOD MORNING": anim("GOOD MORNING", [
        (0.4, H(47, 32, "flat"), None), (0.9, H(48, 60, "flat", 90), H(52, 63, "flat", 90)),
        (1.3, H(38, 68, "flat", 45), H(58, 64, "flat", 90)), (1.9, H(38, 44, "flat", 0), H(58, 64, "flat", 90)),
    ]),
    "GOOD NIGHT": anim("GOOD NIGHT", [
        (0.4, H(47, 32, "flat"), None), (0.9, H(48, 60, "flat", 90), H(52, 63, "flat", 90)),
        (1.3, H(44, 50, "bent", 60), H(56, 62, "flat", 90)), (1.9, H(56, 59, "bent", 110), H(56, 62, "flat", 90)),
    ]),
    "SORRY": anim("SORRY", [(0.4, H(45, 51, "a"), None)] + _circle(45, 55, 4, "a", 0.6, 0.25)),
    "HELP": anim("HELP", [(0.4, H(52, 59, "thumb"), H(52, 63, "flat", 90)), (0.6, H(52, 59, "thumb"), H(52, 63, "flat", 90)),
                          (1.2, H(52, 47, "thumb"), H(52, 51, "flat", 90))]),
    "WELCOME": anim("WELCOME", [(0.4, H(20, 55, "flat", 90), None), (0.6, H(20, 55, "flat", 90), None), (1.3, H(43, 59, "flat", 90), None)]),
    "FOOD": anim("FOOD", [(0.4, H(47, 37, "o"), None), (0.55, H(47, 33, "o"), None), (0.7, H(47, 37, "o"), None), (0.85, H(47, 33, "o"), None)]),
    "WATER": anim("WATER", [(0.4, H(46, 36, "w"), None), (0.55, H(46, 32, "w"), None), (0.7, H(46, 36, "w"), None), (0.85, H(46, 32, "w"), None)]),
    "HOME": anim("HOME", [(0.4, H(45, 33, "o"), None), (0.6, H(45, 33, "o"), None), (1.0, H(40, 25, "o"), None)]),
    "SCHOOL": anim("SCHOOL", [(0.4, H(48, 50, "flat", 90), H(52, 62, "flat", 90)), (0.55, H(50, 58, "flat", 90), H(52, 62, "flat", 90)),
                              (0.7, H(48, 50, "flat", 90), H(52, 62, "flat", 90)), (0.85, H(50, 58, "flat", 90), H(52, 62, "flat", 90))]),
    "FRIEND": anim("FRIEND", [(0.4, H(47, 50, "x"), H(53, 54, "x", 180)), (0.7, H(47, 50, "x"), H(53, 54, "x", 180)),
                              (1.1, H(47, 54, "x", 180), H(53, 50, "x")), (1.4, H(47, 54, "x", 180), H(53, 50, "x"))]),
}
