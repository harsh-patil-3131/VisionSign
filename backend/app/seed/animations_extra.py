"""Schematic animations for the other vocabulary signs (visionsign-anim/1), same conventions as animations.py.

Authored by the VisionSign project from general knowledge of ASL, NOT from recordings and NOT verified by a
Deaf / ASL expert. Only 13 hand shapes exist in the format, so finger detail is approximate (e.g. L and K
are drawn with the nearest shape) and facial expression is not shown. Every animation is `schematic: true`.
Replace any of them with a real recording (ml/keypoints_to_animation.py) or a verified video when possible.

Canvas 100 x 100, signer facing the viewer: signer's RIGHT (dominant) hand = viewer's left (x < 50).
Landmarks: forehead (41,17), temple (41,22), cheek (44,29), chin (47,32), mouth (47,34), neck (46,40),
chest (45,55), stomach (52,64), left shoulder (58,45), neutral space in front ~(32,52).
"""
from app.seed.animations import H, anim

L_PALM = H(52, 58, "flat", 90)  # left hand held flat in front of the body (target for many signs)
L_FLAT_UP = H(52, 52, "flat", 0)  # left hand flat, vertical


def _taps(contact, away, t0, n=2, dt=0.15, left=None):
    """Right hand moves away <-> contact n times, ending on contact."""
    out, t = [], t0
    for _ in range(n):
        out.append((round(t, 2), away, left))
        t += dt
        out.append((round(t, 2), contact, left))
        t += dt
    return out


def _alt(a, b, t0, n=2, dt=0.2, left=None):
    """Right hand alternates a, b, a, b ... (n round trips)."""
    out, t = [], t0
    for _ in range(n):
        for h in (a, b):
            out.append((round(t, 2), h, left))
            t += dt
    return out


def _circ(cx, cy, r, shape, t0, dt=0.2, left=None, rot=0):
    pts = [(0, -1), (1, 0), (0, 1), (-1, 0), (0, -1)]
    return [(round(t0 + i * dt, 2), H(cx + dx * r, cy + dy * r, shape, rot), left) for i, (dx, dy) in enumerate(pts)]


def two(t, r, l):
    return (t, r, l)


EXTRA = {
    # ---- greetings ----
    "GOODBYE": anim("GOODBYE", [two(0.4, H(30, 30, "five", 0), None)] + _alt(H(30, 30, "five", 25), H(30, 30, "five", -5), 0.6, 3, 0.15)),
    "GOOD AFTERNOON": anim("GOOD AFTERNOON", [
        two(0.4, H(47, 32, "flat"), None), two(0.9, H(48, 60, "flat", 90), H(52, 63, "flat", 90)),
        two(1.4, H(40, 50, "flat", 45), H(52, 58, "flat", 90)), two(1.8, H(44, 54, "flat", 45), H(52, 58, "flat", 90))]),
    "NICE TO MEET YOU": anim("NICE TO MEET YOU", [
        two(0.4, H(46, 56, "flat"), L_PALM), two(0.9, H(56, 58, "flat"), L_PALM),
        two(1.3, H(36, 52, "point"), H(64, 52, "point")), two(1.8, H(46, 52, "point"), H(54, 52, "point"))]),
    "HOW ARE YOU": anim("HOW ARE YOU", [
        two(0.4, H(46, 56, "bent"), H(54, 56, "bent")), two(0.8, H(44, 54, "bent", 60), H(56, 54, "bent", -60)),
        two(1.1, H(36, 52, "point"), None), two(1.6, H(26, 50, "point"), None)]),
    "SEE YOU LATER": anim("SEE YOU LATER", [
        two(0.4, H(44, 22, "v"), None), two(0.8, H(32, 27, "v"), None), two(1.2, H(36, 52, "point"), None),
        two(1.6, H(26, 50, "point"), None), two(2.0, H(34, 50, "thumb", 0), None), two(2.4, H(34, 50, "thumb", 45), None)]),
    # ---- people & family ----
    "ME": anim("ME", [two(0.4, H(38, 52, "point"), None)] + _taps(H(45, 55, "point"), H(39, 53, "point"), 0.6, 2)),
    "YOU": anim("YOU", [two(0.4, H(36, 52, "point"), None), two(0.8, H(26, 50, "point"), None), two(1.1, H(25, 50, "point"), None)]),
    "MOTHER": anim("MOTHER", [two(0.4, H(47, 28, "five"), None)] + _taps(H(47, 33, "five"), H(47, 28, "five"), 0.6, 2)),
    "FATHER": anim("FATHER", [two(0.4, H(41, 12, "five"), None)] + _taps(H(41, 17, "five"), H(41, 12, "five"), 0.6, 2)),
    "FAMILY": anim("FAMILY", [
        two(0.4, H(48, 50, "o"), H(52, 50, "o")), two(0.8, H(40, 54, "o"), H(60, 54, "o")),
        two(1.2, H(42, 62, "o"), H(58, 62, "o")), two(1.6, H(49, 58, "o"), H(51, 58, "o"))]),
    "BROTHER": anim("BROTHER", [
        two(0.4, H(41, 17, "c"), None), two(0.7, H(41, 20, "fist"), None),
        two(1.1, H(45, 54, "point"), H(55, 54, "point")), two(1.5, H(47, 55, "point"), H(53, 55, "point"))]),
    "SISTER": anim("SISTER", [
        two(0.4, H(44, 30, "a"), None), two(0.8, H(49, 34, "a"), None),
        two(1.2, H(45, 54, "point"), H(55, 54, "point")), two(1.6, H(47, 55, "point"), H(53, 55, "point"))]),
    "BABY": anim("BABY", [two(0.4, H(40, 60, "flat", 90), H(56, 62, "flat", 90))] + [
        two(0.7, H(44, 62, "flat", 90), H(60, 60, "flat", 90)), two(1.0, H(40, 60, "flat", 90), H(56, 62, "flat", 90)),
        two(1.3, H(44, 62, "flat", 90), H(60, 60, "flat", 90))]),
    "TEACHER": anim("TEACHER", [
        two(0.4, H(38, 18, "o"), H(62, 18, "o")), two(0.8, H(30, 22, "o"), H(70, 22, "o")),
        two(1.2, H(30, 22, "o"), H(70, 22, "o")), two(1.5, H(34, 50, "flat", 0), H(66, 50, "flat", 0)),
        two(1.9, H(34, 62, "flat", 0), H(66, 62, "flat", 0))]),
    "STUDENT": anim("STUDENT", [
        two(0.4, H(48, 56, "flat", 90), L_PALM), two(0.9, H(41, 18, "o"), L_PALM),
        two(1.4, H(34, 50, "flat", 0), H(66, 50, "flat", 0)), two(1.8, H(34, 62, "flat", 0), H(66, 62, "flat", 0))]),
    "DOCTOR": anim("DOCTOR", [two(0.4, H(52, 52, "bent"), H(54, 58, "flat", 90))] + _taps(H(53, 56, "bent"), H(52, 52, "bent"), 0.6, 2, left=H(54, 58, "flat", 90))),
    "NAME": anim("NAME", [two(0.4, H(48, 50, "v", 90), H(52, 58, "v", 0))] + _taps(H(50, 56, "v", 90), H(48, 50, "v", 90), 0.6, 2, left=H(52, 58, "v", 0))),
    # ---- food & drink ----
    "DRINK": anim("DRINK", [two(0.4, H(45, 40, "c", 0), None), two(0.8, H(46, 33, "c", 30), None), two(1.2, H(46, 31, "c", 50), None), two(1.5, H(45, 40, "c", 0), None)]),
    "MILK": anim("MILK", [two(0.4, H(36, 55, "c"), None)] + _alt(H(36, 55, "fist"), H(36, 55, "c"), 0.6, 2, 0.2)),
    "COFFEE": anim("COFFEE", [two(0.4, H(47, 52, "fist"), H(52, 57, "fist"))] + _circ(47, 52, 3, "fist", 0.6, 0.2, left=H(52, 57, "fist"))),
    "TEA": anim("TEA", [two(0.4, H(46, 50, "o"), H(54, 56, "o"))] + _alt(H(46, 50, "o"), H(46, 56, "o"), 0.6, 2, 0.2, left=H(54, 56, "o"))),
    "BREAD": anim("BREAD", [two(0.4, H(48, 48, "flat", 0), H(52, 54, "flat", 0))] + _alt(H(48, 56, "flat", 0), H(48, 48, "flat", 0), 0.6, 2, 0.2, left=H(52, 54, "flat", 0))),
    "APPLE": anim("APPLE", [two(0.4, H(43, 28, "x", 0), None)] + _alt(H(43, 28, "x", -25), H(43, 28, "x", 25), 0.6, 2, 0.2)),
    "HUNGRY": anim("HUNGRY", [two(0.4, H(45, 44, "c", 0), None), two(0.9, H(45, 60, "c", 0), None), two(1.3, H(45, 62, "fist", 0), None)]),
    "THIRSTY": anim("THIRSTY", [two(0.4, H(46, 33, "point"), None), two(0.9, H(46, 43, "point"), None), two(1.2, H(46, 45, "point"), None)]),
    "HOSPITAL": anim("HOSPITAL", [
        two(0.4, H(58, 42, "v"), None), two(0.8, H(58, 50, "v"), None), two(1.1, H(56, 46, "v", 90), None), two(1.5, H(64, 46, "v", 90), None)]),
    # ---- places ----
    "WORK": anim("WORK", [two(0.4, H(47, 48, "fist"), H(52, 55, "fist"))] + _taps(H(48, 53, "fist"), H(47, 48, "fist"), 0.6, 2, left=H(52, 55, "fist"))),
    "BATHROOM": anim("BATHROOM", [two(0.4, H(36, 50, "fist"), None)] + _alt(H(31, 50, "fist"), H(41, 50, "fist"), 0.6, 2, 0.15)),
    "STORE": anim("STORE", [two(0.4, H(44, 55, "o", 0), H(56, 55, "o", 0))] + _alt(H(35, 52, "o"), H(44, 55, "o"), 0.6, 2, 0.25)),
    "LIBRARY": anim("LIBRARY", [two(0.4, H(34, 48, "point"), None)] + _circ(34, 48, 5, "point", 0.6, 0.25)),
    # ---- feelings ----
    "HAPPY": anim("HAPPY", [two(0.4, H(45, 58, "flat", 90), None)] + _alt(H(45, 50, "flat", 90), H(45, 58, "flat", 90), 0.6, 2, 0.2)),
    "SAD": anim("SAD", [two(0.4, H(41, 20, "five", 0), H(59, 20, "five", 0)), two(1.0, H(41, 44, "five", 0), H(59, 44, "five", 0))]),
    "TIRED": anim("TIRED", [two(0.4, H(36, 50, "bent", 0), H(64, 50, "bent", 0)), two(1.0, H(41, 62, "bent", 45), H(59, 62, "bent", -45))]),
    "SICK": anim("SICK", [two(0.4, H(41, 17, "bent"), H(55, 62, "bent")), two(1.0, H(41, 17, "bent"), H(55, 62, "bent"))]),
    "ANGRY": anim("ANGRY", [two(0.4, H(46, 30, "five", 0), None), two(0.7, H(46, 30, "bent", 0), None), two(1.1, H(40, 18, "bent", 0), None), two(1.3, H(39, 17, "bent", 0), None)]),
    "SCARED": anim("SCARED", [two(0.4, H(42, 52, "fist"), H(58, 52, "fist"))] + _alt(H(41, 52, "five"), H(43, 52, "five"), 0.6, 3, 0.1, left=H(58, 52, "five"))),
    "LOVE": anim("LOVE", [two(0.4, H(56, 55, "fist"), H(44, 55, "fist")), two(1.0, H(56, 54, "fist"), H(44, 54, "fist"))]),
    "LIKE": anim("LIKE", [two(0.4, H(45, 52, "o"), None), two(0.9, H(36, 52, "o"), None), two(1.2, H(35, 52, "flat"), None)]),
    "FINE": anim("FINE", [two(0.4, H(45, 52, "five", 0), None), two(0.9, H(38, 50, "five", -20), None)]),
    "GOOD": anim("GOOD", [two(0.4, H(47, 32, "flat"), L_PALM), two(0.9, H(52, 56, "flat", 90), L_PALM)]),
    "BAD": anim("BAD", [two(0.4, H(47, 32, "flat", 0), None), two(0.9, H(40, 44, "flat", 180), None)]),
    # ---- questions ----
    "WHAT": anim("WHAT", [two(0.4, H(38, 55, "five", 90), H(62, 55, "five", 90))] + [
        two(0.6, H(36, 55, "five", 90), H(64, 55, "five", 90)), two(0.8, H(38, 55, "five", 90), H(62, 55, "five", 90)),
        two(1.0, H(36, 55, "five", 90), H(64, 55, "five", 90))]),
    "WHERE": anim("WHERE", [two(0.4, H(36, 45, "point"), None)] + _alt(H(31, 45, "point"), H(41, 45, "point"), 0.6, 2, 0.15)),
    "WHEN": anim("WHEN", [two(0.4, H(52, 46, "point"), H(52, 46, "point"))] + _circ(46, 48, 5, "point", 0.6, 0.2, left=H(54, 46, "point"))),
    "WHO": anim("WHO", [two(0.4, H(47, 34, "point"), None)] + _circ(47, 34, 3, "point", 0.6, 0.2)),
    "WHY": anim("WHY", [two(0.4, H(41, 17, "flat"), None), two(0.9, H(36, 26, "flat"), None), two(1.2, H(34, 30, "y"), None)]),
    "HOW": anim("HOW", [two(0.4, H(46, 56, "bent", 0), H(54, 56, "bent", 0)), two(0.9, H(40, 52, "flat", 90), H(60, 52, "flat", 90))]),
    # ---- time ----
    "TODAY": anim("TODAY", [two(0.4, H(40, 52, "bent", 0), H(60, 52, "bent", 0)), two(0.6, H(40, 57, "bent", 0), H(60, 57, "bent", 0)), two(0.8, H(40, 52, "bent", 0), H(60, 52, "bent", 0)), two(1.0, H(40, 57, "bent", 0), H(60, 57, "bent", 0))]),
    "TOMORROW": anim("TOMORROW", [two(0.4, H(44, 30, "a"), None), two(0.7, H(44, 30, "a"), None), two(1.2, H(32, 27, "a"), None)]),
    "YESTERDAY": anim("YESTERDAY", [two(0.4, H(46, 31, "y"), None), two(0.7, H(46, 31, "y"), None), two(1.1, H(41, 23, "y"), None)]),
    "NOW": anim("NOW", [two(0.4, H(38, 52, "bent", 90), H(62, 52, "bent", 90)), two(0.7, H(38, 58, "bent", 90), H(62, 58, "bent", 90))]),
    "LATER": anim("LATER", [two(0.4, H(34, 50, "thumb", 0), None), two(0.9, H(34, 50, "thumb", 45), None)]),
    "MORNING": anim("MORNING", [two(0.4, H(40, 58, "flat", 0), H(52, 58, "flat", 90)), two(1.0, H(40, 44, "flat", 0), H(52, 58, "flat", 90))]),
    "NIGHT": anim("NIGHT", [two(0.4, H(44, 50, "bent", 0), H(52, 58, "flat", 90)), two(0.9, H(50, 54, "bent", 90), H(52, 58, "flat", 90))]),
    "WEEK": anim("WEEK", [two(0.4, H(44, 56, "point"), L_PALM), two(1.0, H(58, 56, "point"), L_PALM)]),
    "TIME": anim("TIME", [two(0.4, H(50, 55, "point"), H(54, 58, "fist"))] + _taps(H(53, 58, "point"), H(50, 54, "point"), 0.6, 2, left=H(54, 58, "fist"))),
    # ---- actions ----
    "GO": anim("GO", [two(0.4, H(45, 55, "point"), H(55, 55, "point")), two(1.0, H(36, 48, "point"), H(64, 48, "point"))]),
    "COME": anim("COME", [two(0.4, H(28, 50, "point"), None), two(0.7, H(34, 54, "point"), None), two(1.0, H(40, 56, "point"), None)]),
    "WANT": anim("WANT", [two(0.4, H(30, 52, "five", 90), H(70, 52, "five", 90)), two(0.9, H(40, 56, "bent", 90), H(60, 56, "bent", 90))]),
    "NEED": anim("NEED", [two(0.4, H(36, 48, "x"), None), two(0.7, H(36, 56, "x", 20), None)]),
    "STOP": anim("STOP", [two(0.4, H(46, 44, "flat", 0), L_PALM), two(0.7, H(52, 56, "flat", 0), L_PALM)]),
    "WAIT": anim("WAIT", [two(0.4, H(38, 52, "five", 90), H(62, 52, "five", 90))] + [
        two(0.6, H(38, 54, "five", 90), H(62, 50, "five", 90)), two(0.8, H(38, 50, "five", 90), H(62, 54, "five", 90)),
        two(1.0, H(38, 54, "five", 90), H(62, 50, "five", 90))]),
    "LEARN": anim("LEARN", [two(0.4, H(48, 56, "flat", 90), L_PALM), two(0.9, H(41, 18, "o"), L_PALM)]),
    "UNDERSTAND": anim("UNDERSTAND", [two(0.4, H(41, 19, "fist"), None), two(0.7, H(41, 15, "point"), None)]),
    "KNOW": anim("KNOW", [two(0.4, H(38, 15, "bent"), None)] + _taps(H(41, 18, "bent"), H(38, 15, "bent"), 0.6, 2)),
    "SIGN": anim("SIGN", [two(0.4, H(36, 48, "point"), H(64, 56, "point"))] + [
        two(0.7, H(36, 56, "point"), H(64, 48, "point")), two(1.0, H(36, 48, "point"), H(64, 56, "point")),
        two(1.3, H(36, 56, "point"), H(64, 48, "point"))]),
    "SEE": anim("SEE", [two(0.4, H(44, 22, "v"), None), two(0.9, H(32, 27, "v"), None)]),
    "SLEEP": anim("SLEEP", [two(0.4, H(44, 20, "five"), None), two(0.9, H(44, 36, "o"), None)]),
    "CALL": anim("CALL", [two(0.4, H(40, 26, "y"), None)] + _taps(H(40, 24, "y"), H(38, 28, "y"), 0.6, 2)),
    "WRITE": anim("WRITE", [two(0.4, H(48, 57, "o"), L_PALM), two(0.7, H(51, 59, "o"), L_PALM), two(1.0, H(54, 57, "o"), L_PALM), two(1.3, H(57, 59, "o"), L_PALM)]),
    "READ": anim("READ", [two(0.4, H(50, 46, "v", 0), H(52, 52, "flat", 0)), two(1.0, H(50, 58, "v", 0), H(52, 52, "flat", 0))]),
    "MEET": anim("MEET", [two(0.4, H(36, 52, "point"), H(64, 52, "point")), two(0.9, H(46, 52, "point"), H(54, 52, "point"))]),
    "NOT": anim("NOT", [two(0.4, H(47, 33, "a"), None), two(0.8, H(40, 37, "a"), None)]),
    "OKAY": anim("OKAY", [two(0.4, H(36, 50, "o"), None), two(0.8, H(36, 50, "o"), None), two(1.2, H(36, 50, "v"), None)]),
    "MAYBE": anim("MAYBE", [two(0.4, H(40, 52, "flat", 90), H(60, 58, "flat", 90))] + [
        two(0.8, H(40, 58, "flat", 90), H(60, 52, "flat", 90)), two(1.2, H(40, 52, "flat", 90), H(60, 58, "flat", 90))]),
    "AGAIN": anim("AGAIN", [two(0.4, H(44, 48, "bent", 0), H(52, 58, "flat", 90)), two(0.8, H(52, 56, "bent", 0), H(52, 58, "flat", 90))]),
    "MORE": anim("MORE", [two(0.4, H(42, 54, "o"), H(58, 54, "o"))] + [
        two(0.6, H(47, 54, "o"), H(53, 54, "o")), two(0.8, H(42, 54, "o"), H(58, 54, "o")), two(1.0, H(47, 54, "o"), H(53, 54, "o"))]),
    "FINISH": anim("FINISH", [two(0.4, H(40, 52, "five", 0), H(60, 52, "five", 0)), two(0.9, H(34, 54, "five", 90), H(66, 54, "five", -90))]),
    # ---- health & emergency ----
    "EMERGENCY": anim("EMERGENCY", [two(0.4, H(36, 48, "fist"), None)] + _alt(H(31, 48, "fist"), H(41, 48, "fist"), 0.6, 3, 0.12)),
    "PAIN": anim("PAIN", [two(0.4, H(42, 52, "point"), H(58, 52, "point")), two(0.7, H(47, 52, "point", 20), H(53, 52, "point", -20)), two(1.0, H(42, 52, "point"), H(58, 52, "point")), two(1.3, H(47, 52, "point", 20), H(53, 52, "point", -20))]),
    "MEDICINE": anim("MEDICINE", [two(0.4, H(52, 56, "bent"), L_PALM)] + _circ(52, 58, 3, "bent", 0.6, 0.2, left=L_PALM)),
    "POLICE": anim("POLICE", [two(0.4, H(56, 42, "c"), None)] + _taps(H(58, 46, "c"), H(56, 42, "c"), 0.6, 2)),
    # ---- fingerspelling: only the letters whose hand shape exists in the format; others need real recordings ----
    "LETTER-A": anim("LETTER-A", [two(0.5, H(36, 40, "a"), None), two(1.5, H(36, 40, "a"), None)]),
    "LETTER-B": anim("LETTER-B", [two(0.5, H(36, 40, "flat", 0), None), two(1.5, H(36, 40, "flat", 0), None)]),
    "LETTER-C": anim("LETTER-C", [two(0.5, H(36, 40, "c"), None), two(1.5, H(36, 40, "c"), None)]),
    "LETTER-O": anim("LETTER-O", [two(0.5, H(36, 40, "o"), None), two(1.5, H(36, 40, "o"), None)]),
    "LETTER-V": anim("LETTER-V", [two(0.5, H(36, 40, "v"), None), two(1.5, H(36, 40, "v"), None)]),
    "LETTER-W": anim("LETTER-W", [two(0.5, H(36, 40, "w"), None), two(1.5, H(36, 40, "w"), None)]),
    "LETTER-X": anim("LETTER-X", [two(0.5, H(36, 40, "x"), None), two(1.5, H(36, 40, "x"), None)]),
    "LETTER-Y": anim("LETTER-Y", [two(0.5, H(36, 40, "y"), None), two(1.5, H(36, 40, "y"), None)]),
}
