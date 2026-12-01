"""FR8 - Model evaluation: accuracy, precision, recall, F1 and confusion matrix (report §5.7).

Two sources of labelled data:

1. Recorded practice attempts (the target sign is the ground truth):
       python -m scripts.evaluate attempts [--provider ollama] [--days 30] [--out reports/eval]

2. A held-out keypoint dataset for the Stage 2 LSTM / ONNX model:
       python -m scripts.evaluate dataset --data-dir ../ml/data/test [--out reports/eval]
   Layout: <data-dir>/<LABEL>/<sequence>.npy  (float32, shape 30x1662; spaces in LABEL written as _)
       or   <data-dir>/<LABEL>/<sequence>/<frame>.npy  (30 files of 1662 values)

Results are printed as Markdown and, with --out, written to <out>.json and <out>.md.
"""
import argparse
import json
import os
import sys
from datetime import timedelta

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import get_settings  # noqa: E402
from app.pipeline.metrics import EvaluationReport, evaluate  # noqa: E402


def from_attempts(provider: str | None, days: int | None) -> tuple[list[str], list[str | None], list[str]]:
    from sqlalchemy import select

    from app.core.timeutil import utcnow
    from app.db.session import SessionLocal
    from app.models import PracticeAttempt, Sign

    with SessionLocal() as db:
        labels = list(db.scalars(select(Sign.label).order_by(Sign.id)))
        stmt = select(Sign.label, PracticeAttempt.predicted_label).join(Sign, Sign.id == PracticeAttempt.sign_id)
        if provider:
            stmt = stmt.where(PracticeAttempt.provider == provider)
        if days:
            stmt = stmt.where(PracticeAttempt.created_at >= utcnow() - timedelta(days=days))
        rows = db.execute(stmt).all()
    return [t for t, _ in rows], [p for _, p in rows], labels


def load_sequence(path: str) -> np.ndarray:
    if os.path.isdir(path):
        frames = sorted(f for f in os.listdir(path) if f.endswith(".npy"))
        frames.sort(key=lambda f: int(os.path.splitext(f)[0]) if os.path.splitext(f)[0].isdigit() else f)
        return np.stack([np.load(os.path.join(path, f)) for f in frames]).astype(np.float32)
    return np.load(path).astype(np.float32)


def from_dataset(data_dir: str) -> tuple[list[str], list[str | None], list[str]]:
    from app.vision.sign_language_model import SignLanguageModel

    s = get_settings()
    model = SignLanguageModel(s.lstm_model_path, s.lstm_labels_path, s.lstm_sequence_length, s.lstm_feature_size)
    if model.is_mock:
        print("WARNING: no ONNX model found - evaluating the MOCK model, results are meaningless.", file=sys.stderr)
    y_true, y_pred = [], []
    for label in sorted(os.listdir(data_dir)):
        class_dir = os.path.join(data_dir, label)
        if not os.path.isdir(class_dir):
            continue
        for item in sorted(os.listdir(class_dir)):
            seq = load_sequence(os.path.join(class_dir, item))
            pred, _ = model.predict(seq)
            y_true.append(label.upper().replace("_", " "))  # folder THANK_YOU -> label THANK YOU
            y_pred.append(pred)
    return y_true, y_pred, list(model.labels)


def write(report: EvaluationReport, out: str | None) -> None:
    print(report.to_markdown())
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out + ".json", "w", encoding="utf-8") as f:
            json.dump(report.to_dict(), f, indent=2)
        with open(out + ".md", "w", encoding="utf-8") as f:
            f.write("# VisionSign model evaluation\n\n" + report.to_markdown() + "\n")
        print(f"\nWritten {out}.json and {out}.md")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="source", required=True)
    a = sub.add_parser("attempts", help="evaluate recorded practice attempts")
    a.add_argument("--provider", help="only attempts made with this provider (ollama | lstm | mock)")
    a.add_argument("--days", type=int, help="only the last N days")
    d = sub.add_parser("dataset", help="evaluate the LSTM/ONNX model on a keypoint dataset")
    d.add_argument("--data-dir", required=True)
    for p in (a, d):
        p.add_argument("--out", help="output path prefix, e.g. reports/eval")
    args = parser.parse_args()

    if args.source == "attempts":
        y_true, y_pred, labels = from_attempts(args.provider, args.days)
    else:
        y_true, y_pred, labels = from_dataset(args.data_dir)
    if not y_true:
        print("No labelled samples found.")
        return 1
    used = [lbl for lbl in labels if lbl in set(y_true)] or sorted(set(y_true))
    write(evaluate(y_true, y_pred, labels=used), args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
