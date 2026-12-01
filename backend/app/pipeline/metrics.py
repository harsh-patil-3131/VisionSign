"""Model evaluation metrics (FR8, report §5.7, Eq. 5.10): accuracy, per-class precision/recall/F1,
macro averages and a confusion matrix. Pure NumPy.
"""
from dataclasses import dataclass

import numpy as np

NO_SIGN = "<none>"


@dataclass
class ClassMetrics:
    label: str
    precision: float
    recall: float
    f1: float
    support: int


@dataclass
class EvaluationReport:
    labels: list[str]
    accuracy: float
    per_class: list[ClassMetrics]
    macro_precision: float
    macro_recall: float
    macro_f1: float
    confusion: np.ndarray  # rows = true, cols = predicted
    n: int

    def to_dict(self) -> dict:
        return {
            "n": self.n,
            "accuracy": self.accuracy,
            "macro_precision": self.macro_precision,
            "macro_recall": self.macro_recall,
            "macro_f1": self.macro_f1,
            "labels": self.labels,
            "per_class": [c.__dict__ for c in self.per_class],
            "confusion_matrix": self.confusion.tolist(),
        }

    def to_markdown(self) -> str:
        lines = [
            f"Samples: {self.n}  ",
            f"Accuracy: {self.accuracy:.3f}  ",
            f"Macro precision / recall / F1: {self.macro_precision:.3f} / {self.macro_recall:.3f} / {self.macro_f1:.3f}",
            "",
            "| Sign | Precision | Recall | F1 | Support |",
            "|---|---|---|---|---|",
        ]
        lines += [f"| {c.label} | {c.precision:.3f} | {c.recall:.3f} | {c.f1:.3f} | {c.support} |" for c in self.per_class]
        lines += ["", "Confusion matrix (rows = true, columns = predicted):", ""]
        lines.append("| true \\ pred | " + " | ".join(self.labels) + " |")
        lines.append("|---" * (len(self.labels) + 1) + "|")
        for lbl, row in zip(self.labels, self.confusion, strict=True):
            lines.append(f"| {lbl} | " + " | ".join(str(int(v)) for v in row) + " |")
        return "\n".join(lines)


def _safe_div(a: float, b: float) -> float:
    return float(a / b) if b else 0.0


def evaluate(y_true: list[str], y_pred: list[str | None], labels: list[str] | None = None) -> EvaluationReport:
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have the same length")
    y_pred = [p if p is not None else NO_SIGN for p in y_pred]
    if labels is None:
        labels = sorted(set(y_true))
    labels = list(labels)
    extra = sorted({p for p in y_pred if p not in labels})  # predictions outside the class list (incl. no sign)
    all_labels = labels + extra
    idx = {lbl: i for i, lbl in enumerate(all_labels)}
    cm = np.zeros((len(all_labels), len(all_labels)), dtype=int)
    for t, p in zip(y_true, y_pred, strict=True):
        if t not in idx:
            idx[t] = len(all_labels)
            all_labels.append(t)
            labels.append(t)
            cm = np.pad(cm, ((0, 1), (0, 1)))
        cm[idx[t], idx[p]] += 1
    per = []
    for lbl in labels:
        i = idx[lbl]
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        precision = _safe_div(tp, tp + fp)
        recall = _safe_div(tp, tp + fn)
        f1 = _safe_div(2 * precision * recall, precision + recall)
        per.append(ClassMetrics(lbl, round(precision, 4), round(recall, 4), round(f1, 4), int(cm[i, :].sum())))
    n = len(y_true)
    return EvaluationReport(
        labels=all_labels,
        accuracy=round(_safe_div(np.trace(cm), n), 4),
        per_class=per,
        macro_precision=round(float(np.mean([c.precision for c in per])) if per else 0.0, 4),
        macro_recall=round(float(np.mean([c.recall for c in per])) if per else 0.0, 4),
        macro_f1=round(float(np.mean([c.f1 for c in per])) if per else 0.0, 4),
        confusion=cm,
        n=n,
    )
