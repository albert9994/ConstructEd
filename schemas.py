"""Pydantic models that validate every input."""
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


# ---------- authors ----------
def _password_bytes(value: str) -> str:
    if len(value.encode("utf-8")) > 72:  # bcrypt limit
        raise ValueError("The password can be at most 72 bytes long.")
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


# ---------- rubric ----------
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
    language: Literal["en"] = "en"  # the engine grades English
    ideal_answer: str = Field(default="", max_length=3000)
    min_words: int = Field(default=0, ge=0, le=300)
    structure_weight_percent: float = Field(default=20, ge=0, le=60)
    required_structure: list[StructureItem] = Field(default_factory=list, max_length=12)
    keywords_with_aliases: list[Concept] = Field(min_length=1, max_length=15)
    negative_keywords: list[NegativeKeyword] = Field(default_factory=list, max_length=60)
    # In-story name of the console the player types into (does not affect the score).
    channel_title: str = Field(default="", max_length=80)

    @field_validator("language", mode="before")
    @classmethod
    def _english_only(cls, value: object) -> str:
        return "en"  # older rubrics may name another language

    @model_validator(mode="after")
    def _needs_active_concept(self) -> "Rubric":
        if not any(concept.enabled for concept in self.keywords_with_aliases):
            raise ValueError("The rubric needs at least one enabled concept.")
        return self


class RubricRequest(Strict):
    prompt_text: str = Field(min_length=5, max_length=3000)
    ideal_answer: str = Field(min_length=10, max_length=3000)


class RubricPreview(Strict):
    rubric: Rubric
    answer: str = Field(max_length=4000)
    points: int = Field(ge=1, le=100)


# ---------- missions ----------
class MissionIn(Strict):
    title: Short
    description: str = Field(default="", max_length=2000)
    category: Literal["education", "corporate"]
    estimated_minutes: int = Field(default=20, ge=1, le=240)


SCENES = ("airport", "hotel", "lostproperty", "soc", "client", "boardroom", "gallery", "archive", "study")
Scene = Literal["", "airport", "hotel", "lostproperty", "soc", "client", "boardroom", "gallery", "archive", "study"]
# Which object shows up in the scene for a clue. "" = chosen from the clue kind.
Prop = Literal[
    "", "board", "pass", "suitcase", "keys", "voucher", "register", "shelf", "ticket", "phone",
    "email", "postit", "alerts", "message", "dossier", "history", "dashboard", "log", "memo",
]
ChestKind = Literal["briefcase", "safe", "locker", "terminal", "dossier", "channel"]


def _text(limit: int, minimum: int = 0):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=limit)]


class Chest(Strict):
    """The room's combination lock. The code stays on the server until it is cracked or requested as a last hint."""

    kind: ChestKind = "safe"
    title: _text(60, 1)
    code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9]{3,4}$")]
    riddle: _text(400) = ""
    hint_first: _text(300) = ""
    hint_second: _text(300) = ""
    secret_title: _text(60, 1)
    secret_text: _text(800, 1)


class Clue(Strict):
    """A piece of evidence. In `body`, a "Label: value" line is drawn as a document field."""

    kind: Literal["boarding_pass", "voucher", "tag", "email", "message", "policy", "note", "board", "log"] = "note"
    prop: Prop = ""
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)]
    reveal_label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] = ""
    reveal_text: _text(800) = ""  # [[fragment]] is highlighted in red
    back_text: _text(600) = ""  # if present, the document can be flipped
    back_label: _text(60) = ""
    priority: Literal["critical", "high", "routine"] = "routine"

    @model_validator(mode="after")
    def _reveal_pair(self) -> "Clue":
        if not self.reveal_text:
            self.reveal_label = ""
        elif not self.reveal_label:
            self.reveal_label = "Inspect the details"
        if not self.back_text:
            self.back_label = ""
        elif not self.back_label:
            self.back_label = "Flip it over"
        return self


class RoomIn(Strict):
    title: Short
    narrative_story: str = Field(default="", max_length=4000)
    passing_score_percent: int = Field(default=60, ge=0, le=100)
    hint_text: _text(600) = ""
    hint_detail: _text(600) = ""
    scene_key: Scene = ""
    clues: list[Clue] = Field(default_factory=list, max_length=3)
    chest: Chest | None = None

    def columns(self, *, only_sent: bool = False) -> dict:
        """Values for models.Room; when editing, fields that were not sent stay as they are."""
        data = self.model_dump()
        if only_sent:  # top level only: the clues that were sent keep their defaults
            data = {key: value for key, value in data.items() if key in self.model_fields_set}
        if "clues" in data:
            data["clues_json"] = data.pop("clues")
        if "chest" in data:
            data["chest_puzzle_json"] = data.pop("chest") or {}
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
                raise ValueError("A free-text question needs a rubric.")
            self.options, self.correct_option_id = None, None
            return self
        self.rubric = None
        if self.q_type == "true_false":
            self.options = [Option(id="A", text="True"), Option(id="B", text="False")]
        if not self.options or len(self.options) < 2:
            raise ValueError("Add at least two options.")
        ids = [option.id for option in self.options]
        if len(ids) != len(set(ids)):
            raise ValueError("Each option needs its own letter.")
        if self.correct_option_id not in ids:
            raise ValueError("Pick the correct option.")
        return self


class MoveIn(Strict):
    direction: Literal["up", "down"]


# ---------- mission files and wizard ----------
def _unknown_rubric_keys(rubric: object) -> list[str]:
    if not isinstance(rubric, dict):
        return []
    unknown = [key for key in rubric if key not in Rubric.model_fields]
    for field, model in (("required_structure", StructureItem), ("keywords_with_aliases", Concept), ("negative_keywords", NegativeKeyword)):
        items = rubric.get(field)
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict):
                unknown += [f"{field}.{key}" for key in item if key not in model.model_fields]
    return unknown


class ImportRoom(RoomIn):
    questions: list[QuestionIn] = Field(default_factory=list, max_length=20)

    @field_validator("questions", mode="before")
    @classmethod
    def _known_rubric_fields(cls, value: object) -> object:
        for question in value if isinstance(value, list) else []:
            if isinstance(question, dict) and (unknown := _unknown_rubric_keys(question.get("rubric"))):
                raise ValueError(f"Unknown field in the rubric: {unknown[0]}.")
        return value


class MissionFile(Strict):
    format: Literal["constructed-mission"]
    version: Literal[1]
    mission: MissionIn
    rooms: list[ImportRoom] = Field(min_length=1, max_length=10)


class WizardIn(Strict):
    category: Literal["education", "corporate"]
    topic: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=100)]
    level: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    tone: Literal["adventure", "mystery", "serious"] = "mystery"
    notions: str = Field(default="", max_length=2000)


# ---------- sessions and players ----------
class SessionIn(Strict):
    mission_id: int
    identity_mode: Literal["anonymous", "identified"]


class StatusIn(Strict):
    status: Literal["active", "paused", "completed"]


class BroadcastIn(Strict):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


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


class DiscoverIn(Strict):
    room_index: int = Field(ge=0)
    clue: int = Field(ge=0, le=2)
    action: Literal["seen", "flipped", "revealed", "flagged", "unflagged"] = "seen"


class ChestIn(Strict):
    room_index: int = Field(ge=0)
    code: str = Field(pattern=r"^[0-9]{3,4}$")


class ChestHelpIn(Strict):
    room_index: int = Field(ge=0)
