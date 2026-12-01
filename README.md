# VisionSign 2.0: ASL Learning, Translation and Communication Platform

VisionSign is a web application for learning and using American Sign Language (ASL).

**Version 1** implemented the B.Tech report:
- a gamified learning roadmap with webcam practice checks;
- real-time sign-to-text translation;
- XP, streaks, daily quests, a weekly leaderboard and sign tests.

**Live recognition** (latest update):
- MediaPipe hand and pose tracking runs **in the browser** at up to 30 FPS and draws the hand skeleton on the camera
  view: coloured finger bones with dotted joints.
- Only the coordinates go to the server, where an LSTM recognises the sign from the last 30 frames.
- Ollama (llama3.2) turns the recognised signs into an English sentence.
- Admins record training data in the browser (**Admin → Training data**). See section 6.

**Version 2.0** adds:
- a categorised **vocabulary dictionary** with search, filters and pagination;
- **text-to-sign translation**, with an animation player and A–Z **fingerspelling**;
- **voice input**, **quick phrases** and a two-way **Communication Mode**;
- **favourites** and **translation history**;
- an **admin dashboard**: vocabulary management, CSV/JSON import, media uploads and user management.

> VisionSign is an educational tool. It is **not** a substitute for a qualified sign language interpreter.
> Sign recognition from the camera is an MVP: the Ollama vision model is not trained on ASL.
> The animations are schematic and have not been verified by an ASL expert.
> Read section 10 (limitations) before a demonstration.

Detailed documents:
- [docs/PROJECT_DOCUMENTATION.md](docs/PROJECT_DOCUMENTATION.md): the full report documentation, 18 sections.
- [docs/VIVA_PREPARATION.md](docs/VIVA_PREPARATION.md): demonstration script, plus viva questions and answers.
- [docs/FINAL_REPORT.md](docs/FINAL_REPORT.md): measured statistics and test results.
- [docs/REQUIREMENTS_TRACKER.md](docs/REQUIREMENTS_TRACKER.md): status of every requirement.

---

## 1. Technology stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, React Router (icons: lucide-react); route-level code splitting |
| Backend | FastAPI, Pydantic, SQLAlchemy 2, Alembic, JWT (PyJWT), bcrypt, WebSockets, gzip compression |
| Database | SQLite (development / tests), PostgreSQL (production / Docker) |
| AI / CV | MediaPipe Tasks for Web (in-browser hand + pose tracking), LSTM (TensorFlow/Keras → ONNX Runtime, CPU), Ollama (llama3.2 sentences; llava optional), OpenCV, NumPy |
| Browser APIs | `getUserMedia` (webcam), Web Speech API (voice input), Canvas (animation player), MediaRecorder |
| DevOps | Docker, docker-compose, nginx, pytest |

No GPU is required. Every model runs on the CPU. Ollama is faster with a GPU but optional, and the app also runs without Ollama.

## 2. Folder structure

```
visionsign/
├─ backend/
│  ├─ app/
│  │  ├─ main.py            FastAPI app, CORS, gzip, /media static files, /health, Swagger (/docs)
│  │  ├─ core/              settings (.env), security (bcrypt, JWT), auth + admin dependencies, errors
│  │  ├─ db/                engine/session, race-safe insert helper
│  │  ├─ models/            users, content (units, lessons, signs, categories, assets), activity, communication
│  │  ├─ schemas/           Pydantic request/response models
│  │  ├─ api/routes/        auth, learning, progress, tests, vocabulary (2.0), admin (2.0)
│  │  ├─ ws/                WebSockets: /ws/asl, /ws/practice, /ws/translate
│  │  ├─ services/          auth, learning, gamification, progress, tests, vocabulary, translation,
│  │  │                     assets, communication (favourites/history/phrases), admin, email
│  │  ├─ pipeline/          majority-vote smoother, sequence builder, sentence model, evaluation metrics
│  │  ├─ vision/            recognition providers (ollama / lstm / mock), parser, keypoints, animation format
│  │  └─ seed/              roadmap content, vocabulary.csv (123 entries), schematic animations, demo accounts
│  ├─ alembic/versions/     2 migrations (v1 schema, 2.0 upgrade)
│  ├─ scripts/              evaluate.py (FR8), import_vocabulary.py, make_admin.py, project_stats.py
│  ├─ tests/                pytest suite (166 tests)
│  ├─ media/                uploaded videos / images / animations (created automatically)
│  └─ Dockerfile, requirements*.txt, .env.example
├─ frontend/src/
│  ├─ components/           Layout, ErrorBoundary, AnimationPlayer, SignMedia, TextToSignPanel, PracticeChecker, ...
│  ├─ hooks/                useWebcam, useSignSocket, useFrameLoop, useSpeechInput, useApi
│  └─ pages/                Home, Learn, Lesson, Translate, TextToSign, Communication, Dictionary, Favourites,
│                           History, Tests, Leaderboard, Profile, admin/AdminPages
├─ ml/                      Stage 2: collect_keypoints.py, train_lstm.py, keypoints_to_animation.py
├─ docs/                    documentation, viva preparation, final report, setup guide PDF
└─ docker-compose.yml
```

## 3. Prerequisites

- **Python 3.11 or newer.** Developed and tested on Python 3.13.2.
- **Node.js 20 or newer.** Tested on Node 22.16.
- **Optional:** [Ollama](https://ollama.com) with `llava` and `llama3.2`, for real camera recognition and sentence generation.
- **Optional:** Docker Desktop (for the PostgreSQL deployment).
- A webcam, plus Chrome or Edge. Voice input needs Chrome or Edge.

## 4. Install and run on Windows (PowerShell)

Open PowerShell in the `visionsign` folder.

**Backend (once):**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env
.\.venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(48))"
notepad .env
```

In `.env`, set the two lines below:
- `JWT_SECRET=` the printed value
- `VISION_PROVIDER=mock` (or `ollama`, see section 6)

Then create the database and load the content:

```powershell
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\python -m app.seed --demo
```

**Frontend (once), in a second PowerShell window:**

```powershell
cd frontend
npm install
```

**Every time you run the app:**

```powershell
# window 1 - in visionsign\backend
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

```powershell
# window 2 - in visionsign\frontend
npm run dev
```

- App: http://localhost:5173
- API documentation (Swagger): http://localhost:8000/docs
- Health check: http://localhost:8000/health

## 5. Install and run on macOS / Linux (bash)

```bash
cd backend
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements-dev.txt
cp .env.example .env            # edit JWT_SECRET and VISION_PROVIDER
./.venv/bin/alembic upgrade head
./.venv/bin/python -m app.seed --demo
./.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm install
npm run dev
```

### Upgrading an existing version 1 database

```powershell
.\.venv\Scripts\alembic upgrade head      # adds the 2.0 tables/columns, keeps all users and progress
.\.venv\Scripts\python -m app.seed        # adds vocabulary, alphabet, animations, quick phrases (idempotent)
```

### Docker (PostgreSQL + backend + nginx frontend)

```powershell
copy .env.example .env      # in the visionsign folder; set JWT_SECRET
docker compose up --build   # http://localhost:8080
docker compose exec backend python -m app.seed --demo     # optional demo accounts
docker compose --profile ollama up --build                # also run Ollama in a container
```

> Docker was **not available** on the development machine, so the Docker files have not been built or run here. The migration SQL has been compiled for PostgreSQL, but it hasn't been run against a live PostgreSQL server.

## 6. Recognition provider (`VISION_PROVIDER` in `backend/.env`)

| Value | What it does | Needs |
|---|---|---|
| `lstm` | **Live, real-time mode.** The browser tracks the hands (MediaPipe) and sends keypoints; a trained LSTM recognises the sign. | `backend/models/sign_lstm.onnx` + `labels.json`, trained from data you record (see below) |
| `mock` | Same live hand tracking and skeleton overlay, but the sign labels are **simulated** while a hand is visible. The UI shows a "Mock Mode" banner. | nothing |
| `ollama` | Stage 3 MVP. JPEG frames go to llava (slow on a CPU: 3–10 s per frame). | `ollama pull llava` |

Sentence generation always uses Ollama `llama3.2` when it is running (`ollama pull llama3.2`), whatever the provider.

**Live recognition: how it works and how to set it up**

```
camera ─► MediaPipe in the browser (hands + pose, up to 30 FPS, GPU/WebGL) ─► skeleton overlay
       ─► /ws/asl: keypoints only (~2 KB per frame)
       ─► LSTM on the last 30 frames (every 2nd frame) ─► majority vote (7 of 10) ─► sign sequence
       ─► Ollama llama3.2 every 4 signs (or "Translate now") ─► English sentence
```

1. Hand tracking models: the app loads `hand_landmarker.task` and `pose_landmarker_lite.task` from Google's model CDN.
   For offline use (for example in an exam hall), run `npm run fetch-models` once in `frontend`. That saves about 13 MB to
   `frontend/public/models`.
2. Record training data: log in as `admin` and open **Admin → Training data**. Record about 30 takes per sign (`train`) and
   about 10 (`test`), ideally from a second person. Each take is about 1 second.
3. Train: in `ml` (with its own environment, see `ml/README.md`), run `python train_lstm.py`. It writes
   `backend/models/sign_lstm.onnx`, `labels.json` and a training report with accuracy, precision, recall, F1 and a
   confusion matrix.
4. Set `VISION_PROVIDER=lstm` in `backend\.env`, start Ollama with `llama3.2`, and restart the backend.

Until a model is trained, use `VISION_PROVIDER=mock` to demonstrate the live tracking with simulated labels.

The recogniser only targets the **15 recognition-supported signs**, the lesson signs. It does not cover the whole vocabulary.

**Setting up Ollama:**
1. Install Ollama from https://ollama.com/download. It runs in the background on `http://127.0.0.1:11434`.
2. Run `ollama pull llama3.2` for sentences. `ollama pull llava` is only needed for `VISION_PROVIDER=ollama`.
3. Run `.\.venv\Scripts\python -m scripts.check_ollama --infer`. It checks the connection, the models and the setting,
   and times one real call to each model. With the `lstm` or `mock` provider it reports the provider setting as a
   problem; that line can be ignored.
4. Restart the backend.

With `VISION_PROVIDER=ollama`, expect 3–10 s per camera frame on a CPU. Use 2 FPS and hold each sign steady.

Without Ollama, sign-to-text sentences fall back to a simple word join, and the UI labels them as the fallback.

## 7. Test credentials (created by `python -m app.seed --demo`)

All demo accounts use the password **`Visionsign@2026`**. Change or delete them before any real deployment.

| Role | Username | Email | Seeded progress |
|---|---|---|---|
| Admin | `admin` | admin@visionsign.dev | none (admin dashboard access) |
| Learner | `learner` | learner@visionsign.dev | 3 lessons |
| Learner | `aman` | aman@visionsign.dev | 7 lessons |
| Learner | `kshitij` | kshitij@visionsign.dev | 5 lessons |
| Learner | `priya` | priya@visionsign.dev | 2 lessons |

To make another existing account an admin: `.\.venv\Scripts\python -m scripts.make_admin <email-or-username>`.

Email verification and password-reset links are printed in the backend window when SMTP is not configured.

## 8. Useful commands (in `backend`)

| Purpose | Command |
|---|---|
| Run all tests (166) | `.\.venv\Scripts\python -m pytest` |
| Real project statistics | `.\.venv\Scripts\python -m scripts.project_stats` |
| Import vocabulary from a file | `.\.venv\Scripts\python -m scripts.import_vocabulary my_signs.csv --dry-run` |
| Model evaluation (FR8) | `.\.venv\Scripts\python -m scripts.evaluate attempts` |
| Reset to a fresh demo database | stop the server, `del visionsign.db`, delete the `media` folder, then `alembic upgrade head` and `python -m app.seed --demo` |

### Vocabulary file format (CSV)

```
label,gloss,category,kind,aliases,meaning,handshape,movement,how_to,tips,verified,source,license
RAIN,Rain,Weather,word,rain|raining,Water falling from clouds.,,,,,no,Our team,Project-authored
```

- Rows are matched by `label`: new labels are created and existing ones updated. Empty cells keep the existing values.
- `aliases` are the English words the translator maps to the sign, separated by `|`.
- If any row is invalid, nothing is saved.

## 9. API overview

All endpoints are documented in Swagger (`/docs`).

- **Learner endpoints** (`/api/...`): auth, units/lessons, signs, progress, quests, leaderboard, tests, categories, vocabulary, translate/text-to-sign, fingerspell, favorites, history, phrases.
- **Admin endpoints** (`/api/admin/...`): stats, missing-assets, vocabulary CRUD, vocabulary import, asset upload/delete, users. These return 403 for non-admin users.
- **WebSockets:** `/ws/asl` (live sign-to-text), `/ws/practice` (lesson and test checks), `/ws/translate`.
  `/ws/asl` and `/ws/practice` accept `{"type":"keypoints","pose":[132],"left":[63]|null,"right":[63]|null}` (live)
  or `{"type":"frame","data":"<jpeg>"}`. The `ready` event says which one the active recogniser expects.
- **Training data (admin):** `GET /api/admin/dataset`, `POST /api/admin/dataset/sequences`, `DELETE /api/admin/dataset/last`.
- **Media:** `/media/<file>`. This supports range requests and is cached for a week.

## 10. Limitations

- **Camera recognition.** Live recognition needs an LSTM trained on data you record. **No trained model is included**, so
  until you train one, Mock Mode simulates the labels; the hand tracking itself is real. Even with a model, it recognises
  only the signs it was trained on (at most the 15 lesson signs). The face mesh is not tracked in the browser, for speed.
  Recognition accuracy has **not** been evaluated on real users; the training report gives the held-out test metrics.
  llava (the `ollama` provider) is not trained on ASL and is slow on a CPU.
- **Media.** **No real sign videos or images are included.** The 15 animations are schematic, authored by the team, and not expert-verified. **0 signs are marked as verified.** Admins can upload properly licensed media.
- **Text-to-sign** produces a word-by-word gloss in English word order. It is not grammatical ASL. Numbers and symbols are not translated.
- **Voice input** depends on the browser (Chrome or Edge). In Chrome, the audio is processed by Google's speech service.
- **Not verified in this environment:** Docker, a live PostgreSQL server, real Ollama inference, and hand detection on a
  real person. The in-browser tracker was tested with a synthetic camera stream: the models load and run, but there were no hands to detect.
- **This is not production-ready.** It is a final-year project prototype: it has no rate limiting, it uses demo credentials, and it is a single-server deployment.
