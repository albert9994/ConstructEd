"""Export a session to CSV, ready to open in a spreadsheet."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

import services
from models import LiveSession

# The BOM keeps accented names intact when Excel opens the file.
DELIMITER = ","


def _number(value: float) -> str:
    return f"{value:g}"


def _text(value: str) -> str:
    """A name starting with = + - @ would be run by Excel as a formula."""
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def _time(value: datetime | None) -> str:
    """Local time of the machine running the server (the database stores UTC)."""
    if value is None:
        return ""
    return value.replace(tzinfo=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")


def session_csv(session: LiveSession) -> bytes:
    rooms = session.mission.rooms
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=DELIMITER, lineterminator="\r\n")
    writer.writerow(
        ["PIN", "Mode", "Display name"]
        + [_text(f"Room {n}: {room.title}") for n, room in enumerate(rooms, start=1)]
        + ["Total score", "Max score", "Percent", "Badge", "Bonus badge", "Locks cracked", "Started", "Finished"]
    )
    mode = {"anonymous": "Anonymous", "identified": "Identified"}[session.identity_mode]
    for p in sorted(session.participants, key=lambda item: item.display_name.casefold()):
        by_question = {s.question_id: s.score_awarded for s in p.submissions}
        per_room = [
            _number(round(sum(by_question.get(q.id, 0) for q in room.questions), 1))
            if any(q.id in by_question for q in room.questions)
            else ""  # untouched room, not the same as a score of 0
            for room in rooms
        ]
        safes = services.safes(p)
        writer.writerow(
            [f'="{p.player.access_pin}"', mode, _text(p.display_name)]  # ="0042" keeps leading zeros
            + per_room
            + [
                _number(p.total_score),
                _number(p.max_possible_score),
                services.percent(p.total_score, p.max_possible_score),
                p.rank_badge or "",
                services.bonus_badge(p),
                f"{safes['opened']} of {safes['total']}" if safes["total"] else "",
                _time(p.started_at),
                _time(p.completed_at),
            ]
        )
    return buffer.getvalue().encode("utf-8-sig")
