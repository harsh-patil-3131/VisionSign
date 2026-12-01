# VisionSign 2.0: External Examination and Viva Preparation

## 1. Before the examiners arrive (15 minutes before)

1. Start the backend: `.\.venv\Scripts\python -m uvicorn app.main:app --port 8000` (in `backend`).
2. Start the frontend: `npm run dev` (in `frontend`). Open http://localhost:5173.
3. Open http://localhost:8000/health. `database` must show `"ok"`. Note whether `vision.provider` is `mock` or `ollama`.
4. If you use Ollama, warm it up: open Translate and sign one frame. The first llava call loads the model and can take 20–60 s.
5. Open three browser tabs, each logged in with a different role:
   - a learner (`learner`);
   - a second learner, for the leaderboard;
   - the admin (`admin`).
6. Allow camera and microphone access for `localhost` in the browser.
7. Have a terminal ready in `backend` for `python -m pytest` and `python -m scripts.project_stats`.
8. **Fallback plan:** if the camera or Ollama misbehaves, set `VISION_PROVIDER=mock` in `.env` and restart the backend. The UI clearly shows "Mock Mode".

## 2. Demonstration sequence (about 12 minutes)

| # | Show | What to say |
|---|---|---|
| 1 | Landing page, then **Register** a new account (show a validation error first) | JWT auth, bcrypt hashing, Pydantic validation on both client and server |
| 2 | **Home** dashboard | Continue-learning card, streak, XP and weekly league rank. All of it comes from the database |
| 3 | **Learn** roadmap → open lesson 1 | Four lesson states (locked / available / in progress / completed); lessons unlock in order |
| 4 | **Check my sign** in the lesson | Frames go over the `/ws/practice` WebSocket at 2–5 FPS. A sign needs 3 of 5 votes with mean confidence ≥ 0.60. Show the +10 XP, streak and quest messages |
| 5 | **Sign to Text** (Translate) | `/ws/asl`, current sign, confidence meter, sign sequence; auto-translation every 4 signs; the llama3.2 sentence (or the labelled fallback) |
| 6 | **Dictionary** → search "mom" → open a category → filter "Animation" → open **Hello** | Aliases, filters in the URL, server-side pagination, and the canvas animation player. Point out that it's marked "schematic" |
| 7 | Tap the ♥ → **Favourites** | Per-user favourites (unique constraint, idempotent API) |
| 8 | **Text to Sign**: type "Good morning Zara, I need water" | Phrase matching (GOOD MORNING), fingerspelling of an unknown name (Z-A-R-A), the sequence player, and the coverage counts |
| 9 | Press **Speak** and say "thank you", then tap a quick phrase and add your own | Web Speech API voice input; default and personal quick phrases |
| 10 | **Communicate** | Signer on the camera and hearing person typing, in one transcript; large-text mode |
| 11 | **History** | Both directions saved; filter, search, re-run and delete |
| 12 | **Tests** → start → sign → **Finish** | The report sorts evaluated signs by votes and then confidence, and lists the signs that weren't evaluated |
| 13 | **Leaderboard** and **Profile** | Weekly XP ledger, ties share a rank; test scores, accuracy, recent attempts |
| 14 | Log in as **admin** → Admin → Overview | Real statistics, including the honest zeros (videos, verified) and the missing-assets list |
| 15 | Admin → Vocabulary → open WATER → upload an image or video (source and licence) → mark Verified | File checks by extension and file signature, size limits, SVG rejected, media served with caching |
| 16 | Admin → Import → **Validate (dry run)** a CSV containing one bad row | Row-level errors; nothing is saved when any row is invalid |
| 17 | As a learner, open `/admin` | "Administrators only" in the UI, and the API returns 403. This is role-based authorisation |
| 18 | Terminal: `python -m pytest`, then show `/docs` | 148 automated tests; Swagger API documentation |

## 3. Technical explanation of each module (short answers)

- **Authentication.**
  - The password is hashed with bcrypt.
  - Login returns a 24 h access JWT plus a random refresh token, which is stored only as a SHA-256 hash.
  - Each refresh rotates the token. Reusing an old one revokes all of that user's sessions.
  - The admin role is checked by a FastAPI dependency (`get_admin_user`).
- **Learning and gamification.**
  - Only `in_progress` and `completed` are stored; `locked` and `available` are computed from the order.
  - XP is written to an `xp_events` ledger. The weekly leaderboard sums that ledger since Monday 00:00 in the app timezone.
- **Real-time recognition.**
  - The browser sends a JPEG frame and waits for the answer before sending the next, so a slow model never builds a backlog.
  - The server keeps only the latest frame.
  - The smoother removes per-frame flicker, and the sequence builder suppresses repeats.
- **Text-to-sign.**
  - Rule-based, so it is deterministic and testable: normalise, greedy longest phrase match, stemming, skip list, then fingerspelling.
  - It returns signs with their media URLs, and the client plays them in order.
- **Vocabulary and media.**
  - One `signs` table holds words, phrases and letters, with categories and assets.
  - Search ranks exact matches above prefix matches, then alias matches.
  - Assets are validated by extension and magic bytes, stored with random names, and served by `/media` with byte-range support and a one-week immutable cache.
- **Admin import.**
  - CSV/JSON rows are upserted by label, and empty cells don't overwrite existing values.
  - Alias conflicts are detected, and the whole import is all-or-nothing.
- **Frontend.**
  - Pages are lazy-loaded (code splitting), and an error boundary keeps one broken component from blanking the page.
  - Hooks wrap the webcam, the WebSocket, the frame loop and speech input.

## 4. Database explanation

- There are 17 tables: 8 from Figure 4.1 of the report, 4 added for version 1 features, and 5 added in version 2.0.
  - `xp_events` and `daily_quests` exist because the weekly leaderboard and quests need their own history.
  - `categories`, `sign_assets`, `favorites`, `translation_history` and `quick_phrases` came in 2.0.
- **Integrity:**
  - unique constraints on email, username, sign label, category slug, favourite (user, sign), progress (user, lesson) and quest (user, date, type);
  - foreign keys with CASCADE or SET NULL;
  - indexes on `(user_id, created_at)` for attempts and history, and on `(sign_id, kind)` for assets.
- **Race safety:** concurrent "create if missing" operations (quests, lesson progress, favourites) use `INSERT … ON CONFLICT DO NOTHING`. This was a real bug found during testing.
- **Migrations:** Alembic, with two revisions. Upgrading from version 1 keeps all users and progress, and a test checks that models and migrations stay in sync.

## 5. AI / ML explanation

- **Why a provider interface?** The recogniser is the part most likely to change. `SignRecognitionProvider` (`predict`, `health_check`, `open_stream`) keeps the API, WebSockets and UI independent of the model. You switch with `VISION_PROVIDER`.
- **Stage 3 MVP (llava).**
  - What it is: a general vision-language model prompted with the 15 candidate signs, returning JSON.
  - Strengths: no training data needed, and it runs locally.
  - Weaknesses: it isn't trained on ASL; a single frame can't capture movement; the confidence is not a calibrated probability; and it takes 3–10 s per frame on a CPU.
- **Stage 2 (MediaPipe + LSTM).**
  - 1662 keypoints per frame and a 30-frame sequence feed stacked LSTMs and a softmax layer, trained with cross-entropy.
  - The model is exported to ONNX for CPU inference.
  - The report's result was 100 % training and 80 % test accuracy on 3 signs, which suggests overfitting on a tiny dataset.
- **Majority voting.** With N = 5 and k = 3, at most one sign can win (2k > N). Mean confidence must be at least 0.60, so a single wrong frame doesn't change the output.
- **Evaluation (FR8).** `scripts/evaluate.py` produces accuracy, precision, recall, F1 and a confusion matrix, from recorded attempts or a held-out keypoint set.
- **Animations.** `visionsign-anim/1` is a set of 2-D hand keyframes. The 15 included ones are schematic; recorded MediaPipe sequences can be converted into real ones.

## 6. API architecture explanation

- **REST** (JSON, Bearer JWT) for CRUD and queries. **WebSockets** for streaming camera frames, which need low latency, two-way messages and server-pushed events.
- Errors have one consistent shape, `{error, message, details?}`, and stack traces are never sent to the client.
- Responses over 1 KB are gzip-compressed. Media is excluded so that video range requests work.
- OpenAPI/Swagger documentation is generated automatically at `/docs`.
- Admin routes sit under `/api/admin`, protected by a role dependency (403 for learners, 401 for guests).

## 7. Important viva questions and answers

1. **Why FastAPI rather than Django or Flask?** It has native async and WebSocket support, Pydantic validation, automatic Swagger docs, and it uses the same Python stack as the ML code.
2. **Why WebSockets for frames instead of HTTP POST?** One persistent connection, much lower overhead per frame, and the server can push prediction, sequence and translation events whenever they're ready.
3. **How do you prevent duplicate signs?** Two layers. The smoother needs 3 of 5 votes. The sequence builder ignores the same sign while it keeps being seen within a 3 s cooldown.
4. **Is the confidence a probability?** No. llava's number is self-reported and uncalibrated. That's why we threshold it, smooth over frames and never present it as certainty.
5. **How accurate is your recogniser?** Stage 2 reached 80 % test accuracy on 3 signs, from a very small test set. Stage 3 hasn't been formally evaluated. The evaluation tooling is implemented, and evaluating with real signers is future work.
6. **How does text-to-sign handle unknown words?** If a word is not in the vocabulary (after stemming), it is fingerspelled letter by letter. Articles and forms of "be" are skipped; numbers are reported as unsupported.
7. **Is your text-to-sign real ASL?** No. It is a word-by-word gloss in English order. ASL grammar, such as topic–comment order and non-manual markers, is future work.
8. **How do you secure file uploads?** Admin only. We check an allow-list of extensions, check magic bytes (file signatures), enforce size limits and reject SVG, which can contain scripts. Files get random names and are served with `X-Content-Type-Options: nosniff`. Every file needs a source and a licence.
9. **How is authorisation enforced?** On the server, via the `get_admin_user` dependency on every admin route. The frontend `AdminRoute` is only for user experience; the API returns 403 regardless.
10. **What happens if Ollama is down?** `/health` reports it. Frame recognition returns a `provider_unavailable` error event, and sentence generation falls back to a rule-based join that the UI labels as such.
11. **How did you test it?** 148 pytest tests:
    - unit tests: smoother, parser, metrics, animation format;
    - API and WebSocket integration tests using the mock provider and a mocked Ollama;
    - authorisation tests;
    - migration tests (fresh database, v1 → 2.0 upgrade, downgrade, model/migration sync).

    Plus manual browser testing at three screen sizes.
12. **Can it run without a GPU?** Yes. All inference runs on the CPU (onnxruntime, Ollama). On a CPU, llava is slow, so the client limits frames in flight and the server drops stale frames.
13. **What is "verified"?** A flag that an admin sets after a knowledgeable signer reviews the entry. Currently it is 0 for all entries, because none have been expert-reviewed.
14. **Why SQLite and PostgreSQL?** SQLite needs no setup for development and tests; PostgreSQL is for concurrent production use. SQLAlchemy and Alembic keep one codebase for both.
15. **How do you handle concurrent requests creating the same row?** With `INSERT … ON CONFLICT DO NOTHING` on the unique constraints. We found this bug when React StrictMode sent two requests at the same time.
16. **What are the ethical concerns?** Misinterpretation in legal or medical settings could cause harm, so we say clearly that it is not an interpreter. The camera frames are not stored by default, and the models run locally. Voice input in Chrome uses Google's service. Content should be reviewed by the Deaf community.

## 8. Challenges and solutions

| Challenge | Solution |
|---|---|
| Per-frame predictions flicker | Majority vote over 5 frames, plus a minimum mean confidence |
| The same sign is added repeatedly while held | 3 s cooldown that extends while the sign is still seen |
| Slow model (3–10 s per frame on a CPU) builds a backlog | One frame in flight on the client; the server keeps only the latest frame |
| No licensed ASL videos available | Media infrastructure with source and licence per file; schematic animations clearly labelled; honest "missing assets" statistics |
| Words outside the vocabulary | Fingerspelling fallback |
| Duplicate inserts under concurrent requests | `ON CONFLICT DO NOTHING` upserts, with a regression test |
| Changing the database schema without losing version 1 data | Alembic migration with a data step, plus upgrade, downgrade and sync tests |
| A UI crash after new results or deleted media | Fixed the state logic (clamping, values derived during render) and added an app-wide error boundary |
| MediaPipe 1.x dropped the legacy Holistic API | The extractor supports both the legacy API and the Tasks API |

## 9. Limitations and future improvements

See PROJECT_DOCUMENTATION.md, sections 15–16. In short:
- recognition is an MVP limited to 15 signs and not evaluated on real users;
- there are no real videos;
- the animations are schematic;
- the gloss is not ASL grammar;
- Docker and PostgreSQL were not run on the development machine.

Next steps:
- expert-verified videos;
- training and evaluating the keypoint model on more signs and signers;
- browser-side keypoint extraction;
- ASL grammar;
- text-to-speech;
- a mobile app.
