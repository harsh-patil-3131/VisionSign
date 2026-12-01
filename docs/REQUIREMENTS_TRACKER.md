# VisionSign: requirements tracker

Status key:
- ✅ **Done and verified**: covered by automated tests and/or exercised in the browser.
- 🟡 **Implemented, not verified here**: the needed tool or data isn't available in this environment.
- ⬜ **Out of scope**: future work in the report.

## Functional requirements

| ID | Requirement (report §3.5.1) | Status | Where |
|---|---|---|---|
| FR1 | Register and log in with JWT; refresh tokens stored in DB; password reset; email verification (§3.4) | ✅ | `services/auth_service.py`, `api/routes/auth.py`, `pages/AuthPages.tsx`, `tests/test_auth.py` |
| FR2 | Learning plan: 3 units, 15 lessons, 15 signs; 4 lesson states; sequential unlocking | ✅ | `seed/content.py`, `services/learning_service.py`, `pages/LearnPage.tsx`, `LessonPage.tsx` |
| FR3 | Webcam signing assessment with feedback; each attempt stored (class, confidence, correctness) | ✅ (mock provider) | `ws/practice.py`, `components/PracticeChecker.tsx` |
| FR4 | On-screen sign-to-text with the Ollama MVP | ✅ pipeline / 🟡 real Ollama | `ws/translate.py`, `vision/ollama_provider.py`, `pipeline/sentence.py`, `pages/TranslatePage.tsx` |
| FR5 | XP, streaks (+ streak rewards), levels, daily quests, weekly leaderboard | ✅ | `services/gamification.py`, `services/progress_service.py`, Home / Leaderboard / Profile pages |
| FR6 | Sign dictionary with search | ✅ | `/api/signs`, `pages/DictionaryPages.tsx` |
| FR7 | LSTM / CNN model integration | ✅ on synthetic data / 🟡 real camera and data | `vision/sign_language_model.py`, `vision/lstm_provider.py`, `vision/keypoints.py`, `ml/` |
| FR8 | Evaluation: accuracy, precision, recall, F1, confusion matrix | ✅ | `pipeline/metrics.py`, `scripts/evaluate.py`, `ml/train_lstm.py` |
| §3.1/§3.4 | Sign tests; report of evaluated / not-evaluated signs sorted by votes, then confidence; most recent and highest score | ✅ | `services/test_service.py`, `pages/TestPages.tsx` |
| §3.4 | `/health` shows DB and ML service status (e.g. Ollama down) | ✅ | `main.py` |
| §3.4 | Three WebSockets: `/ws/asl`, `/ws/translate`, `/ws/practice` | ✅ | `ws/` |
| §4.5 | Replaceable `SignRecognitionProvider` with `predict()` and `health_check()`; selected in `app/vision/__init__.py` | ✅ | `vision/` |
| §4.5 | `SignLanguageModel.predict` / `predict_top_k`; float32 (30, 1662) check; ONNX or mock fallback | ✅ | `vision/sign_language_model.py` |
| §4.5.1 | Smoother N=5, k=3, τ=0.60; 3 s cooldown; auto-translate at L=4 | ✅ | `pipeline/`, `tests/test_pipeline.py`, `tests/test_websockets.py` |
| Table 4.2 | Pages: Home, Learn, Lesson, Translate, Dictionary, Profile, Leaderboard | ✅ | `frontend/src/pages/` |

## VisionSign 2.0 features

| Feature | Status | Where |
|---|---|---|
| Vocabulary (123 entries) with categories (11) | ✅ | `models/content.py`, `seed/data/vocabulary.csv`, `services/vocabulary_service.py` |
| Search (relevance-ranked, aliases), filters, pagination | ✅ | `GET /api/vocabulary`, `pages/DictionaryPages.tsx` |
| Category pages, sign detail pages | ✅ | `/dictionary/category/:slug`, `/dictionary/:id` |
| Vocabulary import (CSV/JSON, dry run, all-or-nothing, row errors) | ✅ | `POST /api/admin/vocabulary/import`, `scripts/import_vocabulary.py`, Admin → Import |
| Text-to-sign translator (phrases, stemming, skip list) | ✅ | `services/translation_service.py`, `pages/TextToSignPage.tsx` |
| Fingerspelling A–Z (26 letters with handshape descriptions) | ✅ | `LETTER-A`…`LETTER-Z`, `GET /api/fingerspell`, `FingerspellPlayer` |
| Animation player (visionsign-anim/1, canvas) | ✅ | `components/AnimationPlayer.tsx`, `vision/animation.py` |
| Video / image playback with lazy loading and range requests | ✅ (tested with a browser-generated WebM; no real sign videos included) | `components/SignMedia.tsx`, `/media` |
| Sign-to-text (camera) | ✅ pipeline (mock) / 🟡 real Ollama | unchanged from v1, history added |
| Communication Mode (two-way transcript) | ✅ (mock camera) | `pages/CommunicationPage.tsx` |
| Voice input (Web Speech API) | 🟡 implemented; not testable in the automated browser (no microphone) | `hooks/useSpeechInput.ts` |
| Quick phrases (defaults + personal) | ✅ | `/api/phrases` |
| Favourites | ✅ | `/api/favorites`, `pages/CommunicationHistoryPages.tsx` |
| Translation history (both directions) | ✅ | `/api/history` |
| Admin dashboard (stats, missing assets, vocabulary, uploads, import, users) | ✅ | `api/routes/admin.py`, `pages/admin/AdminPages.tsx` |
| Role-based authorisation (learner / admin) | ✅ | `core/deps.py` (`get_admin_user`), `AdminRoute` |
| Asset licensing (source + licence required per file) | ✅ | `asset_service.py` |
| Real sign videos / images | ⬜ not included (0) | needs licensed or own recordings |
| Expert-verified vocabulary | ⬜ 0 verified | needs review by a knowledgeable signer |

## Non-functional requirements

| Requirement | Status | Notes |
|---|---|---|
| Security: bcrypt, JWT, hashed and rotated refresh tokens, validation, no stack traces | ✅ | tests in `test_auth.py`; error handlers in `core/errors.py` |
| Usability: simple, responsive UI | ✅ | checked at 1280 px, 768 px and 375 px widths |
| Documentation: Swagger | ✅ | `/docs` |
| Portability: Docker | 🟡 | Dockerfiles and compose written; Docker isn't installed here, so not built |
| Quality: automated tests | ✅ | 148 pytest tests, all passing (the report cites 39) |
| Performance: pagination, indexes, gzip, lazy loading, code splitting | ✅ | measured API medians under 10 ms locally (see FINAL_REPORT.md) |
| Runs without a GPU | ✅ | CPU onnxruntime; mock / Ollama on CPU |
| Honesty: only confident predictions are accepted; provider shown in UI | ✅ | smoother threshold; "Ollama Vision Mode" / "Mock Mode" banners; fallback translations labelled |
| PostgreSQL in production | 🟡 | migration SQL compiled for PostgreSQL; no live server tested |

## Decisions taken (approved defaults)

1. Learner is the only role; there is no admin.
2. The content is 3 units × 5 lessons × 1 sign (Table 4.4).
3. One correct check completes a lesson and awards +10 XP. Later re-practice earns XP at most once per lesson per day.
4. Level = XP ÷ 100 + 1.
5. Streak rewards: +20 XP at 3 days, +50 at 7 days, +200 at 30 days.
6. Daily quests: Practice 5 signs (+15), Complete 1 lesson (+20), Earn 30 XP (+10). Quest bonus XP doesn't count toward the "Earn 30 XP" quest.
7. The dictionary has written instructions only, with no media.
8. Stage 2 runs on the mock model until a trained `sign_lstm.onnx` is supplied.
9. Development and testing use the mock provider, because Ollama isn't installed here.
10. MediaPipe is optional; MediaPipe 1.x needs `holistic_landmarker.task`.
11. Development uses SQLite; Docker and PostgreSQL configuration is included.
12. Without SMTP, emails are written to the server log.

Additional tables beyond Figure 4.1: `xp_events`, `daily_quests`, `test_sessions` and `auth_tokens`. The features need them.

## Out of scope (report Chapter 7, future work)

⬜ Text to speech · ⬜ Android app · ⬜ Redis cache / sharding · ⬜ Transformer models · ⬜ ASL grammar · ⬜ Fingerspelling · ⬜ In-browser keypoint extraction
