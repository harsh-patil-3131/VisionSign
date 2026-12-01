"""Train the Stage 2 LSTM sign classifier and export it to ONNX for the backend (report §5.1, §5.6).

    python train_lstm.py                      # uses ml/data (recorded in admin > Training data)
    python train_lstm.py --data data --epochs 200
    python train_lstm.py --synthetic        # pipeline smoke test with generated data (NOT a real model)

Input: data/train/<SIGN>/*.npy (and optionally data/test/<SIGN>/*.npy), each (30, 1662) float32.
Output: <out>/sign_lstm.onnx, <out>/labels.json, <out>/training_report.md (default out: backend/models).
Loss: categorical cross-entropy (Eq. 5.7). Evaluation: accuracy, precision, recall, F1, confusion matrix.
"""
import argparse
import json
import os

import numpy as np

from common import BACKEND, FEATURES, ROOT, SEQ_LEN, dir_label, metrics


def load_split(folder: str) -> tuple[np.ndarray, list[str]]:
    X, y = [], []
    if not os.path.isdir(folder):
        return np.zeros((0, SEQ_LEN, FEATURES), np.float32), []
    for cls in sorted(os.listdir(folder)):
        cdir = os.path.join(folder, cls)
        if not os.path.isdir(cdir):
            continue
        for f in sorted(os.listdir(cdir)):
            if f.endswith(".npy"):
                arr = np.load(os.path.join(cdir, f)).astype(np.float32)
                if arr.shape != (SEQ_LEN, FEATURES):
                    print(f"skip {f}: shape {arr.shape}")
                    continue
                X.append(arr)
                y.append(dir_label(cls))
    return (np.stack(X) if X else np.zeros((0, SEQ_LEN, FEATURES), np.float32)), y


def synthetic(labels: list[str], per_class: int, seed: int = 0) -> tuple[np.ndarray, list[str]]:
    """Separable random sequences: each class has its own mean trajectory. For testing the pipeline only."""
    rng = np.random.default_rng(seed)
    X, y = [], []
    for i, lbl in enumerate(labels):
        base = rng.normal(0, 1, (SEQ_LEN, FEATURES)).astype(np.float32) * 0.3 + i * 0.2
        for _ in range(per_class):
            X.append(base + rng.normal(0, 0.15, base.shape).astype(np.float32))
            y.append(lbl)
    return np.stack(X), y


def stratified_split(X, y, test_frac, seed=0):
    rng = np.random.default_rng(seed)
    y = np.asarray(y)
    train_idx, test_idx = [], []
    for cls in np.unique(y):
        idx = np.where(y == cls)[0]
        rng.shuffle(idx)
        k = max(1, int(round(len(idx) * test_frac)))
        test_idx += list(idx[:k])
        train_idx += list(idx[k:])
    return X[train_idx], list(y[train_idx]), X[test_idx], list(y[test_idx])


def build_model(n_classes: int):
    import keras
    from keras import layers

    model = keras.Sequential(
        [
            keras.Input(shape=(SEQ_LEN, FEATURES), name="keypoints"),
            layers.LSTM(64, return_sequences=True, activation="tanh"),
            layers.LSTM(128, return_sequences=True, activation="tanh"),
            layers.LSTM(64, return_sequences=False, activation="tanh"),
            layers.Dense(64, activation="relu"),
            layers.Dense(32, activation="relu"),
            layers.Dense(n_classes, activation="softmax", name="probs"),
        ]
    )
    model.compile(optimizer=keras.optimizers.Adam(1e-3), loss="categorical_crossentropy", metrics=["categorical_accuracy"])
    return model


def export_onnx(model, path: str) -> None:
    import tensorflow as tf
    import tf2onnx

    spec = (tf.TensorSpec((None, SEQ_LEN, FEATURES), tf.float32, name="keypoints"),)

    @tf.function(input_signature=spec)
    def serve(x):
        return model(x, training=False)

    tf2onnx.convert.from_function(serve, input_signature=spec, opset=17, output_path=path)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", default=os.path.join(ROOT, "data"), help="folder with train/ (and test/); default ml/data")
    p.add_argument("--epochs", type=int, default=200)
    p.add_argument("--batch-size", type=int, default=16)
    p.add_argument("--test-frac", type=float, default=0.2, help="used when there is no data/test folder")
    p.add_argument("--out", default=os.path.join(BACKEND, "models"))
    p.add_argument("--synthetic", action="store_true", help="train on generated data to smoke-test the pipeline")
    args = p.parse_args()

    import keras

    keras.utils.set_random_seed(0)
    if args.synthetic:
        labels = ["HELLO", "THANK YOU", "YES"]
        X, y = synthetic(labels, per_class=20)
        Xtr, ytr, Xte, yte = stratified_split(X, y, args.test_frac)
        print("WARNING: synthetic data - the exported model is for pipeline testing only.")
    else:
        Xtr, ytr = load_split(os.path.join(args.data, "train"))
        Xte, yte = load_split(os.path.join(args.data, "test"))
        if len(Xtr) == 0:
            raise SystemExit(f"No training data in {args.data}/train (run collect_keypoints.py first)")
        if len(Xte) == 0:
            Xtr, ytr, Xte, yte = stratified_split(Xtr, ytr, args.test_frac)
        labels = sorted(set(ytr))

    idx = {lbl: i for i, lbl in enumerate(labels)}
    Ytr = keras.utils.to_categorical([idx[v] for v in ytr], len(labels))
    print(f"train: {len(Xtr)} sequences, test: {len(Xte)} sequences, classes: {labels}")

    model = build_model(len(labels))
    model.fit(Xtr, Ytr, epochs=args.epochs, batch_size=args.batch_size, verbose=2)

    train_acc = float(np.mean(np.argmax(model.predict(Xtr, verbose=0), 1) == [idx[v] for v in ytr]))
    pred = [labels[i] for i in np.argmax(model.predict(Xte, verbose=0), 1)]
    report = metrics.evaluate(yte, pred, labels=list(labels))
    print(f"\nTraining accuracy: {train_acc:.3f}")
    print(report.to_markdown())

    os.makedirs(args.out, exist_ok=True)
    onnx_path = os.path.join(args.out, "sign_lstm.onnx")
    export_onnx(model, onnx_path)
    with open(os.path.join(args.out, "labels.json"), "w", encoding="utf-8") as f:
        json.dump(labels, f)
    with open(os.path.join(args.out, "training_report.md"), "w", encoding="utf-8") as f:
        f.write("# Stage 2 LSTM training report\n\n")
        if args.synthetic:
            f.write("**Synthetic data - pipeline test only, not a real sign model.**\n\n")
        f.write(f"Training accuracy: {train_acc:.3f}\n\nTest set:\n\n{report.to_markdown()}\n")

    # verify the exported model with onnxruntime (same runtime as the backend)
    import onnxruntime as ort

    sess = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
    out = sess.run(None, {sess.get_inputs()[0].name: Xte[:1]})[0]
    keras_out = model.predict(Xte[:1], verbose=0)
    print(f"\nExported {onnx_path}; max |onnx - keras| = {float(np.max(np.abs(out - keras_out))):.2e}")


if __name__ == "__main__":
    main()
