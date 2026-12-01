# VisionSign 2.0: Final Quality Check Report

Date: 29 November 2026. Machine: the development laptop (Windows 11, Python 3.13.2, Node 22.16; no GPU, Docker, PostgreSQL or Ollama installed).

Every value below was measured or produced by a command; nothing is estimated.
- Content statistics come from `python -m scripts.project_stats`.
- Test results come from `python -m pytest`.

## 1. Final statistics

| Item | Value |
|---|---|
| Total vocabulary entries | **123** (90 words, 7 phrases, 26 letters) |
| Categories | **11** (Greetings 12, People & Family 13, Food & Drink 10, Places 7, Feelings 11, Questions 6, Time 9, Actions 17, Responses 8, Health & Emergency 4, Alphabet 26) |
| Verified signs (reviewed by an admin) | **0** |
| Signs with written instructions | **41** (15 lesson signs + 26 letters) |
| Signs with videos | **0** |
| Signs with animations | **15** (schematic, project-authored, not expert-verified) |
| Signs with images | **0** |
| Recognition-supported signs (camera) | **15** (the lesson signs) |
| Fingerspelling-supported entries | **26** (A–Z) |
| Entries with no media asset at all | **108** |
| Entries missing a video / animation / image | **123 / 108 / 123** |
| Automated tests executed | **148** |
| Tests passed | **148** |
| Tests failed | **0** |
| Clean-install verification (packaged copy → install → migrate → seed → tests → server start) | passed (148/148) |

## 2. Features

**Completed and verified** (by automated tests and/or in the browser):

1. Registration, login, logout, token refresh, email verification, password reset, change password.
2. Role-based authorisation (learner / admin), in both the API and the UI.
3. Learning roadmap (3 units, 15 lessons) with lesson states and webcam practice check.
4. XP, levels, streaks with rewards, daily quests, weekly leaderboard, profile statistics.
5. Sign tests with reports.
6. Sign-to-Text over WebSockets: smoothing, sequence, sentence (mock provider; rule-based sentence fallback).
7. Dictionary: 11 categories, relevance search with aliases, 6 filters, pagination, category pages, sign detail.
8. Text-to-Sign translator: phrases, stemming, skipped words, fingerspelling, unsupported tokens, sequence player.
9. Animation player (canvas) and fingerspelling player.
10. Video playback, tested with a WebM generated in the browser, then deleted. Byte-range requests and caching are verified.
11. Communication Mode: both directions in one transcript, large-text mode.
12. Quick phrases: defaults plus personal ones.
13. Favourites and translation history (both directions; filter, search, delete, clear; private per user).
14. Admin dashboard: real statistics, missing assets, vocabulary create / edit / verify / delete, media upload and delete with licence, CSV/JSON import with dry run and row errors, user role and activation.
15. Database migrations: fresh install, v1 → 2.0 upgrade keeping data, downgrade, model/migration sync.
16. Evaluation tooling (FR8) and the Stage 2 training → ONNX pipeline (on synthetic data).
17. Responsive layout at 375 px, 768 px and 1280 px.
18. Swagger documentation at `/docs`.

**Implemented, but not verified in this environment:**

- Voice input (Web Speech API): the automated browser has no microphone. It needs a manual check in Chrome or Edge.
- Real Ollama recognition and sentence generation: Ollama was not installed.
- The LSTM provider with a real trained model and live MediaPipe extraction: no trained model or dataset, and no MediaPipe model file.
- Docker / docker-compose and a live PostgreSQL server: not installed. The PostgreSQL migration SQL was compiled offline.

**Not done (content, not code):**

- Real sign videos and images (0).
- Expert verification of the vocabulary (0 verified).
- Formal accuracy evaluation of camera recognition on real signers.

## 3. Test results by area

| Area | File | Tests | Result |
|---|---|---|---|
| Authentication | test_auth.py | 11 | passed |
| Learning, gamification, leaderboard, health, race safety | test_learning.py | 14 | passed |
| Smoothing and no-repetition | test_pipeline.py | 13 | passed |
| Recognition parsing, Stage 2 model, metrics | test_vision.py | 20 | passed |
| WebSockets (translation, practice, tests) | test_websockets.py | 10 | passed |
| Vocabulary, search, filters, text-to-sign, fingerspelling, favourites, history, phrases, media, recogniser scope | test_vocabulary.py | 24 | passed |
| Admin and authorisation, import, assets, users | test_admin.py | 29 | passed |
| Migrations and animation format | test_migrations.py | 27 | passed |
| **Total** | | **148** | **148 passed, 0 failed** |

## 4. Performance (measured locally)

Each endpoint was called 30 times against the running backend (SQLite, 123 vocabulary entries), with gzip enabled.

| Endpoint | Median | 95th percentile |
|---|---|---|
| GET /api/vocabulary (page of 24) | 4.1 ms | 4.8 ms |
| GET /api/vocabulary?q=hel | 4.3 ms | 5.0 ms |
| GET /api/vocabulary (animation + category filters) | 4.2 ms | 5.7 ms |
| GET /api/vocabulary?page_size=100 | 6.7 ms | 7.7 ms |
| GET /api/vocabulary/{id} | 3.4 ms | 3.8 ms |
| POST /api/translate/text-to-sign (7 words) | 6.9 ms | 8.0 ms |
| GET /api/admin/stats | 6.9 ms | 7.6 ms |
| GET /media/<animation>.json | 5.2 ms | 6.3 ms |

These are single-user local timings, not a load test.

**Frontend bundle:**
- the main JavaScript bundle is **211 kB (68 kB gzipped)**;
- the admin pages (23 kB) and every other page are separate chunks, loaded on demand.

**Optimisations applied:**
- server-side pagination, with page size capped at 100;
- `selectinload` for assets and categories (no N+1 queries);
- indexes on `(category_id, kind)`, `(sign_id, kind)` and `(user_id, created_at)`;
- `EXISTS` sub-queries for media filters;
- gzip for API responses;
- one-week immutable caching of media, with byte-range support for videos;
- videos use `preload="metadata"`, images load lazily, and animation JSON is cached in memory;
- route-level code splitting;
- webcam: one frame in flight, 2–5 FPS, JPEG at most 480 px wide (the server keeps only the latest frame and resizes to 512 px for the VLM);
- inference on the CPU (no GPU required).

## 5. Bugs found and fixed during this quality check

| Bug | Cause | Fix |
|---|---|---|
| Text-to-sign page went blank after a second, shorter translation | The player's position pointed past the new result for one render | Position clamped; player remounted per result; app-wide error boundary added |
| Admin sign page crashed after deleting a video | The selected media tab pointed at a deleted asset | Tab derived during render from the available media |
| New uploads not shown in the media preview | The tab was chosen only once, on first render | Best available media chosen automatically |
| Upload "source" field ignored in the admin sign editor | Two inputs shared the HTML id `source` | Unique ids; upload errors shown inside the upload form |
| Admin import and sign pages overflowed on phones | Grid items with `min-width: auto` and an unbreakable CSV header | `min-w-0` on grid columns; wrapping code text |
| Packaged project missing `vocabulary.csv` | The copy rule excluded every folder named `data` | New `docs/tools/package_project.py` skips only the runtime data folders and checks for the file |
| `pip install` failed in a deeply nested folder | Windows 260-character path limit with onnxruntime's long file names | Documented: install in a short folder such as `C:\Projects` (README, setup guide) |
| Wrong pluralisation on the admin dashboard ("1 admins") | Fixed text | Plural rules |

## 6. Is the project production-ready?

**No.** The project works reliably as a demonstrable final-year prototype, but it is not production-ready:
- it has no rate limiting or brute-force protection;
- tokens are stored in localStorage;
- it runs on a single server;
- demo credentials are present;
- the media and vocabulary have not been verified;
- the recogniser is an unevaluated MVP;
- Docker and PostgreSQL have not been run.

## 7. Update: live keypoint recognition (29 November 2026)

**What changed:**
- **Browser:** MediaPipe Tasks for Web (`@mediapipe/tasks-vision` 1.2.3: HandLandmarker with 2 hands, plus PoseLandmarker lite) tracks the signer on the Translate, Lesson/Test practice and Communication pages.
- **Overlay:** it draws the hand skeleton over the camera, with coloured finger bones and dotted joints.
- **Data sent:** only the coordinates go to the server, about 2 KB per frame.
- **Server:** `/ws/asl` and `/ws/practice` accept `keypoints` messages. The LSTM predicts on a sliding 30-frame window on every 2nd frame, then a 7-of-10 majority vote smooths the result. Sentences still come from Ollama `llama3.2`.
- **Training data:** a new admin page records it in the browser, with the same tracking and frame rate as live use.
- **Bug fixed:** the Translate and Communication pages re-sent their `config` message on every render.

**Automated tests:** 166 (148 existing + 18 new in `tests/test_keypoints.py`), all passing.

**Measured on the development laptop** (Chrome-based app browser pane, hidden while testing, synthetic 640×480 camera stream with no hands in view):

| Measurement | Value |
|---|---|
| Model load (hand + pose, from Google's CDN, GPU delegate) | 1.97 s |
| First detection (GPU warm-up) | 679 ms |
| Hand + pose detection per frame, steady state (20 frames) | median 28.1 ms, 90th percentile 34 ms |
| Keypoint frames sent in about 10 s on the Translate page | 182 (about 18–22 FPS; the hidden pane throttles animation frames) |
| Server predictions returned in the same period | 91 (one per 2 frames), all "no sign" (no hands in the stream) |

**Not verified:**
- Detection of a real person's hands: the test browser had no real camera in use.
- Recognition accuracy: no model has been trained yet, because that needs recorded sign data.
- Timing with hands in view, where the hand-landmark stage also runs.
