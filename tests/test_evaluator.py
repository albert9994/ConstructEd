import pytest

import evaluator
import rubric_generator
import seed

EMAIL = {
    "language": "en",
    "min_words": 8,
    "required_structure": [
        {"label": "Greeting", "terms": ["dear", "hello"], "position": "start"},
        {"label": "Sign-off", "terms": ["regards"], "position": "end"},
    ],
    "keywords_with_aliases": [{"concept": "Apology", "terms": ["apologize", "sorry"], "weight": 80}],
    "negative_keywords": [{"term": "hey bro", "penalty_percent": 15}],
}


@pytest.mark.parametrize("word", ["apologize", "apologizing", "apologized", "Apologizes"])
def test_english_inflections_match(word):
    result = evaluator.evaluate_free_text(word, EMAIL, 20)
    assert result["matched_concepts"]


@pytest.mark.parametrize(
    "term,text",
    [
        ("review", "The booking is being reviewed"),
        ("apologise", "I APOLOGISED!"),
        ("did not click", "I didn't click it."),
        ("i am", "I'm on it."),
        ("email", "I sent an e-mail."),
        ("we apologise", "we sincerely apologise"),
    ],
)
def test_stems_contractions_and_phrases(term, text):
    assert evaluator.find_term(evaluator.tokenize(text), term) >= 0


@pytest.mark.parametrize("text", ["a very weak link", "the verge of panic", "sorrel soup"])
def test_no_false_positive_on_similar_words(text):
    for term in ("verify", "sorry"):
        assert evaluator.find_term(evaluator.tokenize(text), term) == -1


def test_full_marks_and_layers():
    text = "Dear team, I am writing because I want to apologize for the delay. Kind regards"
    result = evaluator.evaluate_free_text(text, EMAIL, 20)
    assert result["score"] == 20
    assert result["structure_check"]["max"] == 4
    assert result["concept_check"] == {"score": 16, "max": 16}
    assert result["tone_traps_triggered"] == []


def test_trap_penalises_and_warns():
    clean = evaluator.evaluate_free_text("Dear Ann, so sorry about all of this today. Regards", EMAIL, 20)
    rude = evaluator.evaluate_free_text("hey bro, so sorry about all of this today. Regards", EMAIL, 20)
    assert rude["tone_traps_triggered"][0]["term"] == "hey bro"
    assert rude["score"] < clean["score"]


def test_empty_answer_scores_zero_and_result_is_deterministic():
    assert evaluator.evaluate_free_text("   ", EMAIL, 20)["score"] == 0
    first = evaluator.evaluate_free_text("sorry, my mistake", EMAIL, 20)
    assert first == evaluator.evaluate_free_text("sorry, my mistake", EMAIL, 20)


def test_every_seeded_ideal_answer_gets_full_marks():
    for mission in (seed.LONDON, seed.CRISIS, seed.MUSEUM):
        for room in mission["rooms"]:
            for question in room["questions"]:
                if question["q_type"] == "free_text":
                    rubric = question["rubric_json"]
                    result = evaluator.evaluate_free_text(rubric["ideal_answer"], rubric, 20)
                    assert result["score"] == 20, (question["prompt_text"], result)


@pytest.mark.parametrize(
    "prompt,ideal",
    [
        ("Write an email asking to move the meeting.", "Dear Mr Smith, I am sorry, could you please reschedule our meeting to Friday at 10? Thank you."),
        ("Write an email to a client about a delay.", "Hello, we apologise for the delay. We propose a solution by 12 tomorrow. Best regards, Dan"),
        ("Explain photosynthesis briefly.", "Plants use sunlight, water and carbon dioxide to produce glucose and oxygen."),
        ("Name the capital.", "Paris, France"),
    ],
)
def test_offline_generator_scores_its_own_ideal_answer_high(prompt, ideal):
    generated = rubric_generator.generate_rubric(prompt, ideal)
    assert generated["source"] == "local"
    result = evaluator.evaluate_free_text(ideal, generated["rubric"], 20)
    assert result["score"] == 20, result


def test_failed_llm_call_falls_back_to_local(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")

    def boom(*_args, **_kwargs):
        raise TimeoutError

    monkeypatch.setattr(rubric_generator.httpx, "post", boom)
    result = rubric_generator.generate_rubric("Apologise to the client.", "I am sorry for the delay, I will reply tomorrow.")
    assert result["source"] == "local" and "gemini" in result["note"]


class _Reply:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


@pytest.mark.parametrize("provider", ["gemini", "openai"])
def test_llm_reply_is_validated_and_used(monkeypatch, provider):
    content = '{"min_words": 5, "required_structure": [], "keywords_with_aliases": [{"concept": "Apology", "terms": ["sorry"], "weight": 80}], "negative_keywords": []}'
    payload = (
        {"candidates": [{"content": {"parts": [{"text": content}]}}]}
        if provider == "gemini"
        else {"choices": [{"message": {"content": content}}]}
    )
    monkeypatch.setenv(f"{provider.upper()}_API_KEY", "test-key")
    monkeypatch.setattr(rubric_generator.httpx, "post", lambda *a, **k: _Reply(payload))
    result = rubric_generator.generate_rubric("Apologise to the client.", "I am sorry for the delay.")
    assert result["source"] == provider
    assert result["rubric"]["language"] == "en"


@pytest.mark.parametrize("number, expected", [(0, "0 words"), (1, "1 word"), (2, "2 words"), (121, "121 words")])
def test_word_counts_read_naturally(number, expected):
    assert evaluator.count_words(number) == expected


@pytest.mark.parametrize("score, opening", [
    (0, "Incomplete response: the key ideas in the brief are not there yet."),
    (1, "Some elements landed, but essential ideas are missing."),
    (9.9, "Some elements landed, but essential ideas are missing."),
    (10, "Right direction. A few details still need locking down."),
    (15.9, "Right direction. A few details still need locking down."),
    (16, "Solid, well-structured response."),
    (20, "Solid, well-structured response."),
])
def test_feedback_opening_follows_the_score(score, opening):
    assert evaluator._summary(score, 20, 5, [], [], [], []).startswith(opening)


def test_old_stored_feedback_is_reworded_at_display():
    stored = {
        "type": "free_text", "score": 0.0, "max_score": 20.0, "word_count": 1,
        "structure_check": {"score": 0, "max": 4, "checks": [
            {"label": "At least 30 words", "passed": False, "detail": "You wrote 1 words."}]},
        "matched_concepts": [], "missed_concepts": [], "tone_traps_triggered": [],
        "human_readable_feedback": "A good start.",
    }
    shown = evaluator.present_feedback(stored, is_author_view=True)
    assert shown["structure_check"]["checks"][0] == {
        "label": "At least 30 words", "passed": False, "detail": "The player wrote 1 word."}
    assert shown["concept_check"] == {"score": 0.0, "max": 16.0}  # saved before this layer was reported
    assert "A good start" not in shown["human_readable_feedback"]
    assert stored["structure_check"]["checks"][0]["detail"] == "You wrote 1 words."  # the stored original is untouched
