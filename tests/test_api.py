import pytest
from fastapi.testclient import TestClient

import seed
from main import app


@pytest.fixture(scope="module")
def teacher():
    with TestClient(app) as client:
        login = client.post("/api/auth/login", json={"email": "profesor@demo.ro", "password": "demo1234"})
        assert login.status_code == 200
        assert "httponly" in login.headers["set-cookie"].lower()
        yield client


def new_player():
    client = TestClient(app)
    response = client.post("/api/player/new")
    assert response.status_code == 201
    return client, response.json()["pin"]


def launch(teacher, category="education", mode="anonymous"):
    mission = next(m for m in teacher.get("/api/missions", params={"category": category}).json() if m["is_template"])
    session = teacher.post("/api/sessions", json={"mission_id": mission["id"], "identity_mode": mode})
    assert session.status_code == 201, session.text
    return session.json()


def play_room(client, pid, category="education"):
    state = client.get(f"/api/play/{pid}").json()
    spec = (seed.LONDON if category == "education" else seed.CRISIS)["rooms"][state["room_index"]]["questions"]
    for question, source in zip(state["room"]["questions"], spec):
        answer = source["rubric_json"]["ideal_answer"] if question["q_type"] == "free_text" else source["correct_option_id"]
        reply = client.post(f"/api/play/{pid}/answer", json={"question_id": question["id"], "answer": answer})
        assert reply.status_code == 200, reply.text
    return client.post(f"/api/play/{pid}/advance", json={"room_index": state["room_index"]}).json()


def test_full_game_keeps_progress_and_builds_report(teacher):
    session = launch(teacher)
    client, pin = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"].lower(), "display_name": "Baterie"}).json()["participant_id"]

    state = client.get(f"/api/play/{pid}").json()
    first = state["room"]["questions"][0]
    assert "correct_option_id" not in str(state) and "rubric" not in str(state)
    client.post(f"/api/play/{pid}/answer", json={"question_id": first["id"], "answer": "A"})
    again = client.post(f"/api/play/{pid}/answer", json={"question_id": first["id"], "answer": "B"}).json()
    assert again["submission"]["answer"] == "A"  # o singură încercare
    assert client.post(f"/api/play/{pid}/advance", json={"room_index": 0}).status_code == 409
    assert client.get(f"/api/play/{pid}/report").status_code == 409

    # alt dispozitiv, același PIN: aceeași cameră și același răspuns salvat
    other = TestClient(app)
    assert other.post("/api/player/login", json={"pin": pin}).status_code == 200
    assert other.post("/api/join", json={"code": session["session_code"], "display_name": "Altceva"}).json()["participant_id"] == pid
    assert other.get(f"/api/play/{pid}").json()["room"]["questions"][0]["submission"]["answer"] == "A"

    for _ in range(3):
        state = play_room(other, pid)
    assert state["completed"]
    report = other.get(f"/api/play/{pid}/report").json()
    assert report["score"] == 110 and report["max_score"] == 120 and report["rank_badge"] == "Comunicare Exemplară"
    live = teacher.get(f"/api/sessions/{session['id']}/live").json()
    assert live["participants"][0]["completed"] and live["heatmap"][0]["error_percent"] == 100


def test_double_advance_does_not_skip_a_room(teacher):
    session = launch(teacher)
    client, _ = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"], "display_name": "Dublu"}).json()["participant_id"]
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
    assert TestClient(app).post("/api/join", json={"code": session["session_code"], "display_name": "Ana Pop"}).status_code == 401
    code = session["session_code"]
    assert client.post("/api/join", json={"code": code, "display_name": "Ana"}).status_code == 422
    pid = client.post("/api/join", json={"code": code, "display_name": "Ana Pop"}).json()["participant_id"]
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
    assert not report["completed"] and report["rank_badge"] == "Explorer în Formare"
    assert teacher.post(status, json={"status": "active"}).status_code == 409
    late, _ = new_player()
    assert late.post("/api/join", json={"code": code, "display_name": "Ion Pop"}).status_code == 410


def test_nickname_is_unique_in_room(teacher):
    session = launch(teacher)
    one, _ = new_player()
    two, _ = new_player()
    assert one.post("/api/join", json={"code": session["session_code"], "display_name": "Mouse"}).status_code == 200
    assert two.post("/api/join", json={"code": session["session_code"], "display_name": "mouse"}).status_code == 409


def test_longitudinal_history_joins_nicknames_and_real_name(teacher):
    player = next(p for p in teacher.get("/api/players").json() if p["pin"] == "1024")
    assert player["real_name"] == "Andrei Popescu" and {"Baterie", "Tastatură"} <= set(player["nicknames"])
    history = teacher.get(f"/api/players/{player['id']}/history").json()
    assert len(history["runs"]) >= 3
    assert any(c["change"] and c["change"] > 0 for c in history["competencies"])


def test_authors_are_isolated_and_templates_are_read_only(teacher):
    other = TestClient(app)
    data = {"email": "hr@firma.ro", "password": "parola-lunga", "full_name": "Trainer Nou", "role_type": "hr"}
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
    reply = teacher.put(f"/api/missions/{mission['id']}", json={"title": "Alt titlu", "category": "education"})
    assert reply.status_code == 409
    assert teacher.delete(f"/api/missions/{mission['id']}").status_code == 409


def test_registration_can_be_closed(teacher, monkeypatch):
    import config

    monkeypatch.setattr(config, "ALLOW_REGISTRATION", False)
    data = {"email": "elev@scoala.ro", "password": "parola-lunga", "full_name": "Elev Curios", "role_type": "teacher"}
    assert TestClient(app).post("/api/auth/register", json=data).status_code == 403


def test_emptied_mission_does_not_crash_player(teacher):
    mission = next(m for m in teacher.get("/api/missions").json() if m["is_template"])
    copy = teacher.post(f"/api/missions/{mission['id']}/duplicate").json()["id"]
    session = teacher.post("/api/sessions", json={"mission_id": copy, "identity_mode": "anonymous"}).json()
    client, _ = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"], "display_name": "Gol"}).json()["participant_id"]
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
    for path in ["/", "/intra", "/autor", "/dashboard", "/sesiuni", "/jucatori", f"/sesiuni/{session['id']}", "/misiuni/1"]:
        assert teacher.get(path).status_code == 200, path
    assert teacher.get("/nu-exista").status_code == 404
