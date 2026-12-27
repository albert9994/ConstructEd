import csv
import io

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


def join(teacher, name, category="education", mode="anonymous"):
    session = launch(teacher, category, mode)
    client, pin = new_player()
    reply = client.post("/api/join", json={"code": session["session_code"], "display_name": name})
    assert reply.status_code == 200, reply.text
    return session, client, reply.json()["participant_id"], pin


def chest_code(state):
    return seed.DOSSIERS[state["room"]["title"]]["chest"]["code"]


def open_chest(client, pid):
    state = client.get(f"/api/play/{pid}").json()
    reply = client.post(f"/api/play/{pid}/chest", json={"room_index": state["room_index"], "code": chest_code(state)})
    assert reply.json() == {"open": True}, reply.text


def play_room(client, pid, category="education"):
    open_chest(client, pid)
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
    assert len(rooms[0]["clues"]) == 3 and rooms[0]["clues"][0]["reveal_text"] and rooms[0]["hint_text"]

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
        for column in ("hint_text", "hint_detail", "scene_key", "chest_puzzle_json"):
            connection.exec_driver_sql(f"ALTER TABLE rooms DROP COLUMN {column}")
        connection.exec_driver_sql("ALTER TABLE session_participants DROP COLUMN progress_json")
        for column in ("broadcast_text", "broadcast_id", "broadcast_at"):
            connection.exec_driver_sql(f"ALTER TABLE live_sessions DROP COLUMN {column}")
        connection.exec_driver_sql("PRAGMA user_version = 1")

    init_db()
    init_db()  # a doua rulare nu trebuie să dea eroare
    assert seed.upgrade_demo_content() == 6
    assert seed.upgrade_demo_content() == 0
    with SessionLocal() as db:
        assert db.get(Room, crisis_room.id).narrative_story == seed.CRISIS["rooms"][0]["story"]
        assert db.get(Room, custom_room.id).narrative_story == "Povestea mea."  # modificarea autorului rămâne
        upgraded = db.get(Room, crisis_room.id)
        assert len(upgraded.clues_json) == 3 and upgraded.chest_puzzle_json["code"] == "4471" and upgraded.scene_key == "soc"
        assert scores == [s.score_awarded for s in db.scalars(select(Submission).order_by(Submission.id))]
        db.get(Room, custom_room.id).narrative_story = original_custom_story
        db.commit()


def test_chest_gates_the_last_lock_and_hides_its_secrets(teacher):
    _, client, pid, pin = join(teacher, "Seif")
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
    assert early.status_code == 409 and "Servieta" in early.json()["detail"]

    url = f"/api/play/{pid}/chest"
    wrong = client.post(url, json={"room_index": 0, "code": "0000"})
    assert wrong.status_code == 200 and wrong.json() == {"open": False}
    assert client.post(url, json={"room_index": 0, "code": "abcd"}).status_code == 422
    assert client.post(url, json={"room_index": 1, "code": "315"}).status_code == 409  # nu sari camere
    assert client.post(url, json={"room_index": 0, "code": "2312"}).json() == {"open": True}

    # alt telefon, același PIN: cufărul rămâne deschis
    other = TestClient(app)
    other.post("/api/player/login", json={"pin": pin})
    room = other.get(f"/api/play/{pid}").json()["room"]
    assert room["chest"]["open"] and room["chest"]["secret"]["title"] == "Cardul de reprogramare"
    assert not room["questions"][2]["locked"] and room["questions"][2]["prompt"]


def test_discoveries_are_remembered(teacher):
    session, client, pid, _ = join(teacher, "Inventar")
    url = f"/api/play/{pid}/discover"
    assert client.post(url, json={"room_index": 0, "clue": 1, "action": "flipped"}).status_code == 204
    assert client.post(url, json={"room_index": 0, "clue": 0, "action": "seen"}).status_code == 204
    assert client.post(url, json={"room_index": 0, "clue": 1, "action": "seen"}).status_code == 204
    assert client.get(f"/api/play/{pid}").json()["room"]["found"] == {"seen": [0, 1], "flipped": [1], "revealed": []}
    assert client.post(url, json={"room_index": 0, "clue": 3, "action": "seen"}).status_code == 422
    assert client.post(url, json={"room_index": 2, "clue": 0, "action": "seen"}).status_code == 409

    stranger, _ = new_player()
    assert stranger.post(url, json={"room_index": 0, "clue": 0, "action": "seen"}).status_code == 404
    assert stranger.post(f"/api/play/{pid}/chest/help", json={"room_index": 0}).status_code == 404
    teacher.post(f"/api/sessions/{session['id']}/status", json={"status": "paused"})
    assert client.post(f"/api/play/{pid}/chest", json={"room_index": 0, "code": "2312"}).status_code == 423
    assert client.post(f"/api/play/{pid}/chest/help", json={"room_index": 0}).status_code == 423


def test_safe_badge_only_without_revealed_codes(teacher):
    _, honest, first_pid, _ = join(teacher, "Spargator")
    _, helped, second_pid, _ = join(teacher, "Ajutat")
    revealed = helped.post(f"/api/play/{second_pid}/chest/help", json={"room_index": 0}).json()
    assert revealed == {"code": "2312"}
    assert helped.get(f"/api/play/{second_pid}").json()["room"]["chest"]["code"] == "2312"
    for _ in range(3):
        play_room(honest, first_pid)
        play_room(helped, second_pid)
    mine = honest.get(f"/api/play/{first_pid}/report").json()
    theirs = helped.get(f"/api/play/{second_pid}/report").json()
    assert mine["bonus_badge"] == "Spărgător de Seifuri" and mine["safes"] == {"total": 3, "opened": 3, "cracked": 3}
    assert theirs["bonus_badge"] == "" and theirs["safes"] == {"total": 3, "opened": 3, "cracked": 2}
    assert mine["score"] == theirs["score"]  # cufărul nu schimbă scorul


def test_author_edits_the_chest(teacher):
    mission = next(m for m in teacher.get("/api/missions", params={"category": "education"}).json() if m["is_template"])
    copy = teacher.post(f"/api/missions/{mission['id']}/duplicate").json()["id"]
    rooms = teacher.get(f"/api/missions/{copy}").json()["rooms"]
    assert rooms[0]["chest"]["code"] == "2312" and rooms[0]["scene_key"] == "airport"
    url = f"/api/rooms/{rooms[0]['id']}"
    room = {"title": "Cameră cu seif", "narrative_story": "", "passing_score_percent": 50}
    chest = {"kind": "locker", "title": "Dulapul meu", "code": "907", "secret_title": "Bilet", "secret_text": "Bravo."}
    assert teacher.put(url, json={**room, "chest": {**chest, "code": "12"}}).status_code == 422
    assert teacher.put(url, json={**room, "chest": {**chest, "kind": "pod"}}).status_code == 422
    assert teacher.put(url, json={**room, "chest": chest, "hint_detail": "Mai concret.", "scene_key": "soc"}).status_code == 200
    saved = teacher.get(f"/api/missions/{copy}").json()["rooms"][0]
    assert saved["chest"]["code"] == "907" and saved["hint_detail"] == "Mai concret." and saved["scene_key"] == "soc"
    assert teacher.put(url, json=room).status_code == 200  # un client vechi nu șterge cufărul
    assert teacher.get(f"/api/missions/{copy}").json()["rooms"][0]["chest"]["code"] == "907"

    # fără cufăr: camera se joacă doar cu lacăte
    assert teacher.put(url, json={**room, "chest": None, "clues": []}).status_code == 200
    session = teacher.post("/api/sessions", json={"mission_id": copy, "identity_mode": "anonymous"}).json()
    client, _ = new_player()
    pid = client.post("/api/join", json={"code": session["session_code"], "display_name": "FaraCufar"}).json()["participant_id"]
    state = client.get(f"/api/play/{pid}").json()["room"]
    assert state["chest"] is None and not any(q.get("needs_chest") for q in state["questions"])
    assert client.post(f"/api/play/{pid}/chest", json={"room_index": 0, "code": "907"}).status_code == 404


def test_csv_export(teacher):
    session, client, pid, pin = join(teacher, "=HYPERLINK(1)")
    play_room(client, pid)
    other, _ = new_player()
    other.post("/api/join", json={"code": session["session_code"], "display_name": "Ștefan Țânțar"})
    reply = teacher.get(f"/api/sessions/{session['id']}/export.csv")
    assert reply.status_code == 200 and reply.content.startswith(b"\xef\xbb\xbf")
    assert session["session_code"] in reply.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(reply.content.decode("utf-8-sig")), delimiter=";"))
    assert rows[0][:3] == ["PIN", "Mod", "Nume afișat"] and rows[0][3].startswith("Camera 1: ")
    by_name = {row[2]: row for row in rows[1:]}
    mine = by_name["'=HYPERLINK(1)"]  # formula este neutralizată
    assert mine[0] == f'="{pin}"' and mine[1] == "Anonim" and mine[3] == "40" and mine[4] == ""
    assert "1 din 3" in mine and by_name["Ștefan Țânțar"][3] == ""
    assert TestClient(app).get(f"/api/sessions/{session['id']}/export.csv").status_code == 401


def test_projector_counts_without_names(teacher):
    session, client, pid, _ = join(teacher, "Unu")
    second, _ = new_player()
    second.post("/api/join", json={"code": session["session_code"], "display_name": "Doi"})
    play_room(client, pid)
    live = teacher.get(f"/api/sessions/{session['id']}/live").json()
    assert [room["count"] for room in live["class_map"]] == [1, 1, 0] and live["escaped"] == 0
    for _ in range(2):
        play_room(client, pid)
    live = teacher.get(f"/api/sessions/{session['id']}/live").json()
    assert [room["count"] for room in live["class_map"]] == [1, 0, 0] and live["escaped"] == 1
    page = teacher.get(f"/sesiuni/{session['id']}/proiector")
    assert page.status_code == 200 and "projector.js" in page.text
    assert TestClient(app).get(f"/sesiuni/{session['id']}/proiector", follow_redirects=False).status_code == 303


def test_behind_a_tls_proxy(teacher, monkeypatch):
    import config

    plain = TestClient(app).post("/api/player/new")
    assert "secure" not in plain.headers["set-cookie"].lower()
    proxied = TestClient(app).post("/api/player/new", headers={"X-Forwarded-Proto": "https"})
    cookie = proxied.headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie

    monkeypatch.setattr(config, "PUBLIC_BASE_URL", "https://joc.exemplu.ro")
    session = launch(teacher)
    live = teacher.get(f"/api/sessions/{session['id']}/live").json()
    assert live["join_url"] == f"https://joc.exemplu.ro/intra?cod={session['session_code']}" and not live["warning"]


def test_room_with_own_clues_gets_no_chest_on_upgrade(teacher):
    """Cifrul demo nu s-ar putea deduce din probele scrise de autor."""
    from sqlalchemy import select

    from database import SessionLocal
    from models import Mission, Room

    with SessionLocal() as db:
        room = db.scalar(
            select(Room).join(Mission).where(Mission.is_template.is_(True), Room.title == "Recepția hotelului: rezolvare de probleme")
        )
        shipped = (room.clues_json, room.chest_puzzle_json)
        room.clues_json, room.chest_puzzle_json = [{"kind": "note", "title": "A mea", "body": "text"}], None
        db.commit()
        assert seed.upgrade_demo_content() == 1
        db.refresh(room)
        assert room.chest_puzzle_json == {} and room.clues_json[0]["title"] == "A mea"
        room.clues_json, room.chest_puzzle_json = shipped
        db.commit()


def test_games_played_before_chests_existed_show_no_chest_count(teacher):
    """Istoricul nu trebuie să arate „0 din 3” pentru cufere care nu existau."""
    player = next(p for p in teacher.get("/api/players").json() if p["pin"] == "1024")
    run = teacher.get(f"/api/players/{player['id']}/history").json()["runs"][0]
    report = teacher.get(f"/api/participants/{run['participant_id']}/report").json()
    assert report["safes"] == {"total": 0, "opened": 0, "cracked": 0} and report["bonus_badge"] == ""


def test_walkie_talkie_reaches_only_its_own_room(teacher):
    session, player, pid, _ = join(teacher, "Radio", category="corporate")
    other_session, other, other_pid, _ = join(teacher, "Vecin")
    url = f"/api/sessions/{session['id']}/broadcast"
    assert player.get(f"/api/play/{pid}/status").json() == {"status": "active", "broadcast": None}

    first = teacher.post(url, json={"message": "  Mai aveți\n 5 minute!  "}).json()
    assert first["id"] == 1 and first["message"] == "Mai aveți 5 minute!" and first["sent_at"].endswith("Z")
    second = teacher.post(url, json={"message": "<img src=x onerror=alert(1)>"}).json()
    assert second["id"] == 2
    seen = player.get(f"/api/play/{pid}/status").json()["broadcast"]
    assert seen["id"] == 2 and seen["message"] == "<img src=x onerror=alert(1)>" and seen["age_seconds"] < 60
    assert other.get(f"/api/play/{other_pid}/status").json()["broadcast"] is None
    assert teacher.get(f"/api/sessions/{session['id']}/live").json()["broadcast"]["id"] == 2

    for bad in ({"message": "   "}, {"message": "x" * 161}, {"message": "ok", "id": 9}, {}):
        assert teacher.post(url, json=bad).status_code == 422
    assert player.post(url, json={"message": "de la jucător"}).status_code == 401
    stranger = TestClient(app)
    stranger.post("/api/auth/register", json={
        "email": "altul-radio@example.com", "password": "parola-lunga", "full_name": "Alt Autor", "role_type": "hr"})
    assert stranger.post(url, json={"message": "intrus"}).status_code == 404

    teacher.post(f"/api/sessions/{session['id']}/status", json={"status": "completed"})
    assert teacher.post(url, json={"message": "prea târziu"}).status_code == 409
    assert player.get(f"/api/play/{pid}/status").json()["broadcast"] is None
    teacher.post(f"/api/sessions/{other_session['id']}/status", json={"status": "completed"})
