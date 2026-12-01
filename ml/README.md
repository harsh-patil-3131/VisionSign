# Stage 2: MediaPipe + LSTM (report Chapter 5)

## Recommended: live keypoint pipeline (real time)

1. Record in the browser: log in as an admin and open **Admin → Training data**. Choose a sign, press **Record**, and sign
   once per take after the "Get ready" countdown. Each take is 30 frames (about 1 s). Record about 30 takes per sign in the
   `train` split, plus about 10 in the `test` split, ideally by another person. The browser uses the same MediaPipe hand and
   pose tracking and the same frame rate as live recognition, so training and live features match exactly. Takes are saved
   as `ml/data/<split>/<SIGN>/<signer>_<n>.npy` with shape (30, 1662). A take with hands visible in fewer than half of its
   frames is rejected.
2. Train: run `python train_lstm.py` (it reads `ml/data` by default) in the environment set up below.
3. Use it: set `VISION_PROVIDER=lstm` in `backend/.env` and restart the backend. Server-side MediaPipe is **not** needed:
   the browser sends the coordinates, and the LSTM predicts on a sliding 30-frame window, on every 2nd frame.

The Python recorder below (`collect_keypoints.py`) still works, but it extracts the face mesh, which the browser does not.
Don't mix data from the two recorders in one model.

These scripts build the Stage 2 recogniser that plugs into the backend as `VISION_PROVIDER=lstm`. The steps are:

1. Record keypoints with your webcam. Each frame becomes 1662 values: pose 33×4, face 468×3, two hands 21×3 each.
2. Train an LSTM on sequences of T=30 frames, using categorical cross-entropy.
3. Export it to ONNX, in `backend/models/sign_lstm.onnx` and `labels.json`.
4. Evaluate it with accuracy, precision, recall, F1 and a confusion matrix.

## Setup (separate environment; TensorFlow is large)

```powershell
cd visionsign\ml
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### MediaPipe version note

- **mediapipe 0.10.x** (Python ≤ 3.12) has the legacy `solutions.holistic` API used in Stage 2. It needs no extra files.
- **mediapipe 1.x** (the only version for Python 3.13) has just the Tasks `HolisticLandmarker`. It needs the model file `holistic_landmarker.task` from the MediaPipe models page in Google's documentation.
  Save it as `backend/models/holistic_landmarker.task`, or point `MEDIAPIPE_HOLISTIC_MODEL` to it.

## 1. Collect data

```powershell
python collect_keypoints.py --signs HELLO "THANK YOU" YES --sequences 30 --split train --signer-id 1
python collect_keypoints.py --signs HELLO "THANK YOU" YES --sequences 10 --split test  --signer-id 2
```

This writes `data/<split>/<SIGN>/<signer>_<n>.npy` files of shape (30, 1662). Spaces in sign names are saved as `_`.
For a fair test set, use a different signer or session (report §5.7).

## 2. Train and export

```powershell
python train_lstm.py --data data --epochs 200
```

The script prints the training accuracy and the test-set metrics, writes `backend/models/sign_lstm.onnx`, `labels.json` and `training_report.md`, and checks that the ONNX output matches Keras.

To smoke-test the pipeline without recording anything:

```powershell
python train_lstm.py --synthetic --epochs 15 --out some\temp\folder
```

The synthetic model is not a real sign model, so don't put it in `backend/models`.

## 3. Use it in the app

In `backend/.env`, set `VISION_PROVIDER=lstm` and restart the backend.
- **Live mode (default):** the browser sends keypoints at up to 30 FPS. The 30-frame window fills in about 1–1.5 s, and
  after that the LSTM predicts on every 2nd frame.
- **Legacy mode:** if a client sends JPEG frames instead, the backend extracts keypoints itself. This needs `mediapipe`
  installed in the backend environment and, at 2–5 FPS, takes 6–15 s to fill the window (report §5.6).

## 4. Evaluate on a held-out set

```powershell
cd ..\backend
.\.venv\Scripts\python -m scripts.evaluate dataset --data-dir ..\ml\data\test --out reports\lstm_eval
```
