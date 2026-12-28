import csv
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

import security
import seed
import services
from database import SessionLocal
from main import app
from models import LiveSession, Player, SessionParticipant, Submission


@pytest.fixture(scope="module")
def teacher():
    with TestClient(app) as client:
        login = client.post("/api/auth/login", json={"email": "host@demo.io", "password": "demo1234"})
        assert login.status_code == 200
        assert "httponly" in login.headers["set-cookie"].lower()
        yield client


def new_player():
    client = TestClient(app)
    response = client.post("/api/player/new")
    assert response.status_code == 201
    return client, response.json()["pin"]


def launch(teacher, category="education", mode="anonymous"):
    title = (seed.LONDON if category == "education" else seed.CRISIS)["title"]
    mission = next(m for m in teacher.get("/api/missions", params={"category": category}).json() if m["is_template"] and m["title"] == title)
    session = teacher.post("/api/sessions", json={"mission_id": mission["id"], "identity_mode": mode})
    assert session.status_code == 201, session.text
    return session.json()


def join(teacher, name, category="education", mode="anonymous"):
    session = launch(teacher, category, mode)
    client, pin = new_player()
    reply = client.post("/api/join", json={"code": session["session_code"], "display_name": name})
    assert reply.status_code == 200, reply.text
    return session, client, reply.json()["participant_id"], pin


def join_mission(teacher, spec, name):
    mission = next(m for m in teacher.get("/api/missions").json() if m["is_template"] and m["title"] == spec["title"])
    session = teacher.post("/api/sessions", json={"mission_id": mission["id"], "identity_mode": "anonymous"}).json()
    client, pin = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"], "display_name": name}).json()["participant_id"]
    return session, client, pid, pin


def chest_code(state):
    return seed.DOSSIERS[state["room"]["title"]]["chest"]["code"]


def open_chest(client, pid):
    state = client.get(f"/api/play/{pid}").json()
    reply = client.post(f"/api/play/{pid}/chest", json={"room_index": state["room_index"], "code": chest_code(state)})
    assert reply.json() == {"open": True}, reply.text


def play_room(client, pid, category="education", spec=None):
    open_chest(client, pid)
    state = client.get(f"/api/play/{pid}").json()
    mission_spec = spec or (seed.LONDON if category == "education" else seed.CRISIS)
    questions_spec = mission_spec["rooms"][state["room_index"]]["questions"]
    for question, source in zip(state["room"]["questions"], questions_spec):
        answer = source["rubric_json"]["ideal_answer"] if question["q_type"] == "free_text" else source["correct_option_id"]
        reply = client.post(f"/api/play/{pid}/answer", json={"question_id": question["id"], "answer": answer})
        assert reply.status_code == 200, reply.text
    return client.post(f"/api/play/{pid}/advance", json={"room_index": state["room_index"]}).json()


def test_full_game_keeps_progress_and_builds_report(teacher):
    session = launch(teacher)
    client, pin = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"].lower(), "display_name": "Battery"}).json()["participant_id"]

    state = client.get(f"/api/play/{pid}").json()
    first = state["room"]["questions"][0]
    assert "correct_option_id" not in str(state) and "rubric" not in str(state)
    client.post(f"/api/play/{pid}/answer", json={"question_id": first["id"], "answer": "A"})
    again = client.post(f"/api/play/{pid}/answer", json={"question_id": first["id"], "answer": "B"}).json()
    assert again["submission"]["answer"] == "A"  # one attempt only
    assert client.post(f"/api/play/{pid}/advance", json={"room_index": 0}).status_code == 409
    assert client.get(f"/api/play/{pid}/report").status_code == 409

    # another device, same PIN: same room, same saved answer
    other = TestClient(app)
    assert other.post("/api/player/login", json={"pin": pin}).status_code == 200
    assert other.post("/api/join", json={"code": session["session_code"], "display_name": "Other"}).json()["participant_id"] == pid
    assert other.get(f"/api/play/{pid}").json()["room"]["questions"][0]["submission"]["answer"] == "A"

    for _ in range(3):
        state = play_room(other, pid)
    assert state["completed"]
    report = other.get(f"/api/play/{pid}/report").json()
    assert report["score"] == 110 and report["max_score"] == 120 and report["rank_badge"] == "Master Communicator"
    live = teacher.get(f"/api/sessions/{session['id']}/live").json()
    assert live["participants"][0]["completed"] and live["heatmap"][0]["error_percent"] == 100


def test_double_advance_does_not_skip_a_room(teacher):
    session = launch(teacher)
    client, _ = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"], "display_name": "Double"}).json()["participant_id"]
    assert play_room(client, pid)["room_index"] == 1
    assert client.post(f"/api/play/{pid}/advance", json={"room_index": 0}).json()["room_index"] == 1


def test_edge_cases(teacher):
    session = launch(teacher, mode="identified")
    client, pin = new_player()
    wrong_pin = "0000" if pin != "0000" else "0001"
    assert TestClient(app).post("/api/player/login", json={"pin": wrong_pin}).status_code == 404
    assert TestClient(app).post("/api/player/login", json={"pin": "12"}).status_code == 422
    assert client.get("/api/room-code/ZZZZZZ").status_code == 404
    assert client.post("/api/join", json={"code": "ZZZZZZ", "display_name": "x"}).status_code == 404
    assert TestClient(app).post("/api/join", json={"code": session["session_code"], "display_name": "Ann Lee"}).status_code == 401
    code = session["session_code"]
    assert client.post("/api/join", json={"code": code, "display_name": "Ann"}).status_code == 422
    pid = client.post("/api/join", json={"code": code, "display_name": "Ann Lee"}).json()["participant_id"]
    stranger, _ = new_player()
    assert stranger.get(f"/api/play/{pid}").status_code == 404
    assert stranger.get("/api/sessions").status_code == 401

    status = f"/api/sessions/{session['id']}/status"
    teacher.post(status, json={"status": "paused"})
    question = client.get(f"/api/play/{pid}").json()["room"]["questions"][0]
    assert client.post(f"/api/play/{pid}/answer", json={"question_id": question["id"], "answer": "B"}).status_code == 423
    teacher.post(status, json={"status": "completed"})
    assert client.post(f"/api/play/{pid}/answer", json={"question_id": question["id"], "answer": "B"}).status_code == 410
    report = client.get(f"/api/play/{pid}/report").json()
    assert not report["completed"] and report["rank_badge"] == "Explorer in Training"
    assert teacher.post(status, json={"status": "active"}).status_code == 409
    late, _ = new_player()
    assert late.post("/api/join", json={"code": code, "display_name": "Joe Fox"}).status_code == 410


def test_nickname_is_unique_in_room(teacher):
    session = launch(teacher)
    one, _ = new_player()
    two, _ = new_player()
    assert one.post("/api/join", json={"code": session["session_code"], "display_name": "Mouse"}).status_code == 200
    assert two.post("/api/join", json={"code": session["session_code"], "display_name": "mouse"}).status_code == 409


def test_longitudinal_history_joins_nicknames_and_real_name(teacher):
    player = next(p for p in teacher.get("/api/players").json() if p["pin"] == "1024")
    assert player["real_name"] == "Alex Carter" and {"Battery", "Keyboard"} <= set(player["nicknames"])
    history = teacher.get(f"/api/players/{player['id']}/history").json()
    assert len(history["runs"]) >= 3
    assert any(c["change"] and c["change"] > 0 for c in history["competencies"])


def test_authors_are_isolated_and_templates_are_read_only(teacher):
    other = TestClient(app)
    data = {"email": "hr@company.example", "password": "long-password", "full_name": "New Trainer", "role_type": "hr"}
    assert other.post("/api/auth/register", json=data).status_code == 201
    assert other.post("/api/auth/register", json=data).status_code == 409
    assert other.get("/api/players").json() == []
    assert other.get("/api/sessions").json() == []
    template = other.get("/api/missions").json()[0]
    assert other.put(f"/api/missions/{template['id']}", json={"title": "x", "category": "corporate"}).status_code == 403
    copy = other.post(f"/api/missions/{template['id']}/duplicate").json()["id"]
    room = other.get(f"/api/missions/{copy}").json()["rooms"][0]["id"]
    question = {"q_type": "true_false", "prompt_text": "Test?", "points": 5, "correct_option_id": "A"}
    assert other.post(f"/api/rooms/{room}/questions", json=question).status_code == 201
    assert other.delete(f"/api/missions/{copy}").status_code == 204
    assert teacher.get(f"/api/sessions/{launch(teacher)['id']}/live").status_code == 200
    assert other.get("/api/sessions/1/live").status_code == 404


def test_played_missions_are_locked(teacher):
    mission = next(m for m in teacher.get("/api/missions").json() if m["session_count"])
    reply = teacher.put(f"/api/missions/{mission['id']}", json={"title": "Another title", "category": "education"})
    assert reply.status_code == 409
    assert teacher.delete(f"/api/missions/{mission['id']}").status_code == 409


def test_registration_can_be_closed(teacher, monkeypatch):
    import config

    monkeypatch.setattr(config, "ALLOW_REGISTRATION", False)
    data = {"email": "pupil@school.example", "password": "long-password", "full_name": "Curious Pupil", "role_type": "teacher"}
    assert TestClient(app).post("/api/auth/register", json=data).status_code == 403


def test_emptied_mission_does_not_crash_player(teacher):
    mission = next(m for m in teacher.get("/api/missions").json() if m["is_template"])
    copy = teacher.post(f"/api/missions/{mission['id']}/duplicate").json()["id"]
    session = teacher.post("/api/sessions", json={"mission_id": copy, "identity_mode": "anonymous"}).json()
    client, _ = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"], "display_name": "Empty"}).json()["participant_id"]
    teacher.post(f"/api/sessions/{session['id']}/status", json={"status": "completed"})
    for room in teacher.get(f"/api/missions/{copy}").json()["rooms"]:
        assert teacher.delete(f"/api/rooms/{room['id']}").status_code == 204
    assert client.get(f"/api/play/{pid}").status_code == 410
    assert client.get(f"/api/play/{pid}/report").status_code == 200


def test_cross_origin_writes_are_rejected(teacher):
    assert teacher.post("/api/auth/logout", headers={"Origin": "http://evil.example"}).status_code == 403


def test_qr_card_and_pages(teacher):
    client, pin = new_player()
    card = client.get("/api/player/card.png")
    assert card.content.startswith(b"\x89PNG") and pin in card.headers["content-disposition"]
    session = launch(teacher)
    assert teacher.get(f"/api/sessions/{session['id']}/qr.png").content.startswith(b"\x89PNG")
    for path in ["/", "/join", "/host", "/dashboard", "/sessions", "/players", f"/sessions/{session['id']}", "/missions/1"]:
        assert teacher.get(path).status_code == 200, path
    assert teacher.get("/no-such-page").status_code == 404


def test_locks_open_one_at_a_time(teacher):
    session = launch(teacher)
    client, _ = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"], "display_name": "Gate"}).json()["participant_id"]
    room = client.get(f"/api/play/{pid}").json()["room"]
    first, second, third = room["questions"]
    assert not first["locked"] and second["locked"] and third["locked"]
    assert "prompt" not in second and "options" not in second  # a sealed gate's task never leaves the server
    assert len(room["clues"]) == 3 and len(room["hints"]) == 2
    skip = client.post(f"/api/play/{pid}/answer", json={"question_id": second["id"], "answer": "A"})
    assert skip.status_code == 409
    client.post(f"/api/play/{pid}/answer", json={"question_id": first["id"], "answer": "B"})
    after = client.get(f"/api/play/{pid}").json()["room"]["questions"]
    assert not after[1]["locked"] and after[1]["prompt"] and after[2]["locked"]


def test_report_speaks_to_the_reader(teacher):
    session = launch(teacher)
    client, _ = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"], "display_name": "Spam"}).json()["participant_id"]
    open_chest(client, pid)
    questions = client.get(f"/api/play/{pid}").json()["room"]["questions"]
    for question, answer in zip(questions, ["B", "B", "hhhjh"]):
        reply = client.post(f"/api/play/{pid}/answer", json={"question_id": question["id"], "answer": answer})
        assert reply.status_code == 200, reply.text
    own = reply.json()["submission"]["feedback"]
    assert own["human_readable_feedback"].startswith("Incomplete response")
    assert own["structure_check"]["checks"][0]["detail"] == "You wrote 1 word."
    assert own["structure_check"]["checks"][0]["label"] == "At least 20 words"

    teacher.post(f"/api/sessions/{session['id']}/status", json={"status": "completed"})
    mine = client.get(f"/api/play/{pid}/report").json()
    theirs = teacher.get(f"/api/participants/{pid}/report").json()
    assert mine["is_author_view"] is False and theirs["is_author_view"] is True
    text = theirs["rooms"][0]["questions"][2]["submission"]["feedback"]
    assert text["structure_check"]["checks"][0]["detail"] == "The player wrote 1 word."
    assert text["human_readable_feedback"].startswith("Incomplete response")
    assert "You " not in str(text["human_readable_feedback"])


def test_author_edits_clues_and_hint(teacher):
    mission = next(m for m in teacher.get("/api/missions", params={"category": "corporate"}).json() if m["is_template"])
    copy = teacher.post(f"/api/missions/{mission['id']}/duplicate").json()["id"]
    rooms = teacher.get(f"/api/missions/{copy}").json()["rooms"]
    assert len(rooms[0]["clues"]) == 3 and rooms[0]["clues"][0]["reveal_text"] and rooms[0]["hint_text"]

    room = {"title": "New room", "narrative_story": "", "passing_score_percent": 50}
    clue = {"kind": "email", "title": "Email", "body": "From: someone", "reveal_text": "From: x@y.example"}
    url = f"/api/rooms/{rooms[0]['id']}"
    assert teacher.put(url, json={**room, "clues": [clue] * 4}).status_code == 422
    assert teacher.put(url, json={**room, "clues": [{**clue, "kind": "script"}]}).status_code == 422
    assert teacher.put(url, json={**room, "clues": [clue], "hint_text": "Look closely."}).status_code == 200
    saved = teacher.get(f"/api/missions/{copy}").json()["rooms"][0]
    assert teacher.put(url, json={**room, "clues": [{"title": "No type", "body": "text"}]}).status_code == 200
    assert teacher.get(f"/api/missions/{copy}").json()["rooms"][0]["clues"][0]["kind"] == "note"
    assert teacher.put(url, json={**room, "clues": [clue], "hint_text": "Look closely."}).status_code == 200
    saved = teacher.get(f"/api/missions/{copy}").json()["rooms"][0]
    assert saved["clues"][0]["reveal_label"] == "Inspect the details" and saved["hint_text"] == "Look closely."
    # a client that sends no evidence does not erase it
    assert teacher.put(url, json=room).status_code == 200
    assert teacher.get(f"/api/missions/{copy}").json()["rooms"][0]["clues"] == saved["clues"]


def test_older_database_gets_the_demo_host_without_losing_data(tmp_path):
    """A database from an earlier version: missing columns and no English demo account."""
    env = {**os.environ, "DATA_DIR": str(tmp_path)}
    root = Path(__file__).resolve().parent.parent

    def seed_run():
        return subprocess.run([sys.executable, "seed.py"], cwd=root, env=env, capture_output=True, text=True, check=True).stdout

    def count(table):
        with sqlite3.connect(tmp_path / "constructed.db") as db:
            return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    assert "Demo data created." in seed_run()
    submissions, missions = count("submissions"), count("missions")
    with sqlite3.connect(tmp_path / "constructed.db") as db:
        db.execute("UPDATE authors SET email = 'old-host@example.com'")
        for column in ("clues_json", "hint_text", "hint_detail", "scene_key", "chest_puzzle_json"):
            db.execute(f"ALTER TABLE rooms DROP COLUMN {column}")
        db.execute("ALTER TABLE session_participants DROP COLUMN progress_json")
        db.execute("PRAGMA user_version = 1")

    assert "Demo account and missions added." in seed_run()
    assert "nothing changed" in seed_run()
    assert count("submissions") == submissions and count("missions") == missions + len(seed.ALL_SPECS) and count("authors") == 2


def test_chest_gates_the_last_lock_and_hides_its_secrets(teacher):
    _, client, pid, pin = join(teacher, "Vault")
    state = client.get(f"/api/play/{pid}").json()
    chest = state["room"]["chest"]
    assert chest["digits"] == 4 and not chest["open"] and chest["code"] is None and chest["secret"] is None
    assert '"2312"' not in client.get(f"/api/play/{pid}").text

    first, second, third = state["room"]["questions"]
    for question, answer in ((first, "B"), (second, "B")):
        assert client.post(f"/api/play/{pid}/answer", json={"question_id": question["id"], "answer": answer}).status_code == 200
    last = client.get(f"/api/play/{pid}").json()["room"]["questions"][2]
    assert last["locked"] and last["needs_chest"] and "prompt" not in last
    early = client.post(f"/api/play/{pid}/answer", json={"question_id": third["id"], "answer": "Hello"})
    assert early.status_code == 409 and "diplomatic briefcase" in early.json()["detail"]

    url = f"/api/play/{pid}/chest"
    wrong = client.post(url, json={"room_index": 0, "code": "0000"})
    assert wrong.status_code == 200 and wrong.json() == {"open": False}
    assert client.post(url, json={"room_index": 0, "code": "abcd"}).status_code == 422
    assert client.post(url, json={"room_index": 1, "code": "315"}).status_code == 409  # no skipping rooms
    assert client.post(url, json={"room_index": 0, "code": "2312"}).json() == {"open": True}

    # another phone, same PIN: the lock stays open
    other = TestClient(app)
    other.post("/api/player/login", json={"pin": pin})
    room = other.get(f"/api/play/{pid}").json()["room"]
    assert room["chest"]["open"] and room["chest"]["secret"]["title"] == "Rebooking card"
    assert not room["questions"][2]["locked"] and room["questions"][2]["prompt"]


def test_discoveries_are_remembered(teacher):
    session, client, pid, _ = join(teacher, "Inventory")
    url = f"/api/play/{pid}/discover"
    assert client.post(url, json={"room_index": 0, "clue": 1, "action": "flipped"}).status_code == 204
    assert client.post(url, json={"room_index": 0, "clue": 0, "action": "seen"}).status_code == 204
    assert client.post(url, json={"room_index": 0, "clue": 1, "action": "seen"}).status_code == 204
    assert client.get(f"/api/play/{pid}").json()["room"]["found"] == {"seen": [0, 1], "flipped": [1], "revealed": [], "flagged": []}
    assert client.post(url, json={"room_index": 0, "clue": 3, "action": "seen"}).status_code == 422
    assert client.post(url, json={"room_index": 2, "clue": 0, "action": "seen"}).status_code == 409

    stranger, _ = new_player()
    assert stranger.post(url, json={"room_index": 0, "clue": 0, "action": "seen"}).status_code == 404
    assert stranger.post(f"/api/play/{pid}/chest/help", json={"room_index": 0}).status_code == 404
    teacher.post(f"/api/sessions/{session['id']}/status", json={"status": "paused"})
    assert client.post(f"/api/play/{pid}/chest", json={"room_index": 0, "code": "2312"}).status_code == 423
    assert client.post(f"/api/play/{pid}/chest/help", json={"room_index": 0}).status_code == 423


def test_safe_badge_only_without_revealed_codes(teacher):
    _, honest, first_pid, _ = join(teacher, "Cracker")
    _, helped, second_pid, _ = join(teacher, "Helped")
    revealed = helped.post(f"/api/play/{second_pid}/chest/help", json={"room_index": 0}).json()
    assert revealed == {"code": "2312"}
    assert helped.get(f"/api/play/{second_pid}").json()["room"]["chest"]["code"] == "2312"
    for _ in range(3):
        play_room(honest, first_pid)
        play_room(helped, second_pid)
    mine = honest.get(f"/api/play/{first_pid}/report").json()
    theirs = helped.get(f"/api/play/{second_pid}/report").json()
    assert mine["bonus_badge"] == "Safecracker" and mine["safes"] == {"total": 3, "opened": 3, "cracked": 3}
    assert theirs["bonus_badge"] == "" and theirs["safes"] == {"total": 3, "opened": 3, "cracked": 2}
    assert mine["score"] == theirs["score"]  # the lock never changes the score


def test_author_edits_the_chest(teacher):
    mission = next(m for m in teacher.get("/api/missions").json() if m["is_template"] and m["title"] == seed.LONDON["title"])
    copy = teacher.post(f"/api/missions/{mission['id']}/duplicate").json()["id"]
    rooms = teacher.get(f"/api/missions/{copy}").json()["rooms"]
    assert rooms[0]["chest"]["code"] == "2312" and rooms[0]["scene_key"] == "airport"
    url = f"/api/rooms/{rooms[0]['id']}"
    room = {"title": "Room with a safe", "narrative_story": "", "passing_score_percent": 50}
    chest = {"kind": "locker", "title": "My locker", "code": "907", "secret_title": "Slip", "secret_text": "Well done."}
    assert teacher.put(url, json={**room, "chest": {**chest, "code": "12"}}).status_code == 422
    assert teacher.put(url, json={**room, "chest": {**chest, "kind": "pod"}}).status_code == 422
    assert teacher.put(url, json={**room, "chest": chest, "hint_detail": "More specific.", "scene_key": "soc"}).status_code == 200
    saved = teacher.get(f"/api/missions/{copy}").json()["rooms"][0]
    assert saved["chest"]["code"] == "907" and saved["hint_detail"] == "More specific." and saved["scene_key"] == "soc"
    assert teacher.put(url, json=room).status_code == 200  # an older client does not erase the lock
    assert teacher.get(f"/api/missions/{copy}").json()["rooms"][0]["chest"]["code"] == "907"

    # without a lock the room is gates only
    assert teacher.put(url, json={**room, "chest": None, "clues": []}).status_code == 200
    session = teacher.post("/api/sessions", json={"mission_id": copy, "identity_mode": "anonymous"}).json()
    client, _ = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"], "display_name": "NoLock"}).json()["participant_id"]
    state = client.get(f"/api/play/{pid}").json()["room"]
    assert state["chest"] is None and not any(q.get("needs_chest") for q in state["questions"])
    assert client.post(f"/api/play/{pid}/chest", json={"room_index": 0, "code": "907"}).status_code == 404


def test_csv_export(teacher):
    session, client, pid, pin = join(teacher, "=HYPERLINK(1)")
    play_room(client, pid)
    other, _ = new_player()
    other.post("/api/join", json={"code": session["session_code"], "display_name": "Zoë Müller"})
    reply = teacher.get(f"/api/sessions/{session['id']}/export.csv")
    assert reply.status_code == 200 and reply.content.startswith(b"\xef\xbb\xbf")
    assert session["session_code"] in reply.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(reply.content.decode("utf-8-sig")), delimiter=","))
    assert rows[0][:3] == ["PIN", "Mode", "Display name"] and rows[0][3].startswith("Room 1: ")
    by_name = {row[2]: row for row in rows[1:]}
    mine = by_name["'=HYPERLINK(1)"]  # the formula is neutralised
    assert mine[0] == f'="{pin}"' and mine[1] == "Anonymous" and mine[3] == "40" and mine[4] == ""
    assert "1 of 3" in mine and by_name["Zoë Müller"][3] == ""
    assert TestClient(app).get(f"/api/sessions/{session['id']}/export.csv").status_code == 401


def test_projector_counts_without_names(teacher):
    session, client, pid, _ = join(teacher, "One")
    second, _ = new_player()
    second.post("/api/join", json={"code": session["session_code"], "display_name": "Two"})
    play_room(client, pid)
    live = teacher.get(f"/api/sessions/{session['id']}/live").json()
    assert [room["count"] for room in live["class_map"]] == [1, 1, 0] and live["escaped"] == 0
    for _ in range(2):
        play_room(client, pid)
    live = teacher.get(f"/api/sessions/{session['id']}/live").json()
    assert [room["count"] for room in live["class_map"]] == [1, 0, 0] and live["escaped"] == 1
    page = teacher.get(f"/sessions/{session['id']}/projector")
    assert page.status_code == 200 and "projector.js" in page.text
    assert TestClient(app).get(f"/sessions/{session['id']}/projector", follow_redirects=False).status_code == 303


def test_behind_a_tls_proxy(teacher, monkeypatch):
    import config

    plain = TestClient(app).post("/api/player/new")
    assert "secure" not in plain.headers["set-cookie"].lower()
    proxied = TestClient(app).post("/api/player/new", headers={"X-Forwarded-Proto": "https"})
    cookie = proxied.headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie

    monkeypatch.setattr(config, "PUBLIC_BASE_URL", "https://game.example.com")
    session = launch(teacher)
    live = teacher.get(f"/api/sessions/{session['id']}/live").json()
    assert live["join_url"] == f"https://game.example.com/join?code={session['session_code']}" and not live["warning"]


def test_games_played_before_chests_existed_show_no_chest_count(teacher):
    """History must not show "0 of 3" for locks that did not exist back then."""
    player = next(p for p in teacher.get("/api/players").json() if p["pin"] == "1024")
    run = teacher.get(f"/api/players/{player['id']}/history").json()["runs"][0]
    report = teacher.get(f"/api/participants/{run['participant_id']}/report").json()
    assert report["safes"] == {"total": 0, "opened": 0, "cracked": 0} and report["bonus_badge"] == ""


def test_walkie_talkie_reaches_only_its_own_room(teacher):
    session, player, pid, _ = join(teacher, "Radio", category="corporate")
    other_session, other, other_pid, _ = join(teacher, "Neighbour")
    url = f"/api/sessions/{session['id']}/broadcast"
    assert player.get(f"/api/play/{pid}/status").json() == {"status": "active", "broadcast": None}

    first = teacher.post(url, json={"message": "  5 minutes\n left!  "}).json()
    assert first["id"] == 1 and first["message"] == "5 minutes left!" and first["sent_at"].endswith("Z")
    second = teacher.post(url, json={"message": "<img src=x onerror=alert(1)>"}).json()
    assert second["id"] == 2
    seen = player.get(f"/api/play/{pid}/status").json()["broadcast"]
    assert seen["id"] == 2 and seen["message"] == "<img src=x onerror=alert(1)>" and seen["age_seconds"] < 60
    assert other.get(f"/api/play/{other_pid}/status").json()["broadcast"] is None
    assert teacher.get(f"/api/sessions/{session['id']}/live").json()["broadcast"]["id"] == 2

    for bad in ({"message": "   "}, {"message": "x" * 161}, {"message": "ok", "id": 9}, {}):
        assert teacher.post(url, json=bad).status_code == 422
    assert player.post(url, json={"message": "from a player"}).status_code == 401
    stranger = TestClient(app)
    stranger.post("/api/auth/register", json={
        "email": "another-radio@example.com", "password": "long-password", "full_name": "Other Author", "role_type": "hr"})
    assert stranger.post(url, json={"message": "intruder"}).status_code == 404

    teacher.post(f"/api/sessions/{session['id']}/status", json={"status": "completed"})
    assert teacher.post(url, json={"message": "too late"}).status_code == 409
    assert player.get(f"/api/play/{pid}/status").json()["broadcast"] is None
    teacher.post(f"/api/sessions/{other_session['id']}/status", json={"status": "completed"})


def mine(teacher, mission_id):
    return teacher.get(f"/api/missions/{mission_id}").json()


def test_export_and_import_round_trip(teacher):
    templates = [m for m in teacher.get("/api/missions").json() if m["is_template"]]
    for template in templates:
        reply = teacher.get(f"/api/missions/{template['id']}/export")
        assert reply.headers["content-disposition"].endswith('.json"')
        data = reply.json()
        created = teacher.post("/api/missions/import", content=reply.content, headers={"Content-Type": "application/json"})
        assert created.status_code == 201, created.text
        copy = mine(teacher, created.json()["id"])
        assert copy["is_owner"] and not copy["is_template"] and not copy["problems"]
        assert teacher.get(f"/api/missions/{copy['id']}/export").json() == data
        assert teacher.delete(f"/api/missions/{copy['id']}").status_code == 204


def test_import_rejects_bad_files(teacher):
    london = next(m for m in teacher.get("/api/missions").json() if m["title"] == seed.LONDON["title"])
    good = teacher.get(f"/api/missions/{london['id']}/export").json()
    before = len(teacher.get("/api/missions").json())

    def broken(change):
        data = json.loads(json.dumps(good))
        change(data)
        return json.dumps(data).encode()

    def set_in(*path, value):
        def change(data):
            for key in path[:-1]:
                data = data[key]
            data[path[-1]] = value
        return change

    cases = [
        b"{not json",
        b"[]",
        b"[" * 100_000,
        broken(set_in("format", value="something else")),
        broken(set_in("extra", value=1)),
        broken(set_in("mission", "category", value="sport")),
        broken(set_in("mission", "title", value="x" * 161)),
        broken(set_in("mission", "is_template", value=True)),
        broken(set_in("mission", "title", value="<script>alert(1)</script>")),
        broken(set_in("rooms", 0, "narrative_story", value='<img src=x onerror="a()">')),
        broken(set_in("rooms", 0, "clues", 0, "body", value="nul \u0000 here")),
        broken(set_in("rooms", 0, "clues", 0, "body", value="surrogate \ud800")),
        broken(set_in("rooms", 0, "chest", "code", value="12ab")),
        broken(set_in("rooms", 0, "questions", 0, "points", value="10")),
        broken(set_in("rooms", 0, "questions", 0, "points", value=1000)),
        broken(set_in("rooms", 0, "questions", 0, "correct_option_id", value="F")),
        broken(set_in("rooms", 0, "questions", 2, "rubric", "password", value="x")),
        broken(set_in("rooms", 0, "questions", 2, "rubric", "keywords_with_aliases", 0, "weigth", value=5)),
        broken(set_in("rooms", value=[])),
    ]
    for raw in cases:
        reply = teacher.post("/api/missions/import", content=raw, headers={"Content-Type": "application/json"})
        assert reply.status_code == 422, (raw[:80], reply.status_code, reply.text)
        assert reply.json()["detail"].startswith("The file was not imported.")
    missing = teacher.post("/api/missions/import", content=b'{"format": "x"}').json()["detail"]
    assert "format: value not allowed" in missing and "mission: is missing" in missing
    assert teacher.post("/api/missions/import", content=b" " * 600_000).status_code == 413
    assert TestClient(app).post("/api/missions/import", content=b"{}").status_code == 401
    assert len(teacher.get("/api/missions").json()) == before

    # SQL-looking text or an address in angle brackets stays plain text
    harmless = "Robert'); DROP TABLE missions;-- <ann@company.example> JavaScript: the basics"
    reply = teacher.post("/api/missions/import", content=broken(set_in("mission", "description", value=harmless)))
    assert reply.status_code == 201
    assert mine(teacher, reply.json()["id"])["description"] == harmless
    assert teacher.delete(f"/api/missions/{reply.json()['id']}").status_code == 204


@pytest.mark.parametrize("category", ["education", "corporate"])
def test_wizard_offline_creates_a_playable_mission(teacher, category):
    notions = "photosynthesis = plants make food from light\nchlorophyll = the green pigment\nstomata = pores of the leaf\nglucose = the sugar produced"
    for extra in ({}, {"notions": notions}):
        body = {"category": category, "topic": "Photosynthesis", "level": "advanced", "tone": "adventure", **extra}
        reply = teacher.post("/api/missions/wizard", json=body)
        assert reply.status_code == 201, reply.text
        assert reply.json()["source"] == "local"
        mission = mine(teacher, reply.json()["id"])
        assert mission["is_owner"] and not mission["problems"] and mission["category"] == category
        assert "Photosynthesis" in mission["title"] and len(mission["rooms"]) == 3
        for room in mission["rooms"]:
            assert room["chest"] and len(room["clues"]) >= 2 and room["passing_score_percent"] == 70
            assert [q["q_type"] for q in room["questions"]].count("free_text") == 1 and len(room["questions"]) == 3
            # the code can be worked out from the numbers on the evidence
            numbers = re.findall(r"\d+", " ".join(c["body"] for c in room["clues"]))
            assert any(a + b == room["chest"]["code"] for a in numbers for b in [n for n in numbers] + [n[:1] for n in numbers])
        if extra:
            assert "Which explanation matches" in mission["rooms"][0]["questions"][0]["prompt_text"]

        # the draft can be played to the end with the rubric's ideal answers
        session = teacher.post("/api/sessions", json={"mission_id": mission["id"], "identity_mode": "anonymous"}).json()
        client, _ = new_player()
        pid = client.post("/api/join", json={"code": session["session_code"], "display_name": "Author"}).json()["participant_id"]
        for index, room in enumerate(mission["rooms"]):
            client.post(f"/api/play/{pid}/chest", json={"room_index": index, "code": room["chest"]["code"]})
            for q in room["questions"]:
                answer = q["rubric"]["ideal_answer"] if q["q_type"] == "free_text" else q["correct_option_id"]
                sent = client.post(f"/api/play/{pid}/answer", json={"question_id": q["id"], "answer": answer})
                assert sent.status_code == 200 and sent.json()["submission"]["is_passed"], sent.text
            client.post(f"/api/play/{pid}/advance", json={"room_index": index})
        assert client.get(f"/api/play/{pid}/report").json()["completed"]
        teacher.post(f"/api/sessions/{session['id']}/status", json={"status": "completed"})


def test_wizard_validates_input_and_survives_a_bad_model(teacher, monkeypatch):
    base = {"category": "education", "topic": "Fractions"}
    for bad in ({"topic": "ab"}, {"topic": "<script>x</script>"}, {"category": "x"}, {"level": "expert"}, {"extra": 1}):
        assert teacher.post("/api/missions/wizard", json={**base, **bad}).status_code == 422, bad

    import rubric_generator

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(rubric_generator, "_call_gemini", lambda *a, **k: '{"rooms": "no"}')
    reply = teacher.post("/api/missions/wizard", json=base).json()
    assert reply["source"] == "local" and "gemini" in reply["note"]

    # a good model reply is saved as is
    london = next(m for m in teacher.get("/api/missions").json() if m["title"] == seed.LONDON["title"])
    draft = teacher.get(f"/api/missions/{london['id']}/export").json()
    draft["mission"]["title"] = "Written by the model"
    monkeypatch.setattr(rubric_generator, "_call_gemini", lambda *a, **k: json.dumps(draft))
    reply = teacher.post("/api/missions/wizard", json=base).json()
    assert reply["source"] == "gemini"
    assert mine(teacher, reply["id"])["title"] == "Written by the model"


def test_british_museum_mission_can_be_played_to_the_end(teacher):
    titles = {m["title"] for m in teacher.get("/api/missions").json() if m["is_template"]}
    assert titles == {spec["title"] for _, spec in seed.ALL_SPECS}

    session, client, pid, _ = join_mission(teacher, seed.MUSEUM, "Museum")
    codes = []
    for index, room_spec in enumerate(seed.MUSEUM["rooms"]):
        state = client.get(f"/api/play/{pid}").json()
        dossier = seed.DOSSIERS[room_spec["title"]]
        codes.append(dossier["chest"]["code"])
        assert state["room"]["scene"] == dossier["scene"] and len(state["room"]["clues"]) == 3
        assert client.post(f"/api/play/{pid}/chest", json={"room_index": index, "code": codes[-1]}).json() == {"open": True}
        for question, source in zip(client.get(f"/api/play/{pid}").json()["room"]["questions"], room_spec["questions"]):
            answer = source["rubric_json"]["ideal_answer"] if question["q_type"] == "free_text" else source["correct_option_id"]
            sent = client.post(f"/api/play/{pid}/answer", json={"question_id": question["id"], "answer": answer}).json()
            assert sent["submission"]["score"] >= 0.9 * question["points"], (room_spec["title"], sent)
        client.post(f"/api/play/{pid}/advance", json={"room_index": index})
    assert codes == ["2217", "946", "3510"]
    teacher.post(f"/api/sessions/{session['id']}/status", json={"status": "completed"})


# ---------- security audit and edge cases ----------
def _raw_client():
    return TestClient(app)


def _mission(teacher, word):
    return next(m for m in teacher.get("/api/missions").json() if m["is_template"] and word in m["title"])


@cache
def _unused_pins() -> list[str]:
    """PINs no player holds: players get random ones, so a fixed range could contain a real login."""
    with SessionLocal() as db:
        taken = set(db.scalars(select(Player.access_pin)))
    return [pin for pin in map(str, range(3000, 4000)) if pin not in taken]


@pytest.fixture(autouse=True)
def fresh_limits():
    """The limiters live in memory and are shared: every test starts from zero."""
    for limiter in (security.login_failures, security.pin_failures, security.code_failures, security.new_players):
        limiter._hits.clear()


@pytest.mark.parametrize("limiter, request_for", [
    ("login_failures", lambda c, i: c.post("/api/auth/login", json={"email": "host@demo.io", "password": f"wrong{i}xx"})),
    ("pin_failures", lambda c, i: c.post("/api/player/login", json={"pin": _unused_pins()[i]})),
    ("code_failures", lambda c, i: c.get(f"/api/room-code/ZZ{i:04d}")),
])
def test_parallel_guesses_cannot_exceed_the_limit(teacher, limiter, request_for):
    limit = getattr(security, limiter).limit
    with ThreadPoolExecutor(30) as pool:
        codes = list(pool.map(lambda i: request_for(_raw_client(), i).status_code, range(limit * 3)))
    assert sum(code != 429 for code in codes) == limit


def test_successful_logins_do_not_use_up_the_limit(teacher):
    for _ in range(security.login_failures.limit + 3):
        response = _raw_client().post("/api/auth/login", json={"email": "host@demo.io", "password": "demo1234"})
        assert response.status_code == 200


def test_real_name_does_not_leak_to_another_author(teacher):
    mission = _mission(teacher, "London")
    declared = teacher.post("/api/sessions", json={"mission_id": mission["id"], "identity_mode": "identified"}).json()
    player = _raw_client()
    player.post("/api/player/new")
    player.post("/api/join", json={"code": declared["session_code"], "display_name": "Elena Private"}).raise_for_status()

    other = _raw_client()
    other.post("/api/auth/register", json={
        "email": "other@author.example", "password": "password1234", "full_name": "Other Author", "role_type": "teacher",
    }).raise_for_status()
    anonymous = other.post("/api/sessions", json={"mission_id": mission["id"], "identity_mode": "anonymous"}).json()
    player.post("/api/join", json={"code": anonymous["session_code"], "display_name": "Battery"}).raise_for_status()

    row = other.get("/api/players").json()[0]
    assert row["real_name"] is None
    history = other.get(f"/api/players/{row['id']}/history")
    assert history.json()["real_name"] is None and "Elena" not in history.text
    mine = next(p for p in teacher.get("/api/players").json() if p["id"] == row["id"])
    assert mine["real_name"] == "Elena Private"


def test_demo_history_is_still_seeded(teacher):
    rows = {p["pin"]: p for p in teacher.get("/api/players").json()}
    assert rows["1024"]["real_name"] == "Alex Carter" and rows["2048"]["real_name"] == "Maya Bennett"
    assert rows["1024"]["average_percent"] > 0


@pytest.mark.parametrize("first, twin", [
    ("Ann", "An\u200bn"), ("Ann", "\uff21\uff2e\uff2e"), ("Ann", "a\u0000nn"), ("\u00c9lodie", "E\u0301lodie"),
    ("Ann", "An\u200dn"), ("Ann", "Ann\u3164"),
])
def test_lookalike_nicknames_are_taken(teacher, first, twin):
    session = teacher.post("/api/sessions", json={"mission_id": _mission(teacher, "London")["id"], "identity_mode": "anonymous"}).json()
    answers = []
    for name in (first, twin):
        player = _raw_client()
        player.post("/api/player/new")
        answers.append(player.post("/api/join", json={"code": session["session_code"], "display_name": name}).status_code)
    assert answers == [200, 409]


def test_invisible_nickname_is_refused_and_emoji_survive(teacher):
    session = teacher.post("/api/sessions", json={"mission_id": _mission(teacher, "London")["id"], "identity_mode": "anonymous"}).json()
    player = _raw_client()
    player.post("/api/player/new")
    body = {"code": session["session_code"], "display_name": "\u200b\u200b\u202e"}
    assert player.post("/api/join", json=body).status_code == 422
    family = "\U0001F468\u200d\U0001F469\u200d\U0001F467"
    player.post("/api/join", json={**body, "display_name": f"Ana {family}"}).raise_for_status()
    assert teacher.get(f"/api/sessions/{session['id']}/live").json()["participants"][0]["display_name"] == f"Ana {family}"


def test_ended_session_cannot_be_reopened_or_written_to(teacher):
    session = teacher.post("/api/sessions", json={"mission_id": _mission(teacher, "London")["id"], "identity_mode": "anonymous"}).json()
    player = _raw_client()
    player.post("/api/player/new")
    joined = player.post("/api/join", json={"code": session["session_code"], "display_name": "Last"}).json()
    with SessionLocal() as db:
        # What a request that read the state before the end would see: the database condition must stop it.
        stale = db.get(LiveSession, session["id"])
        participant = db.get(SessionParticipant, joined["participant_id"])
        room = stale.mission.rooms[0]
        teacher.post(f"/api/sessions/{session['id']}/status", json={"status": "completed"}).raise_for_status()
        assert stale.status == "active"  # the in-memory object is stale
        assert services.submit_answer(db, participant, room.questions[0], room, "A") is None
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Submission).where(Submission.participant_id == joined["participant_id"])) == 0
    with SessionLocal() as db:
        stale = db.get(LiveSession, session["id"])
        stale.status = "paused"
        db.expunge(stale)
        assert services.set_session_status(db, stale, "active") is False


@pytest.mark.parametrize("method, path, body", [
    ("get", "/api/play/{n}", None), ("get", "/api/sessions/{n}/live", None), ("get", "/api/missions/{n}", None),
    ("get", "/api/players/{n}/history", None), ("delete", "/api/questions/{n}", None),
    ("post", "/api/sessions", {"mission_id": "{n}", "identity_mode": "anonymous"}),
])
def test_huge_ids_are_not_server_errors(teacher, method, path, body):
    teacher.post("/api/player/new")
    n = 10**30
    if body:
        body = {**body, "mission_id": n}
    response = teacher.request(method.upper(), path.format(n=n), json=body)
    assert response.status_code == 404


def test_pages_send_a_content_policy_and_no_api_docs(teacher):
    for path in ("/", "/dashboard", "/sessions", "/players", "/join"):
        response = teacher.get(path)
        nonce = response.headers["content-security-policy"].split("'nonce-")[1].split("'")[0]
        assert response.text.count("<script nonce=") == response.text.count(f'<script nonce="{nonce}">')
        assert "<script>" not in response.text
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert teacher.get(path).status_code == 404
    assert teacher.head("/").status_code == 200 and teacher.head("/health").status_code == 200
    landing = teacher.get("/").text
    assert "Breakglass" in landing and "In case of emergency, break glass." in landing and "/static/img/breakglass-logo.png" in landing


# ---------- judge mode, evidence flags, three-layer result ----------
@pytest.mark.parametrize("scenario, spec", list(seed.ALL_SPECS))
def test_instant_demo_drops_a_visitor_into_a_live_room(teacher, scenario, spec):
    judge = TestClient(app)
    reply = judge.post("/api/demo/launch", json={"scenario": scenario})
    assert reply.status_code == 200, reply.text
    pid = reply.json()["participant_id"]
    state = judge.get(f"/api/play/{pid}").json()
    assert state["status"] == "active" and state["room"]["title"] == spec["rooms"][0]["title"]
    assert re.fullmatch(r"[A-Z][a-z]+-\d{3}", state["display_name"])
    # pressing the button again resumes the same run
    assert judge.post("/api/demo/launch", json={"scenario": scenario}).json()["participant_id"] == pid
    # a second judge shares the session but gets their own run
    other = TestClient(app).post("/api/demo/launch", json={"scenario": scenario}).json()["participant_id"]
    assert other != pid


def test_instant_demo_starts_over_after_a_finished_run(teacher):
    judge = TestClient(app)
    pid = judge.post("/api/demo/launch", json={}).json()["participant_id"]
    assert judge.get(f"/api/play/{pid}").json()["room"]["title"] == seed.CAPSTONE["rooms"][0]["title"]
    for _ in range(len(seed.CAPSTONE["rooms"])):
        play_room(judge, pid, spec=seed.CAPSTONE)
    again = judge.post("/api/demo/launch", json={}).json()["participant_id"]
    assert again != pid and judge.get(f"/api/play/{again}").json()["room_index"] == 0


def test_concurrent_judges_launch_instant_demo_cleanly(teacher):
    def one_judge(_idx: int) -> tuple[int, int]:
        client = TestClient(app)
        reply = client.post("/api/demo/launch", json={"scenario": "capstone"})
        assert reply.status_code == 200, reply.text
        pid = reply.json()["participant_id"]
        assert client.post(f"/api/play/{pid}/discover", json={"room_index": 0, "clue": 0, "action": "seen"}).status_code == 204
        state = client.get(f"/api/play/{pid}").json()
        assert state["status"] == "active"
        return pid, state["session_id"] if "session_id" in state else 0

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(one_judge, range(10)))
    pids = [pid for pid, _ in results]
    assert len(set(pids)) == 10
    with SessionLocal() as db:
        session_ids = set(db.scalars(select(SessionParticipant.session_id).where(SessionParticipant.id.in_(pids))))
        assert len(session_ids) == 1


@pytest.mark.parametrize("spec", [seed.CAPSTONE, seed.BREACH])
def test_hackathon_scenarios_three_layer_grading(teacher, spec):
    import evaluator

    for room in spec["rooms"]:
        for q in room["questions"]:
            if q["q_type"] != "free_text":
                continue
            rubric = q["rubric_json"]
            ideal = rubric["ideal_answer"]
            full = evaluator.evaluate_free_text(ideal, rubric, q["points"])
            assert full["score"] == q["points"], (spec["title"], room["title"], full)
            assert full["tone_traps_triggered"] == []

            words = ideal.split()
            partial = evaluator.evaluate_free_text(" ".join(words[: max(5, len(words) // 2)]), rubric, q["points"])
            assert 0 < partial["score"] < full["score"], (spec["title"], room["title"], partial)

            trap = rubric["negative_keywords"][0]["term"]
            penalised = evaluator.evaluate_free_text(f"{ideal} Honestly, {trap}.", rubric, q["points"])
            assert penalised["score"] < full["score"] and penalised["tone_traps_triggered"]

            weak = evaluator.evaluate_free_text("not sure", rubric, q["points"])
            assert weak["score"] == 0


@pytest.mark.parametrize("spec", [seed.CAPSTONE, seed.BREACH])
def test_hackathon_scenarios_playable_end_to_end(teacher, spec):
    session, client, pid, _ = join_mission(teacher, spec, "JuryTester")
    for idx in range(len(spec["rooms"])):
        reply = play_room(client, pid, spec=spec)
        assert reply["completed"] == (idx == len(spec["rooms"]) - 1)
    report = client.get(f"/api/play/{pid}/report").json()
    assert report["percent"] == 100
    teacher.post(f"/api/sessions/{session['id']}/status", json={"status": "completed"})


def test_demo_control_room_and_switching_demo_off(teacher, monkeypatch):
    import config

    host = TestClient(app)
    reply = host.post("/api/demo/host")
    assert reply.status_code == 200, reply.text
    assert host.get(f"/api/sessions/{reply.json()['session_id']}/live").status_code == 200
    assert host.post("/api/demo/launch", headers={"Origin": "http://evil.example"}, json={}).status_code == 403
    assert TestClient(app).post("/api/demo/launch", json={"scenario": "nope"}).status_code == 422
    assert "Launch Instant Demo" in TestClient(app).get("/").text
    monkeypatch.setattr(config, "DEMO_MODE", False)
    assert TestClient(app).post("/api/demo/launch", json={}).status_code == 404
    assert TestClient(app).post("/api/demo/host").status_code == 404
    assert "Launch Instant Demo" not in TestClient(app).get("/").text


def test_flagging_evidence_does_not_mark_it_inspected(teacher):
    _, client, pid, _ = join(teacher, "Flags")
    url = f"/api/play/{pid}/discover"
    assert client.post(url, json={"room_index": 0, "clue": 2, "action": "flagged"}).status_code == 204
    found = client.get(f"/api/play/{pid}").json()["room"]["found"]
    assert found["flagged"] == [2] and found["seen"] == []
    client.post(url, json={"room_index": 0, "clue": 2, "action": "seen"}).raise_for_status()
    assert client.post(url, json={"room_index": 0, "clue": 2, "action": "unflagged"}).status_code == 204
    found = client.get(f"/api/play/{pid}").json()["room"]["found"]
    assert found["flagged"] == [] and found["seen"] == [2]
    assert [c["priority"] for c in client.get(f"/api/play/{pid}").json()["room"]["clues"]].count("routine") < 3


def test_written_answers_report_all_three_layers(teacher):
    _, client, pid, _ = join(teacher, "Layers", category="corporate")
    open_chest(client, pid)
    questions = client.get(f"/api/play/{pid}").json()["room"]["questions"]
    spec = seed.CRISIS["rooms"][0]["questions"]
    for question, source in zip(questions, spec):
        answer = source["rubric_json"]["ideal_answer"] if question["q_type"] == "free_text" else source["correct_option_id"]
        reply = client.post(f"/api/play/{pid}/answer", json={"question_id": question["id"], "answer": answer}).json()
    feedback = reply["submission"]["feedback"]
    layers = feedback["structure_check"], feedback["concept_check"]
    assert sum(part["max"] for part in layers) == reply["submission"]["max_score"]
    assert sum(part["score"] for part in layers) == feedback["score"] and feedback["tone_traps_triggered"] == []
