# VisionSign 2.0: Project Documentation

*Real-Time ASL Learning, Translation and Communication Platform. B.Tech final-year project, Department of Computer Engineering, COEP Technological University.*

All numbers in this document were measured on the project's own database and test run, unless they are explicitly marked as coming from the original report. The measured values are in [FINAL_REPORT.md](FINAL_REPORT.md).

---

## 1. Abstract

Few hearing people know sign language, and certified ASL interpreters are scarce. Learners also have no easy way to check whether their own signing is correct.

VisionSign is a web application that combines four things:
- **learning:** a gamified roadmap of 3 units and 15 lessons, with webcam practice checks, XP, streaks, daily quests, a weekly leaderboard and sign tests;
- **sign-to-text translation:** webcam frames are sent over WebSockets to a replaceable recognition provider, smoothed by majority voting, and turned into an English sentence;
- **text-to-sign translation:** English text or speech becomes a sequence of signs, shown as videos, animations or images, with A–Z fingerspelling for unknown words;
- **communication tools:** a two-way Communication Mode, quick phrases, favourites and history.

Version 2.0 adds a vocabulary of 123 entries in 11 categories, an admin dashboard for vocabulary, media and users, and bulk CSV/JSON import.

The client uses React and TypeScript. The server uses FastAPI with SQLite or PostgreSQL, JWT authentication and Alembic migrations.

Recognition sits behind an abstract provider interface: the Ollama llava MVP, a MediaPipe + LSTM (ONNX) model from Stage 2, or a mock for demonstrations. 148 automated tests pass.

The current recognition MVP is not trained on ASL, and it has not been formally evaluated on real signers. The 15 included animations are schematic and have not been verified by an expert.

## 2. Problem statement

People who want to learn ASL usually have only videos and multiple-choice quizzes. Nothing checks their own signing.

When a Deaf person and a hearing person meet without an interpreter, there is no simple shared tool for a basic exchange.

Sign recognition research and sign language education are usually built as separate systems. That makes it hard to plug an improved recogniser into a real learning and communication application.

## 3. Objectives

1. Secure user accounts with JWT authentication and role-based access (learner, admin).
2. A learning roadmap that encourages regular practice through challenges (daily quests), streaks and a weekly leaderboard.
3. Real-time interpretation of the user's signing from the webcam (sign → text), with honest confidence reporting.
4. Text and voice → sign translation, with fingerspelling for words outside the vocabulary.
5. A searchable, categorised vocabulary with media, which administrators can extend by import and upload.
6. Tracking of progress, favourites and translation history.
7. A recognition component that can be replaced without changing the API or the UI.

## 4. Existing system

| Existing approach | Limitation | VisionSign response |
|---|---|---|
| Video lessons and quiz apps | No feedback on the learner's own signing | Webcam practice check with confidence and feedback |
| Printed or online sign dictionaries | Static; no translation of sentences | Dictionary + text-to-sign sequence player + fingerspelling |
| Research recognisers (CNN / LSTM / Transformer scripts) | Not usable by end users; tied to one model | Provider interface inside a full web application |
| Human interpreters | Scarce and expensive; needed for critical situations | VisionSign is a learning and communication aid, **not** a replacement |

## 5. Proposed system

VisionSign is a client–server web application:

- **Learner features:**
  - learning roadmap (15 lessons) with camera practice;
  - sign tests;
  - Sign-to-Text (camera) and Text-to-Sign (text, voice or quick phrase) translation;
  - Communication Mode;
  - dictionary with categories, search, filters and pagination;
  - favourites, history, profile statistics and the weekly leaderboard.
- **Admin features:**
  - statistics dashboard and missing-assets report;
  - create, edit, verify and delete vocabulary;
  - CSV/JSON import with dry run;
  - upload and delete videos, images and animations (with source and licence);
  - user role and activation management.
- **Design principles (from the report):**
  - the recogniser can be replaced;
  - predictions are never presented as certain (confidence threshold, mock and fallback labels);
  - user-centred, gamified learning.

## 6. System architecture

```mermaid
flowchart LR
  subgraph Browser["React client (TypeScript, Vite, Tailwind)"]
    UI[Pages and components]
    CAM[useWebcam + useFrameLoop<br/>JPEG frames 2-5 FPS]
    SP[useSpeechInput<br/>Web Speech API]
    AP[AnimationPlayer<br/>canvas]
  end
  subgraph Server["FastAPI server"]
    REST[REST routers<br/>auth, learning, progress, tests,<br/>vocabulary, admin]
    WS[WebSockets<br/>/ws/asl /ws/practice /ws/translate]
    SVC[Services<br/>learning, gamification, vocabulary,<br/>translation, assets, admin]
    PIPE[Pipeline<br/>smoother, sequence builder, sentence model]
    PROV[Recognition provider interface]
    MEDIA[/media static files/]
  end
  DB[(SQLite / PostgreSQL<br/>SQLAlchemy + Alembic)]
  OLL[Ollama<br/>llava + llama3.2]
  LSTM[MediaPipe + LSTM ONNX]
  MOCK[Mock provider]
  UI -- JSON over HTTPS, JWT --> REST
  CAM -- base64 JPEG over WebSocket --> WS
  UI --> MEDIA
  REST --> SVC --> DB
  WS --> PIPE --> PROV
  PROV --> OLL
  PROV --> LSTM
  PROV --> MOCK
  PIPE -- sentence --> OLL
  WS --> SVC
```

| Layer | Responsibility |
|---|---|
| Presentation | Pages, webcam and microphone access, animation player, WebSocket and REST clients, route guards |
| API | Request validation (Pydantic), authentication (JWT) and role checks, error handling (no stack traces), Swagger |
| Business logic | Lesson states, XP and streaks, quests, leaderboard, tests, vocabulary search, text-to-sign, assets, admin statistics |
| Data | SQLAlchemy models, Alembic migrations, race-safe inserts |
| AI / CV | Provider interface (Ollama, LSTM, mock), response parser, majority-vote smoother, sequence builder, sentence model |

## 7. Technology stack

| Category | Technology | Why |
|---|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, React Router | Component-based UI, type safety, fast builds, responsive styling |
| Backend | FastAPI, Pydantic, Uvicorn | Async REST and WebSockets, validation and Swagger out of the box; same language as the ML code |
| Database | SQLAlchemy 2, Alembic, SQLite / PostgreSQL | One codebase for dev and prod; versioned schema migrations |
| Security | bcrypt, PyJWT, refresh-token rotation | Standard password hashing and stateless access tokens |
| AI / CV | Ollama (llava, llama3.2), OpenCV, NumPy, ONNX Runtime, MediaPipe, TensorFlow/Keras | Local models (privacy), CPU inference, keypoint extraction and LSTM training |
| Testing | pytest, FastAPI TestClient, httpx MockTransport | API, WebSocket, migration and unit tests without real models |
| DevOps | Docker, docker-compose, nginx | Reproducible deployment with PostgreSQL |

## 8. Database schema

There are 17 tables. These come from Figure 4.1 of the report: `users`, `refresh_tokens`, `user_stats`, `units`, `lessons`, `signs`, `user_progress` and `practice_attempts`.

The rest were added because the features need them:
- for version 1 features: `xp_events`, `daily_quests`, `test_sessions`, `auth_tokens`;
- in version 2.0: `categories`, `sign_assets`, `favorites`, `translation_history`, `quick_phrases`.

```mermaid
erDiagram
  users ||--o{ refresh_tokens : has
  users ||--|| user_stats : has
  users ||--o{ auth_tokens : has
  users ||--o{ user_progress : tracks
  users ||--o{ practice_attempts : makes
  users ||--o{ xp_events : earns
  users ||--o{ daily_quests : has
  users ||--o{ test_sessions : takes
  users ||--o{ favorites : saves
  users ||--o{ translation_history : records
  users ||--o{ quick_phrases : owns
  units ||--o{ lessons : contains
  lessons ||--o{ signs : teaches
  categories ||--o{ signs : groups
  signs ||--o{ sign_assets : "has media"
  signs ||--o{ favorites : ""
  signs ||--o{ practice_attempts : ""
  test_sessions ||--o{ practice_attempts : ""
  lessons ||--o{ user_progress : ""
```

**Key tables (2.0):**

| Table | Important columns | Constraints and indexes |
|---|---|---|
| `signs` | label (unique), gloss, kind (word / phrase / letter), aliases (`\|`-separated), meaning, how_to, handshape, verified, recognition_supported, source, content_license, lesson_id?, category_id? | unique(label); index(category_id, kind); FK lesson / category `ON DELETE SET NULL` |
| `categories` | slug (unique), name, description, order | unique(slug) |
| `sign_assets` | sign_id, kind (video / animation / image), filename (unique), mime_type, size_bytes, source, license, created_by | index(sign_id, kind); `ON DELETE CASCADE` |
| `favorites` | user_id, sign_id | unique(user_id, sign_id) |
| `translation_history` | user_id, direction, input_text, output_text, details (JSON), created_at | index(user_id, created_at) |
| `quick_phrases` | user_id (NULL = default phrase), text, order | index(user_id) |
| `users` | + role (learner / admin) | unique(email), unique(username) |

**Migrations:**
- `8bc4254a2a1f` creates the version 1 schema.
- `9f29fb3c663a` is the 2.0 upgrade. It keeps all existing data and marks the 15 lesson signs as recognition-supported. A downgrade is provided.

## 9. Data flow diagrams

**Level 0 (context):**

```mermaid
flowchart LR
  L((Learner)) -- signs via webcam / text / voice / answers --> S[VisionSign]
  S -- feedback, translations, signs, progress --> L
  A((Admin)) -- vocabulary, media, imports, user changes --> S
  S -- statistics, reports --> A
  S <-- frames / prompts, predictions / sentences --> O((Ollama / recognition model))
```

**Level 1: sign-to-text (`/ws/asl`):**

```mermaid
flowchart LR
  F[Webcam frame<br/>JPEG base64] --> D[1 Decode and validate<br/>size, base64, image]
  D --> P[2 Recognition provider<br/>label + confidence]
  P --> M[3 Majority vote<br/>N=5, k>=3, mean conf>=0.60]
  M -->|accepted| Q[4 Sequence builder<br/>3 s duplicate cooldown]
  Q -->|manual or every 4 signs| T[5 Sentence model<br/>llama3.2 or rule-based fallback]
  T --> C[Client: English text]
  T --> H[(translation_history)]
  M -->|prediction events| C
```

**Level 1: text-to-sign (`POST /api/translate/text-to-sign`):**

```mermaid
flowchart LR
  I[English text / speech / quick phrase] --> N[1 Normalise<br/>lower-case, contractions, punctuation]
  N --> G[2 Greedy phrase match<br/>up to 4 words on gloss + aliases]
  G --> S[3 Light stemming<br/>-s -es -ing -ed]
  S --> K{Known sign?}
  K -->|yes| SG[Sign token + media URLs]
  K -->|article / be-verb| SK[Skipped]
  K -->|letters only| FS[Fingerspell A-Z]
  K -->|number / symbol| UN[Unsupported]
  SG & FS & SK & UN --> R[Gloss + tokens + coverage]
  R --> HI[(translation_history)]
  R --> PL[Client sequence player<br/>video > animation > image > text card]
```

**Level 1: lesson practice (`/ws/practice`):** start (sign, mode) → validate that the lesson is unlocked or the test is owned → frames → provider → smoother. The check ends when a sign is accepted or after 15 frames. The attempt is then stored, and for a correct sign the server awards XP, updates the streak and quests, and completes the lesson. Finally the `practice_result` event is sent.

## 10. Module descriptions

| Module | Files | Function |
|---|---|---|
| Authentication | `services/auth_service.py`, `core/security.py`, `core/deps.py` | Register, login (email or username), 24 h access JWT, rotating refresh tokens with reuse detection, logout, email verification, password reset, change password, admin role dependency |
| Learning roadmap | `services/learning_service.py` | Lesson states locked → available → in progress → completed; sequential unlocking; lesson attempts |
| Gamification | `services/gamification.py`, `progress_service.py` | XP (+10 per correct sign, once per lesson per day), levels (100 XP), streaks with +20 / +50 / +200 rewards, 3 daily quests, weekly XP leaderboard (ties share rank) |
| Sign tests | `services/test_service.py` | Tests from completed lessons; report sorted by votes then confidence; evaluated and not-evaluated signs |
| Vocabulary | `services/vocabulary_service.py` | Categories with counts; search with relevance ranking; filters (category, kind, media, verified, recognition, favourites); pagination; admin CRUD; CSV/JSON import (upsert, dry run, all-or-nothing) |
| Text-to-sign | `services/translation_service.py` | Normalisation, phrase matching, stemming, skip list, fingerspelling, history |
| Assets | `services/asset_service.py`, `vision/animation.py` | Upload validation by extension and file signature, size limits, SVG rejected, animation schema validation, storage under `media/`, deletion |
| Communication | `services/communication_service.py` | Favourites (idempotent), history (filter, search, delete, clear; private per user), quick phrases (defaults + personal) |
| Admin | `services/admin_service.py`, `api/routes/admin.py` | Real statistics, missing-assets report, user role and activation (cannot demote self) |
| Recognition | `vision/` | `SignRecognitionProvider` interface; Ollama, LSTM and mock providers; tolerant parser; candidates limited to recognition-supported signs |
| Real-time pipeline | `pipeline/`, `ws/` | Majority-vote smoother, sequence builder, sentence model, latest-frame slot (drops old frames when the model is slow) |
| Frontend | `frontend/src` | Lazy-loaded pages, error boundary, webcam/microphone hooks, canvas animation player, fingerspelling player, sequence player, admin dashboard |

## 11. AI / ML methodology

1. **Recogniser interface.** Every model implements `predict()` and `health_check()`. Sequence models also implement `open_stream()`.
   The model is chosen by `VISION_PROVIDER`. The API and UI never depend on a particular model.
2. **Stage 3 MVP (Ollama llava).** Each frame is resized to at most 512 px and sent to llava with a prompt that lists the 15 candidate signs, asking for JSON with `sign` and `confidence`.
   A tolerant parser handles code fences, percentages, label variants and invalid output. llava is a general vision-language model and is not trained on ASL.
3. **Stage 2 (MediaPipe + LSTM).** Each frame becomes 1662 keypoint values:
   - pose 33 × 4;
   - face 468 × 3;
   - left and right hands 21 × 3 each.

   A rolling buffer of T = 30 frames feeds an LSTM network: LSTM 64 → LSTM 128 → LSTM 64 → Dense 64 → Dense 32 → softmax.
   It is trained with categorical cross-entropy and exported to ONNX for CPU inference. Scripts: `ml/collect_keypoints.py` and `ml/train_lstm.py`.
4. **Temporal smoothing.** A sign is accepted only if it wins at least 3 of the last 5 predictions with a mean confidence of at least 0.60.
5. **Sequence building.** The same sign is not added again while it keeps being seen within 3 s.
6. **Sentence generation.** llama3.2 turns the gloss sequence into one English sentence, without adding facts. If it is unavailable, a rule-based join is used, and the UI labels it as such.
7. **Text-to-sign** is rule-based (see the section 9 diagram), so its behaviour is deterministic and testable.
8. **Animations.** The `visionsign-anim/1` format holds 2-D keyframes for each hand on a 100 × 100 canvas, and the browser interpolates between them. There are two sources:
   - 15 schematic animations authored from the written instructions;
   - recorded MediaPipe sequences converted with `keypoints_to_animation`.
9. **CPU-only operation.** No component requires a GPU. On a CPU, Ollama takes about 3–10 s per frame (per the original report), so the client sends at most one frame at a time and the server drops stale frames.

## 12. Dataset details and licensing

| Content | Size | Source | Licence / status |
|---|---|---|---|
| Learning roadmap signs (text instructions) | 15 | Written by the project team | Project-authored, **not verified** |
| Vocabulary entries (gloss, meaning, aliases) | 123 total: 90 words, 7 phrases, 26 letters | Written by the project team (`backend/app/seed/data/vocabulary.csv`) | Project-authored; 41 have written instructions (15 signs + 26 letters); **0 verified** |
| Schematic animations | 15 | Authored by the project team from the written instructions | Project-authored, schematic, **not verified by an ASL expert** |
| Sign videos | 0 | none included | Admins can upload media they have the right to use. Source and licence are required per file |
| Sign images | 0 | none included | as above |
| Stage 2 keypoint dataset | not included in this repository | The team's own recordings: 3 signs, 30 sequences × 30 frames (per the original report) | Team's own data |
| Public datasets (WLASL, MS-ASL) | not used or bundled | Cited in the report for future work | Licences restrict use (research / non-commercial terms). Check before use |

"Verified" means an admin who knows ASL has reviewed the entry. It is set only through the admin dashboard.

## 13. Model evaluation

| Model | Data | Result | Source |
|---|---|---|---|
| Stage 2 LSTM | Team dataset, 3 signs | 100 % training, 80 % test accuracy on a small test set | Original report (not reproduced here, because the dataset is not in this repository) |
| Stage 2 pipeline (training → ONNX → backend → evaluation) | **Synthetic** separable data, 3 classes | 100 % (pipeline check only, **not a real accuracy**) | `ml/train_lstm.py --synthetic`, verified during development |
| Stage 3 Ollama llava | none | **Not evaluated.** Ollama was not installed on the development machine | none |
| Text-to-sign | Unit tests | Deterministic rule-based behaviour verified by tests | `tests/test_vocabulary.py` |

FR8 tooling is implemented. `python -m scripts.evaluate attempts` computes accuracy, per-sign precision, recall, F1 and a confusion matrix from recorded practice attempts, where the target sign is the ground truth.
`python -m scripts.evaluate dataset --data-dir …` does the same for a held-out keypoint set. Both write Markdown and JSON reports.

## 14. Testing results

There are 148 automated tests: **148 passed, 0 failed** on the final run (see FINAL_REPORT.md for the exact run).

| Test file | Tests | Covers |
|---|---|---|
| `test_auth.py` | 11 | Registration and validation, login, refresh rotation and reuse detection, logout, email verification, password reset, change password, protected routes |
| `test_learning.py` | 14 | Roadmap states, locking, XP and streaks, quests, leaderboard ties, dictionary, health, race-safe inserts |
| `test_pipeline.py` | 13 | Majority-vote smoother and sequence cooldown |
| `test_vision.py` | 20 | Parser (valid and malformed outputs), prediction schema, LSTM model input checks, keypoint vector, 30-frame buffering, metrics, provider unavailable |
| `test_websockets.py` | 10 | `/ws/asl` pipeline and auto-translate, `/ws/practice` lesson and test, `/ws/translate`, invalid messages, unauthorised socket |
| `test_vocabulary.py` | 24 | Categories, pagination, search relevance and aliases, filters, detail, media retrieval and cache headers, gzip, text-to-sign, fingerspelling, favourites, history, quick phrases, recogniser scope, authentication |
| `test_admin.py` | 29 | 403 for learners and 401 for guests on every admin endpoint, stats, missing assets, CRUD, import (dry run, upsert, errors, JSON), uploads (valid / invalid / SVG / size / licence), user management |
| `test_migrations.py` | 27 | Fresh upgrade, v1 → 2.0 upgrade preserving data, downgrade, models-vs-migrations sync, animation validation and conversion |

There was also manual browser testing of every page as a learner and as an admin, at desktop (1280 px), tablet (768 px) and mobile (375 px) widths. Bugs found and fixed are listed in FINAL_REPORT.md.

## 15. Limitations

- Camera recognition is an MVP. llava is not trained on ASL; it covers only 15 signs and has not been evaluated on real users. Movement-based signs are hard to recognise from single frames.
- There are no real sign videos or images. The animations are schematic (hand position, path and a simple hand shape) and contain no facial grammar.
- Text-to-sign is a word-by-word gloss, not ASL grammar. Numbers and symbols are not supported.
- Voice input depends on the browser (Chrome or Edge); Chrome sends the audio to Google.
- Docker, live PostgreSQL, real Ollama inference and live MediaPipe extraction were not run in the development environment.
- It is a prototype, not production-ready: there is no rate limiting, tokens are stored in localStorage, it runs on a single server, and demo credentials exist.

## 16. Future scope

- Record or license real sign videos, and have Deaf / ASL experts review and verify the vocabulary.
- Train and evaluate the keypoint LSTM, or a Transformer, on all 15+ signs with several signers. Report precision, recall, F1 and a confusion matrix.
- Extract keypoints in the browser (MediaPipe JS) to reduce bandwidth and latency.
- Add ASL grammar to text-to-sign (topic–comment order, non-manual markers) and number signs.
- Add text-to-speech for the hearing side of Communication Mode.
- Build a mobile app, and add a Redis cache and rate limiting for multi-user deployment.

## 17. Installation guide

See [README.md](../README.md), sections 3–8. It has exact Windows PowerShell and macOS/Linux commands, Docker, environment variables and test credentials.
There is also [VisionSign_Setup_Guide.pdf](VisionSign_Setup_Guide.pdf), a step-by-step guide for a new Windows laptop.

## 18. User guide

**Learner:**
1. **Register or log in.** If you register, verify your email from the link.
2. **Learn:** open the next available lesson, read the instructions, then press **Check my sign** and sign in front of the camera. A correct sign completes the lesson and unlocks the next one.
3. **Tests:** start a test with signs from completed lessons, sign each one, then **Finish test** to see the report.
4. **Dictionary:** search ("mom", "toilet"), open a category, or filter by Video / Animation / Image / Verified / Camera practice / Favourites. Open a sign for its media and instructions, and tap the heart to save it.
5. **Text to Sign:** type a sentence, press **Speak**, or tap a quick phrase. Then watch the sequence. Unknown words are fingerspelled. Add your own quick phrases with **Add phrase**.
6. **Sign to Text:** press **Start translation** and sign. Recognised signs build a sequence, which is translated automatically every 4 signs or when you press **Translate now**.
7. **Communicate:** the signer uses the camera and presses **Send as message**; the hearing person types, speaks or taps a phrase. Both appear in the conversation. Use **Large text** for readability.
8. **History / Favourites / Profile:** these are in the user menu at the top right. You can review, search, re-run or delete translations, and see XP, streaks and test scores.

**Admin** (log in as an admin, then User menu → Admin):
1. **Overview:** real vocabulary, media and usage statistics, plus the missing-assets list.
2. **Vocabulary:** search, create a sign, then open it to edit text, mark it **Verified**, upload a video, image or animation (source and licence are required) or delete media.
3. **Import:** choose a CSV or JSON file and run **Validate (dry run)**. Fix any reported rows, then **Import**.
4. **Users:** change roles, or disable and enable accounts. You cannot demote or disable yourself.
