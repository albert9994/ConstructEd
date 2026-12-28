"""Realistic demo data. Runs automatically when the database is empty.

python seed.py            seed only if there is no account yet
python seed.py --reset    DELETE all data and seed again
"""
from __future__ import annotations

import secrets
import sys
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select

import config
import mission_io
import rubric_generator
import security
import services
from database import Base, SessionLocal, engine, init_db, utcnow
from models import Author, LiveSession, Mission, Question, Room, SessionParticipant
from schemas import Chest, Clue, MissionFile, Rubric

EN_GREET = rubric_generator.GREETINGS + ["excuse me"]
EN_CLOSE = rubric_generator.CLOSINGS + ["thank you very much", "many thanks", "thank you for your help", "yours sincerely"]


def concept(name: str, weight: int, *terms: str) -> dict:
    return {"concept": name, "weight": weight, "terms": list(terms)}


def structure(label: str, terms: list[str] | None = None, position: str = "any", pattern: str | None = None) -> dict:
    return {"label": label, "terms": terms or [], "position": position, "pattern": pattern}


def traps(*terms: str, warning: str) -> list[dict]:
    return [{"term": t, "penalty_percent": 15, "warning": warning.format(t)} for t in terms]


def rubric(min_words: int, ideal: str, items: list, concepts: list, negative: list) -> dict:
    return Rubric(
        min_words=min_words,
        ideal_answer=ideal,
        required_structure=items,
        keywords_with_aliases=concepts,
        negative_keywords=negative,
    ).model_dump()


def mcq(prompt: str, options: list[str], correct: str, explanation: str, competency: str) -> dict:
    return {
        "q_type": "mcq",
        "prompt_text": prompt,
        "points": 10,
        "options_json": [{"id": "ABCDEF"[i], "text": t} for i, t in enumerate(options)],
        "correct_option_id": correct,
        "explanation": explanation,
        "competency": competency,
    }


def true_false(prompt: str, is_true: bool, explanation: str, competency: str) -> dict:
    return {
        "q_type": "true_false",
        "prompt_text": prompt,
        "points": 10,
        "options_json": [{"id": "A", "text": "True"}, {"id": "B", "text": "False"}],
        "correct_option_id": "A" if is_true else "B",
        "explanation": explanation,
        "competency": competency,
    }


def free_text(prompt: str, data: dict, console: str, competency: str = "Written communication") -> dict:
    data = {**data, "channel_title": console}
    return {"q_type": "free_text", "prompt_text": prompt, "points": 20, "rubric_json": data, "competency": competency}


def clue(
    kind: str, title: str, body: str, reveal_label: str = "", reveal: str = "",
    back: str = "", back_label: str = "", prop: str = "", priority: str = "routine",
) -> dict:
    return Clue(
        kind=kind, title=title, body=body, reveal_label=reveal_label, reveal_text=reveal,
        back_text=back, back_label=back_label, prop=prop, priority=priority,
    ).model_dump()


def chest(kind: str, title: str, code: str, riddle: str, first: str, second: str, secret_title: str, secret: str) -> dict:
    return Chest(
        kind=kind, title=title, code=code, riddle=riddle, hint_first=first, hint_second=second,
        secret_title=secret_title, secret_text=secret,
    ).model_dump()


EN_RUDE = "“{}” lands as blunt or too casual with a member of staff you have never met."

LONDON = {
    "title": "Operation London Express",
    "description": "You touch down in London and nothing goes to plan. Talk your way through the airport, the hotel and lost property in clear, polite English while the clock runs.",
    "category": "education",
    "estimated_minutes": 20,
    "rooms": [
        {
            "title": "Heathrow: the missed connection",
            "story": "Terminal 5, 14:10. Your flight landed late and the Edinburgh connection has left without you. The speakers crackle:\n\n“Attention please. Passengers who have missed flight BA 412 to Edinburgh should go to the rebooking desk in Zone C.”",
            "questions": [
                mcq(
                    "What should you do after hearing the announcement?",
                    ["Run to the departure gate", "Go to the rebooking desk in Zone C", "Collect your bags and leave the airport", "Wait on the plane for instructions"],
                    "B",
                    "The announcement says “go to the rebooking desk in Zone C”.",
                    "Attention to detail",
                ),
                true_false(
                    "This sentence is correct: “I have missed my flight yesterday.”",
                    False,
                    "A finished moment (yesterday) takes the Past Simple: “I missed my flight yesterday.”",
                    "English grammar",
                ),
                free_text(
                    "You reach the rebooking desk. Write what you say to the agent: greet them, explain that you missed your flight to Edinburgh and politely ask to be rebooked.",
                    rubric(
                        20,
                        "Good afternoon. I am sorry to bother you, but I missed my flight BA 412 to Edinburgh because my first plane was delayed. Could you please rebook me on the next flight? Thank you very much for your help.",
                        [
                            structure("Greeting at the start", EN_GREET, "start"),
                            structure("Thanks or sign-off at the end", EN_CLOSE, "end"),
                            structure("A concrete detail (flight number or time)", [], pattern="number"),
                        ],
                        [
                            concept("Explains the problem", 25, "missed", "miss my flight", "delayed", "delay", "arrived late", "late"),
                            concept("Asks to be rebooked", 30, "rebook", "reschedule", "next flight", "another flight", "change my flight", "new ticket", "later flight"),
                            concept("Polite phrasing", 30, "could you", "would you", "may I", "would it be possible", "please", "I would like", "can I please"),
                            concept("Destination", 15, "Edinburgh", "my destination"),
                        ],
                        traps("hey", "gimme", "right now", "whatever", "you must", "your fault", "wanna", "gonna", warning=EN_RUDE),
                    ),
                    "Message to the rebooking agent",
                ),
            ],
        },
        {
            "title": "Front desk: the wrong booking",
            "story": "You reach the hotel. The receptionist smiles, but the screen shows something you never booked: a single room for one night. Your confirmation says a double room, three nights.",
            "questions": [
                mcq(
                    "Which is the most polite way to start explaining the problem?",
                    ["You made a mistake with my room.", "I'm afraid there seems to be a problem with my booking.", "This is wrong. Fix it.", "Why is my room like this?"],
                    "B",
                    "“I'm afraid there seems to be…” raises the problem without accusing anyone.",
                    "Register and politeness",
                ),
                true_false(
                    "The receptionist says: “We can give you a single room tonight and move you to a double tomorrow.” This means you get the room you booked tonight.",
                    False,
                    "Tonight you get a single room; the double only comes tomorrow.",
                    "Attention to detail",
                ),
                free_text(
                    "Write a polite complaint to the receptionist: say what is wrong with your booking, what you actually reserved and what solution you would like.",
                    rubric(
                        25,
                        "Good evening. I'm afraid there is a mistake with my booking. I reserved a double room for 3 nights, but your system shows a single room for one night. Could you please check my confirmation and correct it? Thank you.",
                        [
                            structure("Greeting at the start", EN_GREET, "start"),
                            structure("Thanks or sign-off at the end", EN_CLOSE, "end"),
                            structure("Exact details (number of nights or room type)", ["one night", "two nights", "three nights", "double", "single"], pattern="number"),
                        ],
                        [
                            concept("Flags the error", 25, "mistake", "error", "problem", "wrong", "incorrect", "issue", "not correct"),
                            concept("The booking", 25, "booking", "reservation", "reserved", "booked", "confirmation"),
                            concept("Asks for a fix", 30, "check", "correct", "fix", "solve", "solution", "change", "upgrade", "sort out"),
                            concept("Polite tone", 20, "please", "I'm afraid", "could you", "would you", "would it be possible", "I would appreciate"),
                        ],
                        traps("hey", "whatever", "stupid", "you are useless", "your fault", "you must", "right now", "shut up", warning=EN_RUDE),
                    ),
                    "Note to the front desk",
                ),
            ],
        },
        {
            "title": "Lost property: the last call",
            "story": "Last test. Your backpack is somewhere between the hotel and the Tube station. The lost property officer can only search if you describe it precisely. The office closes in minutes.",
            "questions": [
                mcq(
                    "The officer asks: “What does your bag look like?” Which answer has the natural adjective order?",
                    ["It's a small black leather backpack.", "It's a leather black small backpack.", "It's a black small backpack leather.", "It's a backpack small of black leather."],
                    "A",
                    "Natural order: size, colour, material, then the noun.",
                    "English grammar",
                ),
                true_false(
                    "This sentence is correct: “My luggages are missing.”",
                    False,
                    "“Luggage” is uncountable: “My luggage is missing.”",
                    "English grammar",
                ),
                free_text(
                    "Write a short lost property report: what you lost, what it looks like, what is inside, where and when you last had it, and how to contact you.",
                    rubric(
                        30,
                        "Hello, I lost a small black leather backpack with a red label. Inside there is a laptop and my documents. I last had it at Paddington station at about 9:30 this morning. Please call me on 07700 900123. Thank you.",
                        [
                            structure("Greeting at the start", EN_GREET, "start"),
                            structure("Thanks or sign-off at the end", EN_CLOSE, "end"),
                            structure("A useful number (time, phone or other)", [], pattern="number"),
                        ],
                        [
                            concept("The lost item", 20, "backpack", "rucksack", "bag", "suitcase", "luggage"),
                            concept("Description (colour, size, material)", 20, "black", "blue", "red", "brown", "green", "grey", "gray", "white", "small", "large", "big", "medium", "leather", "colour", "color", "brand", "label"),
                            concept("Contents", 20, "inside", "contains", "there is a laptop", "laptop", "passport", "documents", "clothes", "keys", "wallet", "books"),
                            concept("Where and when", 25, "station", "hotel", "underground", "tube", "train", "bus", "airport", "yesterday", "this morning", "this afternoon", "last night", "o'clock", "last had it", "left it"),
                            concept("Contact details", 15, "phone", "call me", "contact", "email", "reach me", "my number"),
                        ],
                        traps("hey", "whatever", "you lost", "your fault", "find it now", "asap", "stupid", warning=EN_RUDE),
                    ),
                    "Lost property form",
                ),
            ],
        },
    ],
}

BLAME = "“{}” shifts blame or raises the temperature. Stick to facts and your next move."
DRAMA = "“{}” reads as panic or blame. Leadership needs facts, impact and options."

CRISIS = {
    "title": "Red Monday: Incident Response",
    "description": "A spoofed executive email, a VIP client about to walk and a director who wants answers. Triage, de-escalate and brief under pressure, one decision at a time.",
    "category": "corporate",
    "estimated_minutes": 25,
    "rooms": [
        {
            "title": "Triage: the urgent email",
            "story": "Monday, 08:47. An email marked “URGENT and confidential” hits your inbox, signed by the Managing Director: approve a payment within 30 minutes. Your company's official domain is meridian.com. Work the evidence before you touch anything.",
            "questions": [
                mcq(
                    "What is the strongest verifiable red flag in this email?",
                    ["It arrived on a Monday morning", "The sender domain and the link are not the company's", "The message is short", "The director says he is in a meeting"],
                    "B",
                    "meridian-group-secure.co and login-verify.net do not belong to meridian.com. Urgency and secrecy make it worse.",
                    "Attention to detail",
                ),
                mcq(
                    "What is the correct first move?",
                    ["Open the link to see whether the page looks legitimate", "Reply to the email and ask for confirmation", "Do not click, and report the message to Security on the official channel", "Forward the email to colleagues to warn them"],
                    "C",
                    "No click, no reply, no forwarding. Report on the official channel; the payment request is verified separately.",
                    "Procedural judgement",
                ),
                free_text(
                    "Write your report to the Security team: what you received, which warning signs you spotted and what you have (and have not) done so far.",
                    rubric(
                        30,
                        "Hello, I am reporting a suspicious email received today at 08:47, apparently from the Managing Director. The sender uses the domain meridian-group-secure.co and the link leads to login-verify.net. It demands an urgent and confidential payment approval. I did not click the link and I did not reply. Kind regards, Ana",
                        [
                            structure("Greeting at the start", EN_GREET, "start"),
                            structure("Sign-off at the end", EN_CLOSE, "end"),
                            structure("A verifiable detail (time, deadline or address)", ["meridian-group-secure", "login-verify"], pattern="number"),
                        ],
                        [
                            concept("Flags the incident", 15, "reporting", "I want to report", "flagging", "I received", "I have received", "phishing", "suspicious email", "suspicious message", "fraud attempt"),
                            concept("Fake sender / domain", 20, "sender", "domain", "email address", "from the director", "Managing Director", "CEO", "spoofed", "lookalike"),
                            concept("Suspicious link", 20, "link", "URL", "website", "login page", "portal", "login-verify"),
                            concept("Pressure and secrecy", 20, "urgent", "urgency", "pressure", "30 minutes", "confidential", "secret", "secrecy", "discretion"),
                            concept("What you did / did not do", 25, "did not click", "have not clicked", "not clicked", "did not open", "have not opened", "did not reply", "have not replied", "did not enter", "did not approve", "have not approved", "I clicked", "I opened"),
                        ],
                        traps("not my problem", "no idea", "disaster", "panic", "not my job", "their fault", warning=BLAME),
                    ),
                    "Incident report to Security",
                ),
            ],
        },
        {
            "title": "Client on the line: Norvik wants out",
            "story": "09:30. Ms Marsh from Norvik Logistics, a VIP client, will cancel the contract: the order is five days late. Read her message and the service policy before you promise a thing.",
            "questions": [
                mcq(
                    "What can you promise her right now, within procedure?",
                    ["Delivery tomorrow morning, so she calms down", "A written update by a fixed time and a priority escalation of the case", "A 20% discount on the next invoice", "A full refund of the order"],
                    "B",
                    "Promise only what you control: ownership, escalation and a firm time for the update.",
                    "Procedural judgement",
                ),
                true_false(
                    "To keep the client, you may confirm compensation on the spot and ask for approval afterwards.",
                    False,
                    "Compensation is approved by the director before it is promised. A withdrawn promise costs more than a short wait.",
                    "Procedural judgement",
                ),
                free_text(
                    "Write the de-escalation email: show empathy, take ownership without blaming colleagues, and say clearly what happens next and by when.",
                    rubric(
                        40,
                        "Dear Ms Marsh, I understand your frustration and I am sorry for the delay. I take responsibility for your case and I have escalated it to Operations as a priority. By 15:00 today I will send you a written update with the delivery status and the next steps. Kind regards, Andrew",
                        [
                            structure("Greeting at the start", EN_GREET, "start"),
                            structure("Sign-off at the end", EN_CLOSE, "end"),
                        ],
                        [
                            concept("Empathy / Apology", 30, "I understand", "we understand", "sorry", "apologise", "apologize", "apologies", "regret", "frustration", "frustrating"),
                            concept("Ownership", 25, "I take responsibility", "we take responsibility", "my responsibility", "I am handling", "we are handling", "I have taken over", "taking ownership", "I own", "I will personally", "I am personally"),
                            concept("Next step", 25, "I will send", "I will update", "we will update", "I will call", "escalated", "escalating", "update you", "next step", "action plan", "written update"),
                            concept("Clear deadline", 20, "by today", "by tomorrow", "by end of day", "today", "tonight", "tomorrow", "within 24 hours", "deadline", "15:00", "3 pm"),
                        ],
                        traps("not my fault", "not our fault", "calm down", "warehouse fault", "carrier fault", "their fault", "not my problem", "overreacting", warning=BLAME),
                    ),
                    "Email to Ms Marsh",
                ),
            ],
        },
        {
            "title": "Boardroom: brief the director",
            "story": "11:15. Operations has an answer and the director wants it in a few lines. Pull the cause, the cost, the timeline and the stakes out of the evidence. The courier offer expires at 14:00.",
            "questions": [
                mcq(
                    "Which subject line is the most useful?",
                    ["URGENT!!! Huge problem with the client", "Norvik: order 5 days late, cancellation risk, decision needed by 14:00 today", "About this morning", "The warehouse messed up again"],
                    "B",
                    "Who, what happened, the risk and the decision needed, with a deadline. No drama, no culprits.",
                    "Executive summary",
                ),
                true_false(
                    "In an executive brief, an unconfirmed cause should be presented as certain, to show you are in control.",
                    False,
                    "Separate what is confirmed from what is still being checked. Invented certainty leads to bad decisions.",
                    "Executive summary",
                ),
                free_text(
                    "Write the executive brief: impact, cause, proposed fix (with the decision you need) and ETA.",
                    rubric(
                        35,
                        "Impact: the Norvik delivery is 5 days late and a EUR 180,000 contract is at risk. Cause: a confirmed blockage in the warehouse. Proposed fix: alternative transport at an extra cost of EUR 1,200; I need your approval. ETA: delivery within 48 hours of approval.",
                        [
                            structure("Concrete numbers (days, cost, hours)", [], pattern="number"),
                            structure("Asks explicitly for a decision or approval", ["approval", "approve", "decision", "decide", "sign off", "please confirm", "confirmation", "authorise", "authorize"]),
                        ],
                        [
                            concept("Impact", 30, "impact", "risk", "cancel", "cancellation", "contract", "loss", "affected", "delay", "late"),
                            concept("Cause", 20, "cause", "caused", "because", "due to", "blockage", "blocked", "outage", "failure", "root"),
                            concept("Proposed fix", 30, "solution", "propose", "proposed", "recommend", "alternative transport", "courier", "plan", "reroute", "fix", "remedy"),
                            concept("ETA / Timeline", 20, "ETA", "timeline", "within 48 hours", "48 hours", "expected", "delivery in", "by tomorrow", "deadline"),
                        ],
                        traps("disaster", "catastrophe", "panic", "chaos", "their fault", "warehouse fault", "incompetent", "not my fault", "messed up again", warning=DRAMA),
                    ),
                    "Brief to the director",
                    "Executive summary",
                ),
            ],
        },
    ],
}

TENSES = "“{}” mixes tenses: a finished moment takes the Past Simple, not the Present Perfect."
INFORMAL = "“{}” is too casual for a report to senior management."

MUSEUM = {
    "title": "The Vanished Manuscript",
    "description": "A fictional case: a manuscript on loan to the British Museum disappears overnight. Crack it in B1/B2 English with tenses, conditionals and a short formal report.",
    "category": "education",
    "estimated_minutes": 25,
    "rooms": [
        {
            "title": "The gallery: an empty case",
            "story": "Wednesday, 09:15. The case in the temporary exhibition is empty: the Ashcombe manuscript vanished overnight. The curator, Dr Eleanor Hartwell, shows you three traces.\n\n“Start with what happened, and when. Tenses matter.”",
            "questions": [
                mcq(
                    "Which sentence is correct?",
                    ["The manuscript has disappeared last night.", "The manuscript disappeared last night.", "The manuscript is disappear last night.", "The manuscript has been disappear last night."],
                    "B",
                    "“Last night” is a finished moment, so use the Past Simple: disappeared.",
                    "Present Perfect vs Past Simple",
                ),
                mcq(
                    "Complete: “I ______ here since 2019, and I ______ anything like this.”",
                    ["have worked / have never seen", "worked / never saw", "am working / never see", "work / did never see"],
                    "A",
                    "“Since 2019” and “up to now” connect past and present: Present Perfect both times.",
                    "Present Perfect vs Past Simple",
                ),
                free_text(
                    "Inspector Blake asks: “When did you last see the manuscript, and what have you noticed since then?” Answer with at least one Past Simple sentence (with a time) and one Present Perfect sentence.",
                    rubric(
                        25,
                        "I last saw the manuscript yesterday evening at 22:40, when I checked the case. Since then, I have noticed that the case is empty and somebody has opened it. I have not touched anything.",
                        [structure("A precise moment (time or day)", ["yesterday", "last night"], pattern="number")],
                        [
                            concept("Past Simple for the finished moment", 35, "saw", "checked", "locked", "closed", "left the", "it was there", "was in the case"),
                            concept("Present Perfect for the link to now", 35, "have noticed", "have seen", "has disappeared", "has opened", "have not touched", "have found", "has been", "has gone", "have not seen"),
                            concept("The precise moment", 15, "yesterday", "last night", "last evening", "this morning", "22:40"),
                            concept("The object and the case", 15, "manuscript", "case"),
                        ],
                        traps("have seen it yesterday", "has disappeared last night", "did not saw", "have saw", warning=TENSES),
                    ),
                    "Your statement to Inspector Blake",
                ),
            ],
        },
        {
            "title": "The archive: what if…",
            "story": "The trail leads to the archive reading room. Mr Finch, the conservator, worked here last night: the lamp is still on and three papers about humidity lie on the desk.",
            "questions": [
                mcq(
                    "Complete the rule: “If the humidity rises above 55%, we ______ the manuscript.”",
                    ["will move", "would have moved", "moved", "moving"],
                    "A",
                    "First conditional: if + present, then will + verb. It fits real, possible situations.",
                    "Conditionals",
                ),
                true_false(
                    "“If Finch had left the manuscript in the case, the ink would have been damaged.” This means the ink was damaged.",
                    False,
                    "The third conditional is about what did not happen: Finch did not leave it there, so the ink survived.",
                    "Conditionals",
                ),
                free_text(
                    "Write to Dr Hartwell: what probably happened and what to do next. Use one “If … had …, … would have …” sentence and one “If …, … will …” sentence.",
                    rubric(
                        30,
                        "Dear Dr Hartwell, Mr Finch probably moved the manuscript to Room 9 because the humidity was too high. If he had left it in the case, the ink would have been damaged. If we check Room 9 now, we will find it in the climate box. Kind regards, Alex",
                        [structure("Greeting at the start", EN_GREET, "start"), structure("Sign-off at the end", EN_CLOSE, "end")],
                        [
                            concept("Third conditional (what would have happened)", 30, "would have", "would not have", "might have", "could have"),
                            concept("First conditional (what happens next)", 30, "will find", "will check", "will be", "we will", "you will", "it will", "will see"),
                            concept("The cause", 20, "humidity", "too high", "moisture", "because"),
                            concept("Where it is", 20, "Room 9", "climate box", "moved the manuscript", "moved it"),
                        ],
                        traps("would had", "if he would have", "will found", "whatever", warning="“{}” is not a correct form in this message."),
                    ),
                    "Message to Dr Hartwell",
                ),
            ],
        },
        {
            "title": "The curator's office: the formal report",
            "story": "The manuscript is in the climate box in Room 9. The exhibition opens at 10:00 and the Director wants a short formal report first. The folder with the official letterhead has a lock of its own.",
            "questions": [
                mcq(
                    "Which sentence belongs in a formal report?",
                    ["We found the thing, all good!", "I am pleased to inform you that the manuscript has been located.", "So yeah, it is back.", "Found it. Relax."],
                    "B",
                    "“I am pleased to inform you that…” and the passive “has been located” keep the register formal.",
                    "Formal register",
                ),
                true_false(
                    "A British formal letter that begins “Dear Sir or Madam” usually ends with “Yours faithfully”.",
                    True,
                    "No name at the start: “Yours faithfully”. With a name (Dear Mr Grey): “Yours sincerely”.",
                    "Formal register",
                ),
                free_text(
                    "Write the short formal report to the Director: what happened last night, what the situation is now and the next step. Greet and sign off formally.",
                    rubric(
                        35,
                        "Dear Director, I am writing to inform you that the humidity in the gallery rose sharply last night and Mr Finch moved the manuscript to Room 9. We have now located it and it has not been damaged. We will return it to the case before the exhibition opens at 10:00. Yours sincerely, Alex",
                        [
                            structure("Formal greeting at the start", ["dear"], "start"),
                            structure("Formal sign-off at the end", ["yours sincerely", "yours faithfully", "kind regards", "best regards", "sincerely"], "end"),
                            structure("A concrete detail (time or room)", [], pattern="number"),
                        ],
                        [
                            concept("Opens by informing", 20, "to inform you", "I am writing to", "I would like to report", "I am pleased to"),
                            concept("What happened (Past Simple)", 25, "rose", "moved", "disappeared", "last night", "was missing"),
                            concept("The situation now (Present Perfect)", 30, "have located", "have now located", "has been located", "has not been damaged", "have found", "has been found", "is safe"),
                            concept("Next step", 25, "will return", "will place", "will put", "next step", "we will", "we plan to", "we shall"),
                        ],
                        traps("hey", "gonna", "wanna", "all good", "no worries", "yeah", warning=INFORMAL),
                    ),
                    "Formal report to the Director",
                ),
            ],
        },
    ],
}

# The file of every demo room: scenery, evidence (in scene order), two hints and the combination lock.
# The code can be worked out from that room's evidence alone. [[...]] is highlighted in red.
DOSSIERS = {
    "The gallery: an empty case": {
        "scene": "gallery",
        "hint": "Check the backs of the papers: one document tells you how the code is built.",
        "hint_detail": "In your statement: when you last saw the manuscript (Past Simple + time) and what you have noticed since (have / has + participle).",
        "clues": [
            clue("log", "Night register",
                 "22:05  Gallery lights off\n22:40  Last check: manuscript in the case\n06:50  Case found empty",
                 reveal_label="Which tense do you need?",
                 reveal="The guard [[saw]] it at 22:40 (finished moment).\nThe manuscript [[has disappeared]] (the result is visible now).",
                 prop="register", priority="critical"),
            clue("voucher", "Display case label",
                 "Exhibit: Ashcombe Manuscript\nCase: 17\nLoan: private collection\nOn display since: Monday", prop="voucher"),
            clue("email", "Curator's email",
                 "From: Dr E. Hartwell\nSubject: Urgent\nI have looked everywhere. The case was locked when I left.",
                 back="P.S. “The spare case opens with the hour of the last check, then the case number.”",
                 back_label="Read the postscript", prop="email", priority="high"),
        ],
        "chest": chest("safe", "The spare display case", "2217",
                       "A spare case with four wheels. The overnight access list is inside.",
                       "The curator's email has one more hidden line.",
                       "The hour of the last check in the register, then the case number.",
                       "Access list",
                       "22:45  Mr Finch (conservator), badge in\n23:10  Mr Finch, badge out\nHe went to the archive reading room."),
    },
    "The archive: what if…": {
        "scene": "archive",
        "hint": "Compare the conservation rule with what the sensor measured last night.",
        "hint_detail": "Your message needs: a greeting, “If he had…, it would have…”, “If we…, we will…” and a sign-off.",
        "clues": [
            clue("policy", "Conservation rules",
                 "If the humidity rises above 55%, move paper items to Room 9.\nIf an alarm fails, call security first.",
                 reveal_label="Which conditional is this?",
                 reveal="[[First conditional]]: if + present, then will or an imperative.", prop="dossier"),
            clue("log", "Sensor journal",
                 "21:30  Humidity 48%\n22:45  Humidity 68%: alarm\n22:50  Alarm fault, no call sent", prop="log",
                 priority="critical"),
            clue("note", "Finch's note",
                 "Room 9. Drawer 4.\nI would have called you if my phone had worked.",
                 back="“My locker: the room, the drawer, then the first digit of the humidity at the alarm.”",
                 back_label="Turn the note over", prop="postit", priority="high"),
        ],
        "chest": chest("locker", "The conservator's locker", "946",
                       "Finch keeps his work sheet in here. Three wheels.",
                       "Finch's note has something written on the back.",
                       "Room and drawer from the note, then the first digit of the humidity at the alarm.",
                       "Intervention sheet",
                       "22:50: I moved the manuscript to the climate box in Room 9.\nIf I had left it in the case, the ink would have been damaged."),
    },
    "The curator's office: the formal report": {
        "scene": "study",
        "hint": "The Director wants facts, not excitement: no “Hey” and no slang.",
        "hint_detail": "The report: Dear…, what happened (Past Simple), the situation now (Present Perfect), next step (will), Yours sincerely.",
        "clues": [
            clue("note", "Memo from the Director",
                 "Report needed before opening.\nOpening time: 10:00\nKeep it formal: no slang.",
                 reveal_label="Show useful phrases",
                 reveal="[[Dear Director,]]\n[[I am writing to inform you that]] …\n[[Yours sincerely,]]", prop="memo",
                 priority="critical"),
            clue("boarding_pass", "Exhibition ticket",
                 "Exhibition: Voices in Ink\nDoors open: 10:00\nGallery: 35",
                 back="“The folder: gallery number, then the opening hour (hour only).”",
                 back_label="Turn the ticket over", prop="ticket", priority="high"),
            clue("email", "Finch's draft",
                 "To: Director\nSubject: the thing\nHey, found it, all good now!! Gonna open as usual.",
                 reveal_label="What is wrong here?",
                 reveal="[[Hey]], [[all good]], [[Gonna]] and “!!” are too casual for a director.", prop="message"),
        ],
        "chest": chest("briefcase", "The curator's folder", "3510",
                       "The folder with the official letterhead. Four digits.",
                       "Check the back of the exhibition ticket.",
                       "The gallery number, then the hour the doors open (no minutes).",
                       "Report template",
                       "1. Dear Director,\n2. What happened (Past Simple)\n3. The situation now (Present Perfect)\n4. Next step (will)\n5. Yours sincerely"),
    },
    "Heathrow: the missed connection": {
        "scene": "airport",
        "hint": "Compare the times: when did your plane land, and when did the connection leave?",
        "hint_detail": "Your message needs: a greeting, the flight number, why you were late, a “Could you please…?” request and thanks.",
        "clues": [
            clue("board", "Departures board",
                 "13:55  BA 412  Edinburgh  DEPARTED\n16:20  BA 1446  Edinburgh  ON TIME\n16:45  BA 1390  Manchester  DELAYED",
                 prop="board", priority="high"),
            clue("boarding_pass", "Boarding pass",
                 "Flight: BA 412\nFrom: London Heathrow (LHR)\nTo: Edinburgh (EDI)\nDeparture: 13:55\nGate closes: 13:35\nSeat: 23C",
                 back="Scribbled in pen:\n“Briefcase = my seat (no letter), then the last two digits of the flight.”",
                 back_label="Turn the pass over", prop="pass", priority="critical"),
            clue("tag", "Tagged suitcase",
                 "Item: cabin suitcase\nArrived from: Bucharest (OTP)\nLanded: 13:50\nConnection: BA 412 to Edinburgh",
                 prop="suitcase"),
        ],
        "chest": chest("briefcase", "The diplomatic briefcase", "2312",
                       "A combination briefcase left by the desk. Someone wrote the code down in pen.",
                       "Did you turn every document over? One has writing on the back.",
                       "The seat number without its letter, then the last two digits of BA 412.",
                       "Rebooking card",
                       "Rebooking desk, Zone C. Agents help faster when you:\n1. greet them\n2. say which flight you missed and why\n3. ask with “Could you please…?”\n4. thank them"),
    },
    "Front desk: the wrong booking": {
        "scene": "hotel",
        "hint": "Put your voucher next to the reception record and compare them line by line.",
        "hint_detail": "Say what is wrong, what you actually booked (room type and number of nights) and which fix you want, politely.",
        "clues": [
            clue("note", "Key board",
                 "Room 204: single\nRoom 311: single\nRoom 507: double (last one)", prop="keys"),
            clue("voucher", "Booking voucher",
                 "Hotel: The Kingsway, London\nBooking reference: KW-58213\nRoom type: Double\nNights: 3\nBreakfast: included",
                 reveal_label="Compare with the record",
                 reveal="Voucher: [[3 nights, double room]]\nRecord: [[1 night, single room]]\nReference KW-58213 matches on both.",
                 back="Written by the travel agency:\n“Safe: nights booked, nights on the record, then the floor of the last double room (first digit).”",
                 back_label="Turn the voucher over", prop="voucher", priority="critical"),
            clue("board", "Record on the screen",
                 "Booking reference: KW-58213\nRoom type: Single\nNights: 1\nStatus: ready for check-in", prop="register",
                 priority="high"),
        ],
        "chest": chest("safe", "The reception safe", "315",
                       "The receptionist says the envelope with your booking is in the safe. Three wheels.",
                       "The agency left you a message on the back of the voucher.",
                       "Nights on the voucher, nights on the record, then the first digit of room 507.",
                       "The corrected envelope",
                       "Duty manager: “If a guest politely shows the confirmation, we correct the booking the same evening.”\nAsk for exactly this: a double room for 3 nights."),
    },
    "Lost property: the last call": {
        "scene": "lostproperty",
        "hint": "The officer searches by detail: what it looks like, what is inside, where and when you last had it.",
        "hint_detail": "Write: a greeting, the item with colour and material, the contents, station and time, your phone number, thanks.",
        "clues": [
            clue("tag", "Labelled shelf",
                 "Item: backpack\nMaterial: leather\nColour: black\nSize: small\nMark: red label on the strap\nOwner phone: 07700 900123",
                 prop="shelf", priority="high"),
            clue("boarding_pass", "Underground ticket",
                 "From: Paddington\nTime: 09:30\nDate: today\nZone: 1\nTicket: single",
                 back="“I left Paddington with the backpack on. Inside: laptop, passport copy, documents, house keys.”",
                 back_label="Turn the ticket over", prop="ticket"),
            clue("message", "Service phone",
                 "New voicemail: Lost Property desk\nDuration: 0:12",
                 reveal_label="Play the message (transcript)",
                 reveal="“Your locker opens with [[the time on your Tube ticket]], four digits.”", prop="phone",
                 priority="critical"),
        ],
        "chest": chest("locker", "The secure locker", "0930",
                       "Black items found today are locked in here. Four wheels.",
                       "The service phone has a voicemail.",
                       "The time on the Underground ticket, written as four digits.",
                       "Officer's form",
                       "Lost Property needs, in this order:\nWhat: object, colour, size, material\nInside: the contents\nWhere and when: station and time\nContact: your phone number"),
    },
    "Triage: the urgent email": {
        "scene": "soc",
        "hint": "Ignore the display name and read the address behind it. Check every domain letter by letter.",
        "hint_detail": "The report says: what you received and when, what is suspicious (sender, link, pressure) and what you did or did not do.",
        "clues": [
            clue("email", "Inbox: flagged email",
                 "From: Managing Director\nSubject: URGENT and confidential\nReceived: Monday, 08:47\n\nI am in a meeting, do not call me. Within the next 30 minutes, sign in to the portal and approve the payment. I am counting on your discretion.",
                 reveal_label="Show raw headers",
                 reveal="From: ceo@[[meridian-group-secure.co]]\nReply-To: office@[[ceo-corp-urgent.net]]\nThe “Company portal” button points to: http://portal-meridian.[[login-verify.net]]\nX-Incident-ID: [[SEC-4471]]",
                 prop="email", priority="critical"),
            clue("note", "Sticky note on the monitor",
                 "Official domain: meridian.com\nPayments: confirm by phone, number from the directory\nSuspicious messages: security@meridian.com",
                 back="“The reporting terminal asks for the incident ID. Digits only.”",
                 back_label="Peel it off and turn it over", prop="postit"),
            clue("log", "SOC alert panel",
                 "08:47  ALERT  external message using a director's name\n08:49  INFO   domain registered 2 days ago\n08:50  INFO   no click reported",
                 prop="alerts", priority="high"),
        ],
        "chest": chest("terminal", "Encrypted reporting terminal", "4471",
                       "The terminal wants the incident ID before it accepts your report.",
                       "The email's hidden header carries an identifier.",
                       "Open the email, press “Show raw headers” and take the digits from X-Incident-ID.",
                       "SOC report template",
                       "A complete report: what you received and at what time; the suspicious sender and link; the pressure (deadline, secrecy); what you did and what you did NOT do."),
    },
    "Client on the line: Norvik wants out": {
        "scene": "client",
        "hint": "Separate what you can promise on your own from what needs approval or a confirmation from Operations.",
        "hint_detail": "The email has: greeting, empathy, ownership (“I am handling this personally”), the next step with a firm time, sign-off.",
        "clues": [
            clue("message", "VIP escalation",
                 "From: Ms Marsh, Norvik Logistics (VIP client)\nReceived: today, 09:30\n\nOur delivery is 5 days late. If I do not get a serious answer today, we are cancelling the contract.",
                 prop="message", priority="critical"),
            clue("policy", "Service level policy",
                 "VIP client: same-day response\nYou may: confirm ownership, escalate as priority, promise an update at a fixed time\nCompensation: director approval only\nDelivery dates: only after Operations confirms them",
                 back="Note on the back:\n“Dossier PIN: last 3 digits of the order, followed by the number of days late.”",
                 back_label="Turn the sheet over", prop="dossier", priority="high"),
            clue("note", "Account history",
                 "Client since: 2021\nOrder: NL-7302\nContract: annual\nPrevious incident: closed after one call and a written update",
                 prop="history"),
        ],
        "chest": chest("dossier", "PIN-locked confidential file", "3025",
                       "The file holds what the director has already approved for Norvik.",
                       "Something is noted on the back of the policy sheet.",
                       "The last 3 digits of NL-7302, then the number of days late in the client's message.",
                       "Director's note",
                       "You may promise today: a priority escalation and a written update by 15:00. No compensation without approval."),
    },
    "Boardroom: brief the director": {
        "scene": "boardroom",
        "hint": "A director looks for three things: what is at stake, why it happened and what to decide, by when.",
        "hint_detail": "Four lines: Impact (figures), confirmed Cause, Fix with its cost and the approval you need, ETA.",
        "clues": [
            clue("board", "Incident dashboard",
                 "Client: Norvik Logistics\nDelay: 5 days\nContract: EUR 180,000 a year\nRisk: cancellation without a remediation plan",
                 prop="dashboard", priority="high"),
            clue("log", "Warehouse server errors",
                 "07:12  ERROR E-503  dispatch system unavailable\n07:14  ERROR E-503  order NL-7302 not dispatched\n11:15  INFO         Operations: warehouse blockage confirmed",
                 prop="log"),
            clue("voucher", "Executive memo: transport",
                 "Supplier: dedicated courier\nExtra cost: EUR 1,200\nDuration: 48 hours from approval\nOffer expires: today, 14:00",
                 back="“Boardroom channel: last two digits of the error code, then the hour the offer expires.”",
                 back_label="Turn the memo over", prop="memo", priority="critical"),
        ],
        "chest": chest("channel", "Secure boardroom channel", "0314",
                       "The direct line to the director. Four digits.",
                       "The executive memo has a note on the back.",
                       "Take “03” from E-503; the offer expires at 14.",
                       "How the director reads",
                       "Four lines. Impact. Cause (confirmed facts only). Fix, with its cost and the decision you need. ETA."),
    },
}

# Past runs (same order as the questions: 3 rooms x 3).
HISTORY = [
    {
        "mission": "london", "mode": "anonymous", "days_ago": 21, "code": "LDN7KQ",
        "players": {
            "1024": ("Battery", ["B", "A", "I miss my flight. Give me another flight to Edinburgh right now.",
                                 "A", "B", "My room is wrong. I booked double. Fix it.",
                                 "B", "B", "I lost my bag. It is black."]),
            "2048": ("Mouse", ["B", "B", "Hello, I missed my flight. Can you help me with another flight please?",
                               "B", "A", "Hello, there is a problem with my booking. I have a double room. Please check it.",
                               "A", "A", "Hello, I lost my black bag at the station. My phone is inside. Thank you."]),
        },
    },
    {
        "mission": "london", "mode": "identified", "days_ago": 14, "code": "LDN4MX",
        "players": {
            "1024": ("Alex Carter", ["B", "B", "Hello, I am sorry, I missed my flight to Edinburgh because of a delay. Could you please put me on the next flight? Thank you.",
                                     "B", "B", "Good evening. I'm afraid there is a mistake with my booking. I reserved a double room for 3 nights. Could you check it please? Thank you.",
                                     "A", "A", "Hello, I lost a small black backpack at the station this morning. There is a laptop inside. Thank you."]),
            "2048": ("Maya Bennett", ["B", "B", "Good afternoon. I'm sorry to bother you, but I missed flight BA 412 to Edinburgh because my plane was delayed. Could you please rebook me on the next flight? Thank you very much.",
                                      "B", "B", "Good evening. I'm afraid there seems to be a problem with my booking. I reserved a double room for 3 nights, but I see a single room. Could you please correct it? Thank you.",
                                      "A", "B", "Hello, I lost a small blue backpack with a white label. Inside there are my documents and keys. I last had it on the train at 9:30. Please call me on 07700 900456. Thank you."]),
        },
    },
    {
        "mission": "crisis", "mode": "anonymous", "days_ago": 6, "code": "CRZ9WT",
        "players": {
            "1024": ("Keyboard", ["B", "C", "Hello, I received a suspicious email from the director with a strange link. I did not click. Thanks",
                                  "B", "A", "Hello, we are sorry for the delay. It is not my fault, the warehouse messed up. We will get back to you tomorrow. Regards",
                                  "B", "B", "Impact: the client wants to cancel. The cause is a blockage in the warehouse. I propose alternative transport, EUR 1,200, and request approval."]),
            "2048": ("Stylus", ["B", "C", "Hello, I am reporting a suspicious email received at 08:47. The sender has a fake domain and the link goes to another website. It demands an urgent payment. I did not click and I did not reply. Kind regards",
                                "B", "B", "Dear Ms Marsh, I understand the situation and I am sorry for the delay. I take responsibility for your case and I have escalated it as a priority. I will send you an update by 15:00 today. Kind regards",
                                "B", "B", "Impact: a 5 day delay and a risk of cancellation of the EUR 180,000 contract. Cause: warehouse blockage. Proposed fix: alternative transport, cost EUR 1,200, I need your approval. ETA: 48 hours."]),
        },
    },
]

PLAYER_PINS = ("1024", "2048")


def build_mission(author_id: int, spec: dict) -> Mission:
    mission = Mission(
        author_id=author_id,
        title=spec["title"],
        description=spec["description"],
        category=spec["category"],
        estimated_minutes=spec["estimated_minutes"],
        is_template=True,
    )
    for room_index, room_spec in enumerate(spec["rooms"]):
        dossier = DOSSIERS[room_spec["title"]]
        room = Room(
            order_index=room_index, title=room_spec["title"], narrative_story=room_spec["story"],
            passing_score_percent=60, clues_json=dossier["clues"], hint_text=dossier["hint"],
            hint_detail=dossier["hint_detail"], scene_key=dossier["scene"], chest_puzzle_json=dossier["chest"],
        )
        room.questions = [Question(order_index=i, **q) for i, q in enumerate(room_spec["questions"])]
        mission.rooms.append(room)
    return mission


def _seed_history(db, author: Author, missions: dict[str, Mission]) -> None:
    players = {pin: services.create_player(db, pin=pin) for pin in PLAYER_PINS}

    for run in HISTORY:
        mission = missions[run["mission"]]
        start = utcnow() - timedelta(days=run["days_ago"])
        session = LiveSession(
            mission_id=mission.id, author_id=author.id, session_code=run["code"],
            identity_mode=run["mode"], status="active", created_at=start,  # closed after the answers
        )
        db.add(session)
        db.flush()
        questions = [(room, q) for room in mission.rooms for q in room.questions]
        for pin, (display_name, answers) in run["players"].items():
            participant = SessionParticipant(
                session_id=session.id,
                player_id=players[pin].id,
                display_name=display_name,
                display_name_key=display_name.casefold(),
                current_room_index=len(mission.rooms) - 1,
                max_possible_score=services.mission_max_score(mission),
                started_at=start,
            )
            db.add(participant)
            db.flush()
            for (room, question), answer in zip(questions, answers, strict=True):
                submission = services.submit_answer(db, participant, question, room, answer)
                submission.submitted_at = start + timedelta(minutes=2)
            db.refresh(participant)
            services.finish_participant(participant)
            participant.completed_at = start + timedelta(minutes=18)
        session.status, session.ended_at = "completed", start + timedelta(minutes=30)
        db.commit()


SPECS = (("london", LONDON), ("crisis", CRISIS), ("museum", MUSEUM))

HACKATHON_DIR = config.BASE_DIR / "content" / "hackathon_scenarios"
HACKATHON_FILES = (
    ("capstone", HACKATHON_DIR / "02_five_minute_demo_classroom_crisis.json"),
    ("breach", HACKATHON_DIR / "01_zero_hour_breach_corporate.json"),
)


def _load_hackathon_file(path: Path) -> MissionFile:
    return mission_io.parse_file(path.read_bytes())


def _spec_from_file(data: MissionFile) -> dict:
    """Expose a JSON MissionFile in the same dict shape used by SPECS and tests."""
    return {
        "title": data.mission.title,
        "description": data.mission.description,
        "category": data.mission.category,
        "estimated_minutes": data.mission.estimated_minutes,
        "rooms": [
            {
                "title": r.title,
                "story": r.narrative_story,
                "passing_score_percent": r.passing_score_percent,
                "hint_text": r.hint_text,
                "hint_detail": r.hint_detail,
                "scene_key": r.scene_key,
                "clues": [c.model_dump() for c in r.clues],
                "chest": r.chest.model_dump() if r.chest else None,
                "questions": [
                    {
                        "q_type": q.q_type,
                        "prompt_text": q.prompt_text,
                        "points": q.points,
                        "options_json": [o.model_dump() for o in q.options] if q.options else None,
                        "correct_option_id": q.correct_option_id,
                        "rubric_json": q.rubric.model_dump() if q.rubric else None,
                        "explanation": q.explanation,
                        "competency": q.competency.strip(),
                    }
                    for q in r.questions
                ],
            }
            for r in data.rooms
        ],
    }


HACKATHON_MODELS: dict[str, MissionFile] = {
    key: _load_hackathon_file(path) for key, path in HACKATHON_FILES if path.exists()
}
CAPSTONE: dict = _spec_from_file(HACKATHON_MODELS["capstone"])
BREACH: dict = _spec_from_file(HACKATHON_MODELS["breach"])
ALL_SPECS = (("capstone", CAPSTONE), ("breach", BREACH), *SPECS)

for _spec in (CAPSTONE, BREACH):
    for _room in _spec["rooms"]:
        DOSSIERS[_room["title"]] = {
            "scene": _room["scene_key"],
            "hint": _room["hint_text"],
            "hint_detail": _room["hint_detail"],
            "clues": _room["clues"],
            "chest": _room["chest"],
        }


def build_mission_from_file(author_id: int, data: MissionFile, *, is_template: bool = True) -> Mission:
    mission = Mission(author_id=author_id, is_template=is_template, **data.mission.model_dump())
    for room_index, spec in enumerate(data.rooms):
        columns = spec.columns()
        columns.pop("questions")
        room = Room(order_index=room_index, **columns)
        for index, q in enumerate(spec.questions):
            room.questions.append(
                Question(
                    order_index=index,
                    q_type=q.q_type,
                    prompt_text=q.prompt_text,
                    points=q.points,
                    options_json=[o.model_dump() for o in q.options] if q.options else None,
                    correct_option_id=q.correct_option_id,
                    rubric_json=q.rubric.model_dump() if q.rubric else None,
                    explanation=q.explanation,
                    competency=q.competency.strip(),
                )
            )
        mission.rooms.append(room)
    return mission


def _demo_author() -> Author:
    return Author(
        email=config.DEMO_EMAIL, password_hash=security.hash_password(config.DEMO_PASSWORD),
        full_name="Demo Facilitator", role_type="teacher",
    )


def _add_templates(db, author: Author) -> dict[str, Mission]:
    db.add(author)
    db.flush()
    missions: dict[str, Mission] = {
        key: build_mission_from_file(author.id, model, is_template=True)
        for key, model in HACKATHON_MODELS.items()
    }
    for key, spec in SPECS:
        missions[key] = build_mission(author.id, spec)
    db.add_all(missions.values())
    db.commit()
    return missions


def seed_if_empty() -> bool:
    with SessionLocal() as db:
        if db.scalar(select(Author.id).limit(1)):
            return False
        if config.DEMO_MODE:
            author = _demo_author()
        else:  # no demo account: templates belong to a technical account nobody can sign in to
            author = Author(
                email="templates@constructed.local", password_hash=security.hash_password(secrets.token_urlsafe(32)),
                full_name="ConstructEd Templates", role_type="teacher",
            )
        missions = _add_templates(db, author)
        if config.DEMO_MODE:
            _seed_history(db, author, missions)
        return True


def ensure_demo_host() -> bool:
    """A database from an earlier version gets the demo account and its templates, so that
    Instant Demo works without deleting anything."""
    if not config.DEMO_MODE:
        return False
    with SessionLocal() as db:
        if db.scalar(select(Author.id).where(Author.email == config.DEMO_EMAIL)):
            return False
        _add_templates(db, _demo_author())
        return True


def ensure_hackathon_templates() -> int:
    """Add any missing hackathon JSON templates to the demo or templates author without touching existing data."""
    with SessionLocal() as db:
        owner = db.scalar(select(Author).where(Author.email == config.DEMO_EMAIL))
        if owner is None:
            owner = db.scalar(select(Author).where(Author.email == "templates@constructed.local"))
        if owner is None:
            return 0
        existing = set(
            db.scalars(
                select(Mission.title).where(Mission.author_id == owner.id, Mission.is_template.is_(True))
            )
        )
        added = 0
        for model in HACKATHON_MODELS.values():
            if model.mission.title not in existing:
                db.add(build_mission_from_file(owner.id, model, is_template=True))
                added += 1
        if added:
            db.commit()
        return added


if __name__ == "__main__":
    if "--reset" in sys.argv:
        import models  # noqa: F401

        Base.metadata.drop_all(engine)
        print("Old data deleted.")
    init_db()
    if seed_if_empty():
        print("Demo data created.")
    elif ensure_demo_host():
        print("Demo account and missions added.")
    elif added := ensure_hackathon_templates():
        print(f"Added {added} hackathon template(s).")
    else:
        print("Data already present; nothing changed. Use --reset to start over.")
