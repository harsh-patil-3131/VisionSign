"""Training-data recorder for the live LSTM (admin > Training data).

The browser records T=30 consecutive MediaPipe keypoint frames per sequence (the same extraction and the
same frame rate as live recognition) and uploads them. Each sequence is converted with the same
`keypoints_from_browser` function used by the live WebSockets, so training and inference features are
identical, and saved as  <DATASET_DIR>/<split>/<SIGN>/<signer>_<n>.npy  with shape (30, 1662), which is
the layout ml/train_lstm.py reads.
"""
import os
import re

import numpy as np
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BadRequest, NotFound
from app.models import Sign
from app.vision.keypoints import FEATURE_SIZE, KeypointError, keypoints_from_browser

SPLITS = ("train", "test")
SIGNER_RE = re.compile(r"^[A-Za-z0-9_-]{1,20}$")
MIN_HAND_FRAMES = 0.5  # reject a take if hands were visible in fewer than half of its frames


class SequenceIn(BaseModel):
    label: str = Field(min_length=1, max_length=60)
    split: str = "train"
    signer: str = "1"
    frames: list[dict] = Field(min_length=1, max_length=200)


class LabelCount(BaseModel):
    label: str
    train: int
    test: int


class DatasetSummary(BaseModel):
    directory: str
    sequence_length: int
    feature_size: int
    labels: list[LabelCount]
    total: int


class SavedSequence(BaseModel):
    file: str
    label: str
    split: str
    hand_frames: int
    count: int


def label_dir(label: str) -> str:
    """'THANK YOU' -> 'THANK_YOU' (same rule as ml/common.py)."""
    return label.upper().replace(" ", "_")


def _folder(split: str, label: str) -> str:
    return os.path.join(get_settings().dataset_dir, split, label_dir(label))


def _files(folder: str) -> list[str]:
    if not os.path.isdir(folder):
        return []
    names = [f for f in os.listdir(folder) if f.endswith(".npy")]
    return sorted(names, key=lambda f: os.path.getmtime(os.path.join(folder, f)))


def _recognition_labels(db: Session) -> list[str]:
    rows = db.query(Sign.label).filter(Sign.recognition_supported.is_(True)).order_by(Sign.id).all()
    return [label for (label,) in rows]


def summary(db: Session) -> DatasetSummary:
    s = get_settings()
    labels = [LabelCount(label=lbl, train=len(_files(_folder("train", lbl))), test=len(_files(_folder("test", lbl)))) for lbl in _recognition_labels(db)]
    return DatasetSummary(
        directory=s.dataset_dir,
        sequence_length=s.lstm_sequence_length,
        feature_size=FEATURE_SIZE,
        labels=labels,
        total=sum(x.train + x.test for x in labels),
    )


def _check(db: Session, label: str, split: str) -> str:
    label = label.strip().upper()
    if split not in SPLITS:
        raise BadRequest("split must be 'train' or 'test'", code="invalid_split")
    if label not in _recognition_labels(db):
        raise BadRequest(f"'{label}' is not a recognition-supported sign", code="invalid_label")
    return label


def save_sequence(db: Session, data: SequenceIn) -> SavedSequence:
    s = get_settings()
    label = _check(db, data.label, data.split)
    if not SIGNER_RE.match(data.signer):
        raise BadRequest("signer may contain only letters, digits, '-' and '_' (max 20)", code="invalid_signer")
    if len(data.frames) != s.lstm_sequence_length:
        raise BadRequest(f"A sequence needs exactly {s.lstm_sequence_length} frames, got {len(data.frames)}", code="invalid_length")
    vectors, hand_frames = [], 0
    for i, frame in enumerate(data.frames):
        try:
            vec, hands = keypoints_from_browser(frame)
        except KeypointError as exc:
            raise BadRequest(f"Frame {i + 1}: {exc}", code="invalid_keypoints") from exc
        vectors.append(vec)
        hand_frames += int(hands)
    if hand_frames < MIN_HAND_FRAMES * len(vectors):
        raise BadRequest(
            f"Hands were visible in only {hand_frames} of {len(vectors)} frames. Keep your hands in view and record again.",
            code="too_few_hands",
        )
    arr = np.stack(vectors).astype(np.float32)
    folder = _folder(data.split, label)
    os.makedirs(folder, exist_ok=True)
    n = 0
    while os.path.exists(os.path.join(folder, f"{data.signer}_{n}.npy")):
        n += 1
    path = os.path.join(folder, f"{data.signer}_{n}.npy")
    np.save(path, arr)
    return SavedSequence(
        file=os.path.relpath(path, s.dataset_dir).replace(os.sep, "/"),
        label=label,
        split=data.split,
        hand_frames=hand_frames,
        count=len(_files(folder)),
    )


def delete_last(db: Session, label: str, split: str) -> SavedSequence:
    label = _check(db, label, split)
    folder = _folder(split, label)
    files = _files(folder)
    if not files:
        raise NotFound("There are no recorded sequences for this sign")
    os.remove(os.path.join(folder, files[-1]))
    return SavedSequence(file=f"{split}/{label_dir(label)}/{files[-1]}", label=label, split=split, hand_frames=0, count=len(files) - 1)
