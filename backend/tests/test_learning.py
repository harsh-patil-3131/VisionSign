"""FR2 roadmap/lesson states, FR6 dictionary, FR5 gamification and the weekly leaderboard."""
from datetime import date, timedelta

from app.db.session import SessionLocal
from app.models import Sign, UserStats
from app.services import gamification, learning_service
from tests.conftest import auth_headers, register


def complete_lessons(user_id: int, n: int):
    with SessionLocal() as db:
        lessons = learning_service.ordered_lessons(learning_service.load_units(db))[:n]
        for lesson in lessons:
            sign = lesson.signs[0]
            learning_service.record_lesson_attempt(db, user_id, sign, predicted_label=sign.label, confidence=0.9, votes=3, provider="test")


def test_roadmap_has_3_units_15_lessons_with_initial_states(client, user):
    units = client.get("/api/units", headers=user["headers"]).json()
    assert [u["title"] for u in units] == ["Basic Signs", "Daily Signs", "Essential Vocabulary"]
    lessons = [lesson for u in units for lesson in u["lessons"]]
    assert len(lessons) == 15
    assert lessons[0]["state"] == "available" and lessons[0]["sign_labels"] == ["HELLO"]
    assert all(lesson["state"] == "locked" for lesson in lessons[1:])
    assert units[1]["state"] == "locked"


def test_locked_lesson_is_forbidden(client, user):
    units = client.get("/api/units", headers=user["headers"]).json()
    second = units[0]["lessons"][1]["id"]
    r = client.get(f"/api/lessons/{second}", headers=user["headers"])
    assert r.status_code == 403 and r.json()["error"] == "lesson_locked"
    assert client.post(f"/api/lessons/{second}/start", headers=user["headers"]).status_code == 403
    assert client.get("/api/lessons/9999", headers=user["headers"]).status_code == 404


def test_start_then_complete_lesson_unlocks_next_and_awards_xp(client, user):
    uid = user["data"]["user"]["id"]
    first = client.get("/api/units", headers=user["headers"]).json()[0]["lessons"][0]["id"]
    r = client.post(f"/api/lessons/{first}/start", headers=user["headers"])
    assert r.json()["state"] == "in_progress" and r.json()["signs"][0]["label"] == "HELLO"
    complete_lessons(uid, 1)
    lessons = client.get("/api/units", headers=user["headers"]).json()[0]["lessons"]
    assert lessons[0]["state"] == "completed" and lessons[1]["state"] == "available"
    stats = client.get("/api/progress/stats", headers=user["headers"]).json()
    # 10 XP for the sign + quest "Complete 1 lesson" (+20)
    assert stats["stats"]["total_xp"] == 30 and stats["stats"]["current_streak"] == 1
    assert stats["stats"]["lessons_completed"] == 1 and stats["practice"]["accuracy_percent"] == 100


def test_incorrect_attempt_is_recorded_without_xp(client, user):
    uid = user["data"]["user"]["id"]
    with SessionLocal() as db:
        sign = db.query(Sign).filter_by(label="HELLO").one()
        out = learning_service.record_lesson_attempt(db, uid, sign, predicted_label="NO", confidence=0.7, votes=3, provider="test")
    assert out.correct is False and out.rewards.xp_awarded == 0
    attempts = client.get("/api/practice/attempts", headers=user["headers"]).json()
    assert attempts[0]["predicted_label"] == "NO" and attempts[0]["is_correct"] is False


def test_repeat_practice_xp_limited_once_per_day(client, user):
    uid = user["data"]["user"]["id"]
    complete_lessons(uid, 1)
    with SessionLocal() as db:
        sign = db.query(Sign).filter_by(label="HELLO").one()
        out = learning_service.record_lesson_attempt(db, uid, sign, predicted_label="HELLO", confidence=0.9, votes=3, provider="test")
    assert out.correct and out.rewards.xp_awarded == 0


def test_dictionary_search_and_detail(client, user):
    all_signs = client.get("/api/signs", headers=user["headers"]).json()
    assert len(all_signs) == 15
    hits = client.get("/api/signs", params={"q": "thank"}, headers=user["headers"]).json()
    assert [s["label"] for s in hits] == ["THANK YOU"]
    unit3 = client.get("/api/signs", params={"unit_id": all_signs[-1]["unit_id"]}, headers=user["headers"]).json()
    assert {s["label"] for s in unit3} == {"FOOD", "WATER", "HOME", "SCHOOL", "FRIEND"}
    detail = client.get(f"/api/signs/{hits[0]['id']}", headers=user["headers"]).json()
    assert detail["how_to"] and detail["unit_title"] == "Basic Signs"
    assert client.get("/api/signs/999", headers=user["headers"]).status_code == 404


def test_streak_increments_resets_and_rewards():
    stats = UserStats(user_id=1, total_xp=0, level=1, current_streak=2, longest_streak=2, last_active_date=date.today() - timedelta(days=1))

    class FakeDB:
        def add(self, _):
            pass

    s = gamification.RewardSummary()
    gamification.touch_streak(stats, s, FakeDB(), today=date.today())
    assert stats.current_streak == 3 and s.streak_bonus == 20 and stats.total_xp == 20
    s2 = gamification.RewardSummary()
    gamification.touch_streak(stats, s2, FakeDB(), today=date.today())  # same day: unchanged
    assert stats.current_streak == 3 and not s2.streak_increased
    stats.last_active_date = date.today() - timedelta(days=3)
    assert gamification.effective_streak(stats, date.today()) == 0
    gamification.touch_streak(stats, gamification.RewardSummary(), FakeDB(), today=date.today())
    assert stats.current_streak == 1 and stats.longest_streak == 3
    assert gamification.level_for_xp(0) == 1 and gamification.level_for_xp(250) == 3


def test_daily_quests_progress_and_complete(client, user):
    uid = user["data"]["user"]["id"]
    quests = client.get("/api/quests/today", headers=user["headers"]).json()
    assert {q["quest_type"] for q in quests} == {"practice_signs", "complete_lesson", "earn_xp"}
    complete_lessons(uid, 3)
    quests = {q["quest_type"]: q for q in client.get("/api/quests/today", headers=user["headers"]).json()}
    assert quests["complete_lesson"]["completed"] and quests["earn_xp"]["completed"]
    assert quests["practice_signs"]["progress"] == 3 and not quests["practice_signs"]["completed"]


def test_weekly_leaderboard_orders_by_weekly_xp_with_ties(client):
    a = register(client, "anna")
    b = register(client, "ben")
    c = register(client, "cara")
    register(client, "dan")  # no XP this week -> not listed
    complete_lessons(a["user"]["id"], 3)
    complete_lessons(b["user"]["id"], 1)
    complete_lessons(c["user"]["id"], 1)
    board = client.get("/api/leaderboard/weekly", headers=auth_headers(c["tokens"])).json()
    names = [e["username"] for e in board["entries"]]
    assert names == ["anna", "ben", "cara"]
    assert [e["rank"] for e in board["entries"]] == [1, 2, 2]
    assert board["me"]["username"] == "cara" and board["me"]["is_current_user"]
    dan = client.post("/api/auth/login", json={"identifier": "dan", "password": "Password123"}).json()
    me = client.get("/api/leaderboard/weekly", headers=auth_headers(dan["tokens"])).json()["me"]
    assert me["weekly_xp"] == 0 and me["rank"] == 0


def test_home_summary(client, user):
    complete_lessons(user["data"]["user"]["id"], 2)
    s = client.get("/api/progress/summary", headers=user["headers"]).json()
    cl = s["continue_learning"]
    assert cl["unit_title"] == "Unit 1: Basic Signs" and cl["unit_progress_percent"] == 40
    assert cl["next_lesson_title"] == "Yes"
    assert s["stats"]["weekly_rank"] == 1 and s["stats"]["current_streak"] == 1


def test_health_endpoint(client, ollama_up):
    h = client.get("/health").json()
    assert h["database"]["status"] == "ok" and h["vision"]["provider"] == "mock"
    assert h["text_model"]["status"] == "ok"


def test_health_reports_ollama_down(client):
    h = client.get("/health").json()
    assert h["text_model"]["status"] == "down" and h["status"] == "degraded"


def test_unknown_route_and_method_errors_are_json(client):
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404 and r.json()["error"] == "not_found"


def test_concurrent_creation_of_quests_and_progress_is_race_safe(client, user):
    """Two simultaneous requests (e.g. React StrictMode) must not violate unique constraints."""
    from app.db.upsert import insert_ignore
    from app.models import DailyQuest, UserProgress

    uid = user["data"]["user"]["id"]
    with SessionLocal() as db1, SessionLocal() as db2:
        gamification.ensure_daily_quests(db1, uid)
        db1.commit()
        # second "request" that had not seen the rows yet tries to insert the same quests
        rows = [{"user_id": uid, "quest_date": gamification.local_today(), "quest_type": t, "title": d[0], "target": d[1], "xp_reward": d[2], "progress": 0, "completed": False} for t, d in gamification.QUEST_DEFINITIONS.items()]
        insert_ignore(db2, DailyQuest, rows)
        db2.commit()
        assert db2.query(DailyQuest).filter_by(user_id=uid).count() == 3
    first = client.get("/api/units", headers=user["headers"]).json()[0]["lessons"][0]["id"]
    assert client.post(f"/api/lessons/{first}/start", headers=user["headers"]).status_code == 200
    assert client.post(f"/api/lessons/{first}/start", headers=user["headers"]).status_code == 200
    with SessionLocal() as db:
        assert db.query(UserProgress).filter_by(user_id=uid).count() == 1
