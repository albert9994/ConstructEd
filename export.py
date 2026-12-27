"""Exportul unei sesiuni în CSV, gata de deschis în Excel cu setări românești."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

import services
from models import LiveSession

# Excel românesc folosește „;” ca separator și virgulă zecimală; BOM-ul păstrează diacriticele.
DELIMITER = ";"


def _number(value: float) -> str:
    return f"{value:g}".replace(".", ",")


def _text(value: str) -> str:
    """Un nume care începe cu = + - @ ar fi executat de Excel ca formulă."""
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def _time(value: datetime | None) -> str:
    """Ora locală a calculatorului pe care rulează serverul (în bază e UTC)."""
    if value is None:
        return ""
    return value.replace(tzinfo=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")


def session_csv(session: LiveSession) -> bytes:
    rooms = session.mission.rooms
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=DELIMITER, lineterminator="\r\n")
    writer.writerow(
        ["PIN", "Mod", "Nume afișat"]
        + [_text(f"Camera {n}: {room.title}") for n, room in enumerate(rooms, start=1)]
        + ["Scor total", "Punctaj maxim", "Procent", "Badge", "Badge bonus", "Cufere deschise", "Început", "Terminat"]
    )
    mode = {"anonymous": "Anonim", "identified": "Identificat"}[session.identity_mode]
    for p in sorted(session.participants, key=lambda item: item.display_name.casefold()):
        by_question = {s.question_id: s.score_awarded for s in p.submissions}
        per_room = [
            _number(round(sum(by_question.get(q.id, 0) for q in room.questions), 1))
            if any(q.id in by_question for q in room.questions)
            else ""  # cameră neatinsă, diferit de scor 0
            for room in rooms
        ]
        safes = services.safes(p)
        writer.writerow(
            [f'="{p.player.access_pin}"', mode, _text(p.display_name)]  # ="0042" păstrează zerourile
            + per_room
            + [
                _number(p.total_score),
                _number(p.max_possible_score),
                services.percent(p.total_score, p.max_possible_score),
                p.rank_badge or "",
                services.bonus_badge(p),
                f"{safes['opened']} din {safes['total']}" if safes["total"] else "",
                _time(p.started_at),
                _time(p.completed_at),
            ]
        )
    return buffer.getvalue().encode("utf-8-sig")
