"""Modele Pydantic pentru validarea intrărilor."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    ),
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------- autori ----------
def _password_bytes(value: str) -> str:
    if len(value.encode("utf-8")) > 72:  # limita bcrypt
        raise ValueError("Parola poate avea cel mult 72 de octeți.")
    return value


class RegisterIn(Strict):
    email: Email
    password: str = Field(min_length=8, max_length=72)
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    role_type: Literal["teacher", "hr"]

    _check = field_validator("password")(_password_bytes)


class LoginIn(Strict):
    email: Email
    password: str = Field(min_length=1, max_length=72)

    _check = field_validator("password")(_password_bytes)


# ---------- barem ----------
class StructureItem(BaseModel):
    label: Short
    terms: list[Term] = Field(default_factory=list, max_length=40)
    position: Literal["any", "start", "end"] = "any"
    pattern: Literal["number", "time"] | None = None
    enabled: bool = True


class Concept(BaseModel):
    concept: Short
    terms: list[Term] = Field(min_length=1, max_length=60)
    weight: float = Field(default=20, gt=0, le=100)
    enabled: bool = True


class NegativeKeyword(BaseModel):
    term: Term
    penalty_percent: float = Field(default=15, ge=0, le=100)
    warning: str = Field(default="", max_length=200)
    enabled: bool = True


class Rubric(BaseModel):
    language: Literal["ro", "en"] = "ro"
    ideal_answer: str = Field(default="", max_length=3000)
    min_words: int = Field(default=0, ge=0, le=300)
    structure_weight_percent: float = Field(default=20, ge=0, le=60)
    required_structure: list[StructureItem] = Field(default_factory=list, max_length=12)
    keywords_with_aliases: list[Concept] = Field(min_length=1, max_length=15)
    negative_keywords: list[NegativeKeyword] = Field(default_factory=list, max_length=60)
    # Cum se numește în poveste consola în care jucătorul scrie răspunsul (nu influențează scorul).
    channel_title: str = Field(default="", max_length=80)

    @model_validator(mode="after")
    def _needs_active_concept(self) -> "Rubric":
        if not any(concept.enabled for concept in self.keywords_with_aliases):
            raise ValueError("Baremul are nevoie de cel puțin un concept bifat.")
        return self


class RubricRequest(Strict):
    prompt_text: str = Field(min_length=5, max_length=3000)
    ideal_answer: str = Field(min_length=10, max_length=3000)
    language: Literal["auto", "ro", "en"] = "auto"


class RubricPreview(Strict):
    rubric: Rubric
    answer: str = Field(max_length=4000)
    points: int = Field(ge=1, le=100)


# ---------- misiuni ----------
class MissionIn(Strict):
    title: Short
    description: str = Field(default="", max_length=2000)
    category: Literal["education", "corporate"]
    estimated_minutes: int = Field(default=20, ge=1, le=240)


class Clue(Strict):
    """O probă din dosarul camerei. În `body`, un rând „Etichetă: valoare” apare ca un câmp de document."""

    kind: Literal["boarding_pass", "voucher", "tag", "email", "message", "policy", "note"] = "note"
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)]
    reveal_label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] = ""
    reveal_text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=800)] = ""

    @model_validator(mode="after")
    def _reveal_pair(self) -> "Clue":
        if not self.reveal_text:
            self.reveal_label = ""
        elif not self.reveal_label:
            self.reveal_label = "Inspectează detaliile"
        return self


class RoomIn(Strict):
    title: Short
    narrative_story: str = Field(default="", max_length=4000)
    passing_score_percent: int = Field(default=60, ge=0, le=100)
    hint_text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=600)] = ""
    clues: list[Clue] = Field(default_factory=list, max_length=3)

    def columns(self, *, only_sent: bool = False) -> dict:
        """Valorile pentru models.Room; la editare, câmpurile netrimise rămân neschimbate."""
        data = self.model_dump()
        if only_sent:  # doar la primul nivel: probele trimise își păstrează valorile implicite
            data = {key: value for key, value in data.items() if key in self.model_fields_set}
        if "clues" in data:
            data["clues_json"] = data.pop("clues")
        return data


class Option(Strict):
    id: str = Field(pattern=r"^[A-F]$")
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]


class QuestionIn(Strict):
    q_type: Literal["mcq", "true_false", "free_text"]
    prompt_text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=3000)]
    points: int = Field(ge=1, le=100)
    options: list[Option] | None = None
    correct_option_id: str | None = None
    rubric: Rubric | None = None
    explanation: str = Field(default="", max_length=1500)
    competency: str = Field(default="", max_length=60)

    @model_validator(mode="after")
    def _consistent(self) -> "QuestionIn":
        if self.q_type == "free_text":
            if self.rubric is None:
                raise ValueError("Întrebarea cu răspuns liber are nevoie de barem.")
            self.options, self.correct_option_id = None, None
            return self
        self.rubric = None
        if self.q_type == "true_false":
            self.options = [Option(id="A", text="Adevărat"), Option(id="B", text="Fals")]
        if not self.options or len(self.options) < 2:
            raise ValueError("Adaugă cel puțin două variante.")
        ids = [option.id for option in self.options]
        if len(ids) != len(set(ids)):
            raise ValueError("Variantele trebuie să aibă litere distincte.")
        if self.correct_option_id not in ids:
            raise ValueError("Alege varianta corectă.")
        return self


class MoveIn(Strict):
    direction: Literal["up", "down"]


# ---------- sesiuni și jucători ----------
class SessionIn(Strict):
    mission_id: int
    identity_mode: Literal["anonymous", "identified"]


class StatusIn(Strict):
    status: Literal["active", "paused", "completed"]


class PinIn(Strict):
    pin: str = Field(pattern=r"^[0-9]{4}$")


class KeyIn(Strict):
    key: str = Field(min_length=36, max_length=36)


class JoinIn(Strict):
    code: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=6, max_length=6)]
    display_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] = ""


class AnswerIn(Strict):
    question_id: int
    answer: str = Field(max_length=4000)


class AdvanceIn(Strict):
    room_index: int = Field(ge=0)
