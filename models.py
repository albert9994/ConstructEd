"""Schema relațională."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base, utcnow


class Author(Base):
    __tablename__ = "authors"
    __table_args__ = (CheckConstraint("role_type IN ('teacher','hr')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    full_name: Mapped[str] = mapped_column(String(120))
    role_type: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(primary_key=True)
    player_uuid: Mapped[str] = mapped_column(String(36), unique=True)
    access_pin: Mapped[str] = mapped_column(String(4), unique=True)
    known_real_name: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    participations: Mapped[list[SessionParticipant]] = relationship(back_populates="player")


class Mission(Base):
    __tablename__ = "missions"
    __table_args__ = (CheckConstraint("category IN ('education','corporate')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(12))
    estimated_minutes: Mapped[int] = mapped_column(default=20)
    is_template: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    author: Mapped[Author] = relationship()
    rooms: Mapped[list[Room]] = relationship(
        back_populates="mission", cascade="all, delete-orphan", order_by="Room.order_index, Room.id"
    )


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(primary_key=True)
    mission_id: Mapped[int] = mapped_column(ForeignKey("missions.id", ondelete="CASCADE"), index=True)
    order_index: Mapped[int] = mapped_column(default=0)
    title: Mapped[str] = mapped_column(String(160))
    narrative_story: Mapped[str] = mapped_column(Text, default="")
    passing_score_percent: Mapped[int] = mapped_column(default=60)
    # NULL doar la camerele create înainte de această coloană; camerele noi au listă (posibil goală).
    clues_json: Mapped[list[dict[str, str]] | None] = mapped_column(JSON, default=list)
    hint_text: Mapped[str] = mapped_column(Text, default="", server_default="")
    hint_detail: Mapped[str] = mapped_column(Text, default="", server_default="")
    scene_key: Mapped[str] = mapped_column(String(20), default="", server_default="")
    # NULL = cameră creată înainte de cifru; {} = cameră fără cifru.
    chest_puzzle_json: Mapped[dict[str, str] | None] = mapped_column(JSON, default=dict)

    mission: Mapped[Mission] = relationship(back_populates="rooms")
    questions: Mapped[list[Question]] = relationship(
        back_populates="room", cascade="all, delete-orphan", order_by="Question.order_index, Question.id"
    )


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (CheckConstraint("q_type IN ('mcq','true_false','free_text')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"), index=True)
    order_index: Mapped[int] = mapped_column(default=0)
    q_type: Mapped[str] = mapped_column(String(12))
    prompt_text: Mapped[str] = mapped_column(Text)
    points: Mapped[int] = mapped_column(default=10)
    options_json: Mapped[list[dict[str, str]] | None] = mapped_column(JSON)
    correct_option_id: Mapped[str | None] = mapped_column(String(8))
    rubric_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    explanation: Mapped[str] = mapped_column(Text, default="")
    competency: Mapped[str] = mapped_column(String(60), default="")

    room: Mapped[Room] = relationship(back_populates="questions")


class LiveSession(Base):
    __tablename__ = "live_sessions"
    __table_args__ = (
        CheckConstraint("identity_mode IN ('anonymous','identified')"),
        CheckConstraint("status IN ('active','paused','completed')"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    mission_id: Mapped[int] = mapped_column(ForeignKey("missions.id", ondelete="RESTRICT"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id", ondelete="CASCADE"), index=True)
    session_code: Mapped[str] = mapped_column(String(6), unique=True)
    identity_mode: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(10), default="active")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column()
    # Ultimul mesaj „walkie-talkie” al organizatorului; id-ul crește la fiecare trimitere.
    broadcast_text: Mapped[str] = mapped_column(Text, default="", server_default="")
    broadcast_id: Mapped[int] = mapped_column(default=0, server_default="0")
    broadcast_at: Mapped[datetime | None] = mapped_column()

    mission: Mapped[Mission] = relationship()
    participants: Mapped[list[SessionParticipant]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class SessionParticipant(Base):
    __tablename__ = "session_participants"
    __table_args__ = (
        UniqueConstraint("session_id", "player_id"),
        UniqueConstraint("session_id", "display_name_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("live_sessions.id", ondelete="CASCADE"), index=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"), index=True)
    display_name: Mapped[str] = mapped_column(String(80))
    display_name_key: Mapped[str] = mapped_column(String(80))
    current_room_index: Mapped[int] = mapped_column(default=0)
    total_score: Mapped[float] = mapped_column(default=0.0)
    max_possible_score: Mapped[float] = mapped_column(default=0.0)
    rank_badge: Mapped[str | None] = mapped_column(String(60))
    # Explorarea pe camere: {"<room_id>": {"seen": [], "flipped": [], "revealed": [], "open": bool, "helped": bool}}
    progress_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime] = mapped_column(default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column()

    session: Mapped[LiveSession] = relationship(back_populates="participants")
    player: Mapped[Player] = relationship(back_populates="participations")
    submissions: Mapped[list[Submission]] = relationship(
        back_populates="participant", cascade="all, delete-orphan"
    )


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (UniqueConstraint("participant_id", "question_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    participant_id: Mapped[int] = mapped_column(
        ForeignKey("session_participants.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="RESTRICT"), index=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="RESTRICT"), index=True)
    submitted_answer: Mapped[str] = mapped_column(Text)
    score_awarded: Mapped[float] = mapped_column(default=0.0)
    max_score: Mapped[float] = mapped_column(default=0.0)
    is_passed: Mapped[bool] = mapped_column(default=False)
    feedback_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    submitted_at: Mapped[datetime] = mapped_column(default=utcnow)

    participant: Mapped[SessionParticipant] = relationship(back_populates="submissions")
    question: Mapped[Question] = relationship()
