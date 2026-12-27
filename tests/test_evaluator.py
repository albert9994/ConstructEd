import pytest

import evaluator
import rubric_generator
import seed

EMAIL = {
    "language": "en",
    "min_words": 8,
    "required_structure": [
        {"label": "Salut", "terms": ["dear", "hello"], "position": "start"},
        {"label": "Încheiere", "terms": ["regards"], "position": "end"},
    ],
    "keywords_with_aliases": [{"concept": "Scuze", "terms": ["apologize", "sorry"], "weight": 80}],
    "negative_keywords": [{"term": "hey bro", "penalty_percent": 15}],
}


@pytest.mark.parametrize("word", ["apologize", "apologizing", "apologized", "Apologizes"])
def test_english_inflections_match(word):
    result = evaluator.evaluate_free_text(word, EMAIL, 20)
    assert result["matched_concepts"]


@pytest.mark.parametrize(
    "term,text",
    [
        ("verific", "Verificare în curs"),
        ("verificare", "eu verific acum"),
        ("îmi cer scuze", "IMI CER SCUZE!"),
        ("soluție", "am gasit solutia"),
        ("ne cerem scuze", "ne cerem sincer scuze"),
        ("nu am dat click", "Nu am dat click."),
    ],
)
def test_romanian_stems_and_diacritics(term, text):
    assert evaluator.find_term(evaluator.tokenize(text), term, "ro") >= 0


@pytest.mark.parametrize("text", ["veriga slabă", "verde crud", "scule de lucru"])
def test_no_false_positive_on_similar_words(text):
    for term in ("verific", "scuze"):
        assert evaluator.find_term(evaluator.tokenize(text), term, "ro") == -1


def test_full_marks_and_layers():
    text = "Dear team, I am writing because I want to apologize for the delay. Kind regards"
    result = evaluator.evaluate_free_text(text, EMAIL, 20)
    assert result["score"] == 20
    assert result["structure_check"]["max"] == 4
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
    for mission in (seed.LONDON, seed.CRISIS):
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
        ("Scrie un email către client despre întârziere.", "Bună ziua, ne cerem scuze pentru întârziere. Vă propunem o soluție până mâine la ora 12. Cu stimă, Dan"),
        ("Explică pe scurt fotosinteza.", "Plantele folosesc lumina soarelui, apa și dioxidul de carbon pentru a produce glucoză și oxigen."),
        ("Name the capital.", "Paris, France"),
    ],
)
def test_offline_generator_scores_its_own_ideal_answer_high(prompt, ideal):
    generated = rubric_generator.generate_rubric(prompt, ideal)
    assert generated["source"] == "local"
    result = evaluator.evaluate_free_text(ideal, generated["rubric"], 20)
    assert result["score"] == 20, result


def test_failed_llm_call_falls_back_to_local(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "cheie-falsa")

    def boom(*_args, **_kwargs):
        raise TimeoutError

    monkeypatch.setattr(rubric_generator.httpx, "post", boom)
    result = rubric_generator.generate_rubric("Scrie scuze clientului.", "Îmi cer scuze pentru întârziere, revin mâine.")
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
    content = '{"min_words": 5, "required_structure": [], "keywords_with_aliases": [{"concept": "Scuze", "terms": ["scuze"], "weight": 80}], "negative_keywords": []}'
    payload = (
        {"candidates": [{"content": {"parts": [{"text": content}]}}]}
        if provider == "gemini"
        else {"choices": [{"message": {"content": content}}]}
    )
    monkeypatch.setenv(f"{provider.upper()}_API_KEY", "cheie-test")
    monkeypatch.setattr(rubric_generator.httpx, "post", lambda *a, **k: _Reply(payload))
    result = rubric_generator.generate_rubric("Scrie scuze clientului.", "Îmi cer scuze pentru întârziere.")
    assert result["source"] == provider
    assert result["rubric"]["language"] == "ro"


@pytest.mark.parametrize("number, expected", [
    (0, "0 cuvinte"), (1, "1 cuvânt"), (2, "2 cuvinte"), (19, "19 cuvinte"),
    (20, "20 de cuvinte"), (100, "100 de cuvinte"), (101, "101 cuvinte"), (121, "121 de cuvinte"),
])
def test_romanian_agreement(number, expected):
    assert evaluator.count_ro(number, "cuvânt", "cuvinte") == expected


@pytest.mark.parametrize("score, opening", [
    (0, "Răspuns incomplet — nu ai atins încă ideile-cheie din cerință."),
    (1, "Ai prins câteva elemente, dar lipsesc idei esențiale."),
    (9.9, "Ai prins câteva elemente, dar lipsesc idei esențiale."),
    (10, "Direcție bună! Mai ai câteva detalii de consolidat."),
    (15.9, "Direcție bună! Mai ai câteva detalii de consolidat."),
    (16, "Răspuns solid și bine structurat!"),
    (20, "Răspuns solid și bine structurat!"),
])
def test_feedback_opening_follows_the_score(score, opening):
    assert evaluator._summary(score, 20, 5, [], [], [], []).startswith(opening)


def test_old_stored_feedback_is_reworded_at_display():
    stored = {
        "type": "free_text", "score": 0.0, "max_score": 20.0, "word_count": 1,
        "structure_check": {"score": 0, "max": 4, "checks": [
            {"label": "Cel puțin 30 cuvinte", "passed": False, "detail": "Ai scris 1 cuvinte."}]},
        "matched_concepts": [], "missed_concepts": [], "tone_traps_triggered": [],
        "human_readable_feedback": "Un început bun. Uite ce poți întări.",
    }
    shown = evaluator.present_feedback(stored, is_author_view=True)
    assert shown["structure_check"]["checks"][0] == {
        "label": "Cel puțin 30 de cuvinte", "passed": False, "detail": "A scris 1 cuvânt."}
    assert "Un început bun" not in shown["human_readable_feedback"]
    assert stored["structure_check"]["checks"][0]["detail"] == "Ai scris 1 cuvinte."  # originalul rămâne neatins
