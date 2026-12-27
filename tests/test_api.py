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


def test_locks_open_one_at_a_time(teacher):
    session = launch(teacher)
    client, _ = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"], "display_name": "Lacat"}).json()["participant_id"]
    room = client.get(f"/api/play/{pid}").json()["room"]
    first, second, third = room["questions"]
    assert not first["locked"] and second["locked"] and third["locked"]
    assert "prompt" not in second and "options" not in second  # cerința unui lacăt închis nu pleacă de pe server
    assert 2 <= len(room["clues"]) <= 3 and room["hint"]
    skip = client.post(f"/api/play/{pid}/answer", json={"question_id": second["id"], "answer": "A"})
    assert skip.status_code == 409
    client.post(f"/api/play/{pid}/answer", json={"question_id": first["id"], "answer": "B"})
    after = client.get(f"/api/play/{pid}").json()["room"]["questions"]
    assert not after[1]["locked"] and after[1]["prompt"] and after[2]["locked"]


def test_report_speaks_to_the_reader(teacher):
    session = launch(teacher)
    client, _ = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"], "display_name": "Spam"}).json()["participant_id"]
    questions = client.get(f"/api/play/{pid}").json()["room"]["questions"]
    for question, answer in zip(questions, ["B", "B", "hhhjh"]):
        reply = client.post(f"/api/play/{pid}/answer", json={"question_id": question["id"], "answer": answer})
        assert reply.status_code == 200, reply.text
    own = reply.json()["submission"]["feedback"]
    assert own["human_readable_feedback"].startswith("Răspuns incomplet — nu ai atins")
    assert own["structure_check"]["checks"][0]["detail"] == "Ai scris 1 cuvânt."
    assert own["structure_check"]["checks"][0]["label"] == "Cel puțin 20 de cuvinte"

    teacher.post(f"/api/sessions/{session['id']}/status", json={"status": "completed"})
    mine = client.get(f"/api/play/{pid}/report").json()
    theirs = teacher.get(f"/api/participants/{pid}/report").json()
    assert mine["is_author_view"] is False and theirs["is_author_view"] is True
    text = theirs["rooms"][0]["questions"][2]["submission"]["feedback"]
    assert text["structure_check"]["checks"][0]["detail"] == "A scris 1 cuvânt."
    assert text["human_readable_feedback"].startswith("Răspuns incomplet — nu a atins")
    assert "Ai " not in str(text["human_readable_feedback"])


def test_author_edits_clues_and_hint(teacher):
    mission = next(m for m in teacher.get("/api/missions", params={"category": "corporate"}).json() if m["is_template"])
    copy = teacher.post(f"/api/missions/{mission['id']}/duplicate").json()["id"]
    rooms = teacher.get(f"/api/missions/{copy}").json()["rooms"]
    assert len(rooms[0]["clues"]) == 2 and rooms[0]["clues"][0]["reveal_text"] and rooms[0]["hint_text"]

    room = {"title": "Cameră nouă", "narrative_story": "", "passing_score_percent": 50}
    clue = {"kind": "email", "title": "Email", "body": "De la: cineva", "reveal_text": "From: x@y.example"}
    url = f"/api/rooms/{rooms[0]['id']}"
    assert teacher.put(url, json={**room, "clues": [clue] * 4}).status_code == 422
    assert teacher.put(url, json={**room, "clues": [{**clue, "kind": "script"}]}).status_code == 422
    assert teacher.put(url, json={**room, "clues": [clue], "hint_text": "Uită-te atent."}).status_code == 200
    saved = teacher.get(f"/api/missions/{copy}").json()["rooms"][0]
    assert teacher.put(url, json={**room, "clues": [{"title": "Fără tip", "body": "text"}]}).status_code == 200
    assert teacher.get(f"/api/missions/{copy}").json()["rooms"][0]["clues"][0]["kind"] == "note"
    assert teacher.put(url, json={**room, "clues": [clue], "hint_text": "Uită-te atent."}).status_code == 200
    saved = teacher.get(f"/api/missions/{copy}").json()["rooms"][0]
    assert saved["clues"][0]["reveal_label"] == "Inspectează detaliile" and saved["hint_text"] == "Uită-te atent."
    # un client care nu trimite probele nu le șterge
    assert teacher.put(url, json=room).status_code == 200
    assert teacher.get(f"/api/missions/{copy}").json()["rooms"][0]["clues"] == saved["clues"]


def test_old_database_is_upgraded_without_losing_data(teacher):
    """Simulează o bază din prima versiune: fără coloanele noi, cu poveștile vechi."""
    from sqlalchemy import select, update

    from database import SessionLocal, engine, init_db
    from models import Mission, Room, Submission

    launch(teacher)  # aplicația a pornit, datele demo există
    with SessionLocal() as db:
        templates = db.scalars(select(Mission.id).where(Mission.is_template.is_(True))).all()
        scores = [s.score_awarded for s in db.scalars(select(Submission).order_by(Submission.id))]
        crisis_room = db.scalar(select(Room).where(Room.title == "Triaj phishing și atenție la detalii", Room.mission_id.in_(templates)))
        custom_room = db.scalar(select(Room).where(Room.title == "Recepția hotelului: rezolvare de probleme", Room.mission_id.in_(templates)))
        db.execute(update(Room).where(Room.id == crisis_room.id).values(narrative_story=seed.LEGACY_STORIES[crisis_room.title]))
        db.execute(update(Room).where(Room.id == custom_room.id).values(narrative_story="Povestea mea."))
        db.commit()
        original_custom_story = next(r for r in seed.LONDON["rooms"] if r["title"] == custom_room.title)["story"]
    with engine.begin() as connection:
        connection.exec_driver_sql("ALTER TABLE rooms DROP COLUMN clues_json")
        connection.exec_driver_sql("ALTER TABLE rooms DROP COLUMN hint_text")
        connection.exec_driver_sql("PRAGMA user_version = 1")

    init_db()
    init_db()  # a doua rulare nu trebuie să dea eroare
    assert seed.upgrade_demo_content() == 6
    assert seed.upgrade_demo_content() == 0
    with SessionLocal() as db:
        assert db.get(Room, crisis_room.id).narrative_story == seed.CRISIS["rooms"][0]["story"]
        assert db.get(Room, custom_room.id).narrative_story == "Povestea mea."  # modificarea autorului rămâne
        assert len(db.get(Room, crisis_room.id).clues_json) == 2
        assert scores == [s.score_awarded for s in db.scalars(select(Submission).order_by(Submission.id))]
        db.get(Room, custom_room.id).narrative_story = original_custom_story
        db.commit()
