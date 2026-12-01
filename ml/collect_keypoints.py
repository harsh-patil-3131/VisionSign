"""Record a keypoint dataset with the webcam (Stage 2, report §5.1.1).

For every sign, records N sequences of T=30 frames, extracts MediaPipe Holistic keypoints (1662 values
per frame) and saves each sequence as  data/<split>/<SIGN>/<n>.npy  with shape (30, 1662).

    python collect_keypoints.py --signs HELLO "THANK YOU" YES --sequences 30 --split train
    python collect_keypoints.py --signs HELLO "THANK YOU" YES --sequences 10 --split test --signer-id 2

Use different signers / sessions for the test split (report §5.7). Press q to quit.
"""
import argparse
import os
import time

import cv2
import numpy as np

from common import DEFAULT_SIGNS, FEATURES, ROOT, SEQ_LEN, keypoints, label_dir


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--signs", nargs="+", default=DEFAULT_SIGNS)
    p.add_argument("--sequences", type=int, default=30, help="sequences per sign")
    p.add_argument("--split", choices=["train", "test"], default="train")
    p.add_argument("--signer-id", default="1", help="prefix for file names (keeps signers apart)")
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--holistic-model", default=os.environ.get("MEDIAPIPE_HOLISTIC_MODEL", os.path.join(ROOT, "..", "backend", "models", "holistic_landmarker.task")))
    p.add_argument("--out", default=os.path.join(ROOT, "data"))
    args = p.parse_args()

    extractor = keypoints.KeypointExtractor(args.holistic_model)
    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise SystemExit("Could not open the camera")
    try:
        for sign in args.signs:
            folder = os.path.join(args.out, args.split, label_dir(sign))
            os.makedirs(folder, exist_ok=True)
            for n in range(args.sequences):
                # 2 second countdown so the signer can reset
                t_end = time.time() + 2
                while time.time() < t_end:
                    ok, frame = cap.read()
                    if not ok:
                        continue
                    cv2.putText(frame, f"Get ready: {sign}  ({n + 1}/{args.sequences})", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 255), 2)
                    cv2.imshow("VisionSign data collection", frame)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        return
                seq = []
                while len(seq) < SEQ_LEN:
                    ok, frame = cap.read()
                    if not ok:
                        continue
                    seq.append(extractor.extract(frame))
                    cv2.putText(frame, f"RECORDING {sign}  frame {len(seq)}/{SEQ_LEN}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                    cv2.imshow("VisionSign data collection", frame)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        return
                arr = np.stack(seq).astype(np.float32)
                assert arr.shape == (SEQ_LEN, FEATURES)
                np.save(os.path.join(folder, f"{args.signer_id}_{n}.npy"), arr)
            print(f"Saved {args.sequences} sequences for {sign} -> {folder}")
    finally:
        cap.release()
        cv2.destroyAllWindows()
        extractor.close()


if __name__ == "__main__":
    main()
