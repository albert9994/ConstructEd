"""Date de demo realiste. Rulează automat când baza de date e goală.

python seed.py            populează dacă nu există niciun cont
python seed.py --reset    ȘTERGE toate datele și populează din nou
"""
from __future__ import annotations

import hashlib
import json
import secrets
import sys
from datetime import timedelta

from sqlalchemy import select

import config
import rubric_generator
import security
import services
from database import Base, SessionLocal, engine, init_db, utcnow
from models import Author, LiveSession, Mission, Question, Room, SessionParticipant, Submission
from schemas import Chest, Clue, Rubric

EN_GREET = rubric_generator.GREETINGS["en"] + ["excuse me"]
EN_CLOSE = rubric_generator.CLOSINGS["en"] + ["thank you very much", "many thanks", "thank you for your help"]
RO_GREET = rubric_generator.GREETINGS["ro"]
RO_CLOSE = rubric_generator.CLOSINGS["ro"] + ["cu drag", "toate bune"]


def concept(name: str, weight: int, *terms: str) -> dict:
    return {"concept": name, "weight": weight, "terms": list(terms)}


def structure(label: str, terms: list[str] | None = None, position: str = "any", pattern: str | None = None) -> dict:
    return {"label": label, "terms": terms or [], "position": position, "pattern": pattern}


def traps(*terms: str, warning: str) -> list[dict]:
    return [{"term": t, "penalty_percent": 15, "warning": warning.format(t)} for t in terms]


def rubric(language: str, min_words: int, ideal: str, items: list, concepts: list, negative: list) -> dict:
    return Rubric(
        language=language,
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
        "options_json": [{"id": "A", "text": "Adevărat"}, {"id": "B", "text": "Fals"}],
        "correct_option_id": "A" if is_true else "B",
        "explanation": explanation,
        "competency": competency,
    }


def free_text(prompt: str, data: dict, console: str, competency: str = "Comunicare scrisă") -> dict:
    data = {**data, "channel_title": console}
    return {"q_type": "free_text", "prompt_text": prompt, "points": 20, "rubric_json": data, "competency": competency}


def clue(
    kind: str, title: str, body: str, reveal_label: str = "", reveal: str = "",
    back: str = "", back_label: str = "", prop: str = "",
) -> dict:
    return Clue(
        kind=kind, title=title, body=body, reveal_label=reveal_label, reveal_text=reveal,
        back_text=back, back_label=back_label, prop=prop,
    ).model_dump()


def chest(kind: str, title: str, code: str, riddle: str, first: str, second: str, secret_title: str, secret: str) -> dict:
    return Chest(
        kind=kind, title=title, code=code, riddle=riddle, hint_first=first, hint_second=second,
        secret_title=secret_title, secret_text=secret,
    ).model_dump()


EN_RUDE = "„{}” sună prea direct sau informal pentru un angajat pe care nu îl cunoști."

LONDON = {
    "title": "Operațiunea London Express: Misiune de Comunicare în Engleză",
    "description": "Ai aterizat la Londra și nimic nu merge conform planului. Treci de aeroport, hotel și biroul de obiecte pierdute folosind o engleză clară și politicoasă.",
    "category": "education",
    "estimated_minutes": 20,
    "rooms": [
        {
            "title": "Aeroportul Heathrow: verificare și detalii",
            "story": "Terminal 5, ora 14:10. Avionul tău a aterizat cu întârziere, iar legătura spre Edinburgh pleacă fără tine. Din difuzoare se aude:\n\n“Attention please. Passengers who have missed flight BA 412 to Edinburgh should go to the rebooking desk in Zone C.”",
            "questions": [
                mcq(
                    "What should you do after hearing the announcement?",
                    ["Run to the departure gate", "Go to the rebooking desk in Zone C", "Collect your bags and leave the airport", "Wait on the plane for instructions"],
                    "B",
                    "Anunțul spune „go to the rebooking desk in Zone C”.",
                    "Atenție la detalii",
                ),
                true_false(
                    "This sentence is correct: “I have missed my flight yesterday.”",
                    False,
                    "Cu un moment încheiat (yesterday) folosim Past Simple: “I missed my flight yesterday.”",
                    "Gramatică engleză",
                ),
                free_text(
                    "You are at the rebooking desk. Write (in English) what you say to the agent: greet them, explain that you missed your flight to Edinburgh and politely ask to be rebooked.",
                    rubric(
                        "en",
                        20,
                        "Good afternoon. I am sorry to bother you, but I missed my flight BA 412 to Edinburgh because my first plane was delayed. Could you please rebook me on the next flight? Thank you very much for your help.",
                        [
                            structure("Salut la început", EN_GREET, "start"),
                            structure("Mulțumire sau încheiere la final", EN_CLOSE, "end"),
                            structure("Un detaliu concret (număr de zbor sau oră)", [], pattern="number"),
                        ],
                        [
                            concept("Explică problema", 25, "missed", "miss my flight", "delayed", "delay", "arrived late", "late"),
                            concept("Cere reprogramarea", 30, "rebook", "reschedule", "next flight", "another flight", "change my flight", "new ticket", "later flight"),
                            concept("Formulare politicoasă", 30, "could you", "would you", "may I", "would it be possible", "please", "I would like", "can I please"),
                            concept("Destinația", 15, "Edinburgh", "my destination"),
                        ],
                        traps("hey", "gimme", "right now", "whatever", "you must", "your fault", "wanna", "gonna", warning=EN_RUDE),
                    ),
                    "Mesaj către agentul de la Rebooking Desk",
                ),
            ],
        },
        {
            "title": "Recepția hotelului: rezolvare de probleme",
            "story": "Ai ajuns la hotel. Recepționerul zâmbește, dar în sistem apare altceva decât ai rezervat: o cameră single pentru o singură noapte. Tu ai confirmarea pentru o cameră dublă, 3 nopți.",
            "questions": [
                mcq(
                    "Which is the most polite way to start explaining the problem?",
                    ["You made a mistake with my room.", "I'm afraid there seems to be a problem with my booking.", "This is wrong. Fix it.", "Why is my room like this?"],
                    "B",
                    "“I'm afraid there seems to be…” semnalează problema fără să acuze pe nimeni.",
                    "Registru și politețe",
                ),
                true_false(
                    "The receptionist says: “We can give you a single room tonight and move you to a double tomorrow.” This means you get the room you booked tonight.",
                    False,
                    "În seara asta primești o cameră single; dubla vine abia mâine.",
                    "Atenție la detalii",
                ),
                free_text(
                    "Write a polite complaint to the receptionist: say what is wrong with your booking, what you actually reserved and what solution you would like.",
                    rubric(
                        "en",
                        25,
                        "Good evening. I'm afraid there is a mistake with my booking. I reserved a double room for 3 nights, but your system shows a single room for one night. Could you please check my confirmation and correct it? Thank you.",
                        [
                            structure("Salut la început", EN_GREET, "start"),
                            structure("Mulțumire sau încheiere la final", EN_CLOSE, "end"),
                            structure("Detalii exacte (număr de nopți sau tip de cameră)", ["one night", "two nights", "three nights", "double", "single"], pattern="number"),
                        ],
                        [
                            concept("Semnalează eroarea", 25, "mistake", "error", "problem", "wrong", "incorrect", "issue", "not correct"),
                            concept("Rezervarea", 25, "booking", "reservation", "reserved", "booked", "confirmation"),
                            concept("Cere o soluție", 30, "check", "correct", "fix", "solve", "solution", "change", "upgrade", "sort out"),
                            concept("Ton politicos", 20, "please", "I'm afraid", "could you", "would you", "would it be possible", "I would appreciate"),
                        ],
                        traps("hey", "whatever", "stupid", "you are useless", "your fault", "you must", "right now", "shut up", warning=EN_RUDE),
                    ),
                    "Sesizare către recepția hotelului",
                ),
            ],
        },
        {
            "title": "Biroul de obiecte pierdute: descriere și sinteză",
            "story": "Ultima probă. Rucsacul tău a rămas undeva între hotel și stația de metrou. Ofițerul de la Lost Property are nevoie de o descriere exactă, altfel nu îl poate căuta.",
            "questions": [
                mcq(
                    "The officer asks: “What does your bag look like?” Which answer has the natural adjective order?",
                    ["It's a small black leather backpack.", "It's a leather black small backpack.", "It's a black small backpack leather.", "It's a backpack small of black leather."],
                    "A",
                    "Ordinea firească: mărime, culoare, material, apoi substantivul.",
                    "Gramatică engleză",
                ),
                true_false(
                    "This sentence is correct: “My luggages are missing.”",
                    False,
                    "“Luggage” este nenumărabil: “My luggage is missing.”",
                    "Gramatică engleză",
                ),
                free_text(
                    "Write a short lost property report: what you lost, what it looks like, what is inside, where and when you last had it, and how to contact you.",
                    rubric(
                        "en",
                        30,
                        "Hello, I lost a small black leather backpack with a red label. Inside there is a laptop and my documents. I last had it at Paddington station at about 9:30 this morning. Please call me on 07700 900123. Thank you.",
                        [
                            structure("Salut la început", EN_GREET, "start"),
                            structure("Mulțumire sau încheiere la final", EN_CLOSE, "end"),
                            structure("O cifră utilă (oră, telefon, număr)", [], pattern="number"),
                        ],
                        [
                            concept("Obiectul pierdut", 20, "backpack", "rucksack", "bag", "suitcase", "luggage"),
                            concept("Descriere (culoare, mărime, material)", 20, "black", "blue", "red", "brown", "green", "grey", "gray", "white", "small", "large", "big", "medium", "leather", "colour", "color", "brand", "label"),
                            concept("Conținut", 20, "inside", "contains", "there is a laptop", "laptop", "passport", "documents", "clothes", "keys", "wallet", "books"),
                            concept("Unde și când", 25, "station", "hotel", "underground", "tube", "train", "bus", "airport", "yesterday", "this morning", "this afternoon", "last night", "o'clock", "last had it", "left it"),
                            concept("Date de contact", 15, "phone", "call me", "contact", "email", "reach me", "my number"),
                        ],
                        traps("hey", "whatever", "you lost", "your fault", "find it now", "asap", "stupid", warning=EN_RUDE),
                    ),
                    "Formular Lost Property",
                ),
            ],
        },
    ],
}

BLAME = "„{}” mută vina sau alimentează tensiunea. Rămâi la fapte și la ce urmează să faci."
DRAMA = "„{}” este limbaj de panică sau blamare. Conducerea are nevoie de fapte, impact și opțiuni."

CRISIS = {
    "title": "Audit de Criză: Incident Operațional & Comunicare",
    "description": "O dimineață în care se suprapun un email suspect, un client VIP gata să plece și o conducere care vrea răspunsuri. Evaluează triajul, diplomația și sinteza sub presiune.",
    "category": "corporate",
    "estimated_minutes": 25,
    "rooms": [
        {
            "title": "Triaj phishing și atenție la detalii",
            "story": "Luni, 08:47. În inbox a intrat un mesaj „URGENT și confidențial”, semnat de Directorul General, care cere aprobarea unei plăți în 30 de minute. Domeniul oficial al companiei este compania.ro. Examinează dosarul înainte să răspunzi.",
            "questions": [
                mcq(
                    "Care este cel mai puternic semnal de alarmă verificabil din acest email?",
                    ["Mesajul este trimis luni dimineață", "Domeniul expeditorului și linkul nu sunt cele ale companiei", "Mesajul este scurt", "Directorul spune că este în ședință"],
                    "B",
                    "compania-group-secure.co și login-verify.net nu aparțin domeniului oficial compania.ro. Urgența și secretul întăresc suspiciunea.",
                    "Atenție la detalii",
                ),
                mcq(
                    "Care este prima acțiune corectă?",
                    ["Deschizi linkul ca să verifici dacă pagina arată legitim", "Răspunzi la email și ceri confirmarea", "Nu dai click și raportezi mesajul echipei de securitate prin canalul oficial", "Trimiți emailul colegilor ca să îi avertizezi"],
                    "C",
                    "Fără click, fără răspuns, fără redistribuire. Raportezi pe canalul oficial, iar cererea se verifică separat.",
                    "Judecată procedurală",
                ),
                free_text(
                    "Scrie mesajul de raportare către echipa de securitate: ce ai primit, ce indicatori suspecți ai observat și ce ai făcut (sau nu ai făcut) până acum.",
                    rubric(
                        "ro",
                        30,
                        "Bună ziua, raportez un email suspect primit azi la 08:47, aparent de la directorul general. Expeditorul folosește domeniul compania-group-secure.co, iar linkul duce la login-verify.net. Mesajul cere urgent și confidențial aprobarea unei plăți. Nu am dat click și nu am răspuns. Cu stimă, Ana",
                        [
                            structure("Formulă de salut la început", RO_GREET, "start"),
                            structure("Încheiere la final", RO_CLOSE, "end"),
                            structure("Un detaliu verificabil (oră, termen sau adresă)", ["compania-group-secure", "login-verify"], pattern="number"),
                        ],
                        [
                            concept("Semnalează incidentul", 15, "raportez", "semnalez", "am primit", "phishing", "email suspect", "mesaj suspect", "tentativă de fraudă"),
                            concept("Expeditor / domeniu fals", 20, "expeditor", "domeniu", "adresa de email", "adresa expeditorului", "de la director", "director general", "CEO"),
                            concept("Link suspect", 20, "link", "url", "site", "pagina de autentificare", "login-verify"),
                            concept("Presiune și secretizare", 20, "urgent", "urgență", "presiune", "30 de minute", "confidențial", "discreție", "secret"),
                            concept("Ce ai făcut / nu ai făcut", 25, "nu am dat click", "nu am accesat", "nu am deschis", "nu am răspuns", "nu am introdus", "n-am dat click", "nu am apăsat", "nu am aprobat", "am dat click", "am accesat"),
                        ],
                        traps("nu e problema mea", "habar n-am", "dezastru", "panică", "nu e treaba mea", "vina lor", warning=BLAME),
                    ),
                    "Raport de incident către echipa Security",
                ),
            ],
        },
        {
            "title": "Client furios: diplomație și politică internă",
            "story": "09:30. Doamna Marinescu, client VIP (Norvik Logistic), amenință cu rezilierea după 5 zile de întârziere. Citește mesajul ei și fișa de politică internă din dosar înainte să promiți ceva.",
            "questions": [
                mcq(
                    "Ce poți promite clientei acum, în limitele procedurii?",
                    ["Livrarea mâine dimineață, ca să se liniștească", "O actualizare scrisă până la o oră clară și escaladarea prioritară a cazului", "O reducere de 20% la următoarea factură", "Rambursarea integrală a comenzii"],
                    "B",
                    "Promiți doar ce controlezi: preluare, escaladare și o oră fermă pentru actualizare.",
                    "Judecată procedurală",
                ),
                true_false(
                    "Ca să păstrezi clienta, poți confirma pe loc o compensație, urmând să ceri aprobarea ulterior.",
                    False,
                    "Compensațiile se aprobă de director înainte de a fi promise. O promisiune retrasă costă mai mult decât o așteptare.",
                    "Judecată procedurală",
                ),
                free_text(
                    "Scrie emailul de dezamorsare: arată empatie, asumă fără să dai vina pe colegi și spune clar care e următorul pas și până când.",
                    rubric(
                        "ro",
                        40,
                        "Stimată doamnă Marinescu, înțeleg frustrarea dumneavoastră și îmi cer scuze pentru întârziere. Îmi asum personal cazul și l-am escaladat prioritar către Operațiuni. Până astăzi la ora 15:00 vă voi trimite o actualizare scrisă cu statusul livrării și pașii următori. Cu stimă, Andrei",
                        [
                            structure("Formulă de salut la început", RO_GREET, "start"),
                            structure("Formulă de încheiere la final", RO_CLOSE, "end"),
                        ],
                        [
                            concept("Empatie / Scuze", 30, "înțeleg", "înțelegem", "ne cerem scuze", "îmi cer scuze", "ne pare rău", "îmi pare rău", "regretăm", "frustrarea", "scuze"),
                            concept("Asumare", 25, "îmi asum", "ne asumăm", "responsabilitatea", "mă ocup", "ne ocupăm", "preiau", "am preluat"),
                            concept("Următorul pas", 25, "vă voi trimite", "vă trimit", "vom reveni", "voi reveni", "revin", "vă sun", "actualizare", "am escaladat", "escaladez", "următorul pas", "plan de acțiune"),
                            concept("Termen clar", 20, "până la", "până astăzi", "până mâine", "în 24 de ore", "astăzi", "azi", "mâine", "termen", "ora"),
                        ],
                        traps("nu e vina mea", "nu este vina mea", "nu e vina noastră", "calmați-vă", "calmează-te", "vina colegilor", "vina depozitului", "vina transportatorului", "vina lor", "nu e problema mea", "exagerați", warning=BLAME),
                    ),
                    "Email către doamna Marinescu",
                ),
            ],
        },
        {
            "title": "Escaladare către management: fapte clare, fără dramă",
            "story": "11:15. Operațiunile au un răspuns, iar directorul vrea un brief în câteva rânduri. Adună din dosar cauza, costul, termenul și ce este în joc.",
            "questions": [
                mcq(
                    "Care este cel mai util subiect pentru email?",
                    ["URGENT!!! Problemă mare cu clientul", "Norvik: livrare întârziată 5 zile, risc de reziliere, decizie necesară azi 14:00", "Situație de azi dimineață", "Depozitul a greșit din nou"],
                    "B",
                    "Cine, ce s-a întâmplat, riscul și decizia cerută, cu termen. Fără dramă și fără vinovați.",
                    "Sinteză executivă",
                ),
                true_false(
                    "Într-un brief executiv, o cauză încă neconfirmată trebuie prezentată ca sigură, ca să arăți că deții controlul.",
                    False,
                    "Separi ce este confirmat de ce este în verificare. Certitudinea inventată duce la decizii greșite.",
                    "Sinteză executivă",
                ),
                free_text(
                    "Scrie brief-ul executiv: impact, cauză, soluția propusă (cu decizia de care ai nevoie) și ETA.",
                    rubric(
                        "ro",
                        35,
                        "Impact: livrarea Norvik întârzie 5 zile, cu risc de reziliere a unui contract de 180.000 EUR. Cauza: blocaj confirmat în depozit. Soluție propusă: transport alternativ cu un cost suplimentar de 1.200 EUR; solicit aprobarea dumneavoastră. ETA: livrare în 48 de ore de la aprobare.",
                        [
                            structure("Cifre concrete (zile, cost, ore)", [], pattern="number"),
                            structure("Cere explicit o decizie sau aprobare", ["aprobare", "aprobați", "decizie", "decideți", "solicit", "vă rog să confirmați", "confirmare"]),
                        ],
                        [
                            concept("Impact", 30, "impact", "risc", "reziliere", "contract", "pierdere", "afectat", "întârzie", "întârziere"),
                            concept("Cauza", 20, "cauza", "cauzat", "din cauza", "blocaj", "motivul", "defecțiune", "eroare în depozit"),
                            concept("Soluția propusă", 30, "soluție", "propun", "propunem", "transport alternativ", "plan", "remediere", "rezolvare", "redirecționare"),
                            concept("ETA / Termen", 20, "ETA", "termen", "în 48 de ore", "48 de ore", "estimăm", "livrare în", "până la", "mâine"),
                        ],
                        traps("dezastru", "catastrofă", "panică", "haos", "vina lor", "vina depozitului", "incompetent", "nu e vina mea", "din nou au greșit", warning=DRAMA),
                    ),
                    "Brief către director",
                    "Sinteză executivă",
                ),
            ],
        },
    ],
}

# Dosarul fiecărei camere demo: decorul, probele (în ordinea din scenă), două indicii și cufărul cu cifru.
# Cifrul se deduce numai din probele camerei. [[...]] evidențiază cu roșu în detaliul ascuns.
TENSES = "„{}” amestecă timpurile: un moment încheiat cere Past Simple, nu Present Perfect."
INFORMAL = "„{}” e prea informal pentru un raport adresat conducerii."

MUSEUM = {
    "title": "Enigma de la British Museum: Manuscrisul Dispărut",
    "description": "Poveste fictivă: un manuscris împrumutat pentru expoziție dispare peste noapte. Rezolvă cazul în engleză B1/B2: Present Perfect sau Past Simple, condiționale și un scurt raport formal.",
    "category": "education",
    "estimated_minutes": 25,
    "rooms": [
        {
            "title": "Galeria: vitrina goală",
            "story": "Miercuri, 09:15. Vitrina din expoziția temporară este goală: manuscrisul Ashcombe a dispărut peste noapte. Curatoarea, Dr. Eleanor Hartwell, îți arată trei urme.\n\n“Start with what happened, and when. Tenses matter.”",
            "questions": [
                mcq(
                    "Which sentence is correct?",
                    ["The manuscript has disappeared last night.", "The manuscript disappeared last night.", "The manuscript is disappear last night.", "The manuscript has been disappear last night."],
                    "B",
                    "“Last night” este un moment încheiat, deci Past Simple: disappeared.",
                    "Present Perfect vs Past Simple",
                ),
                mcq(
                    "Complete: “I ______ here since 2019, and I ______ anything like this.”",
                    ["have worked / have never seen", "worked / never saw", "am working / never see", "work / did never see"],
                    "A",
                    "“Since 2019” și „până acum” leagă trecutul de prezent: Present Perfect în ambele locuri.",
                    "Present Perfect vs Past Simple",
                ),
                free_text(
                    "Inspector Blake asks: “When did you last see the manuscript, and what have you noticed since then?” Answer in English with at least one Past Simple sentence (with a time) and one Present Perfect sentence.",
                    rubric(
                        "en",
                        25,
                        "I last saw the manuscript yesterday evening at 22:40, when I checked the case. Since then, I have noticed that the case is empty and somebody has opened it. I have not touched anything.",
                        [structure("Un moment precis (oră sau zi)", ["yesterday", "last night"], pattern="number")],
                        [
                            concept("Past Simple pentru momentul încheiat", 35, "saw", "checked", "locked", "closed", "left the", "it was there", "was in the case"),
                            concept("Present Perfect pentru legătura cu prezentul", 35, "have noticed", "have seen", "has disappeared", "has opened", "have not touched", "have found", "has been", "has gone", "have not seen"),
                            concept("Momentul precis", 15, "yesterday", "last night", "last evening", "this morning", "22:40"),
                            concept("Obiectul și vitrina", 15, "manuscript", "case"),
                        ],
                        traps("have seen it yesterday", "has disappeared last night", "did not saw", "have saw", warning=TENSES),
                    ),
                    "Declarația ta pentru inspectorul Blake",
                ),
            ],
        },
        {
            "title": "Arhiva: ce s-ar fi întâmplat dacă…",
            "story": "Urmele duc în sala de lectură a arhivei. Domnul Finch, restauratorul, a lucrat aici aseară: lampa încă arde, iar pe masă au rămas trei hârtii despre umiditate.",
            "questions": [
                mcq(
                    "Complete the rule: “If the humidity rises above 55%, we ______ the manuscript.”",
                    ["will move", "would have moved", "moved", "moving"],
                    "A",
                    "First conditional: if + present, apoi will + verb. E o regulă pentru situații reale și posibile.",
                    "Condiționale",
                ),
                true_false(
                    "“If Finch had left the manuscript in the case, the ink would have been damaged.” This means the ink was damaged.",
                    False,
                    "Third conditional vorbește despre ce nu s-a întâmplat: Finch nu l-a lăsat acolo, deci cerneala a scăpat.",
                    "Condiționale",
                ),
                free_text(
                    "Write to Dr. Hartwell (in English) what probably happened and what to do next. Use one “If … had …, … would have …” sentence and one “If …, … will …” sentence.",
                    rubric(
                        "en",
                        30,
                        "Dear Dr Hartwell, Mr Finch probably moved the manuscript to Room 9 because the humidity was too high. If he had left it in the case, the ink would have been damaged. If we check Room 9 now, we will find it in the climate box. Kind regards, Alex",
                        [structure("Salut la început", EN_GREET, "start"), structure("Încheiere la final", EN_CLOSE, "end")],
                        [
                            concept("Third conditional (ce s-ar fi întâmplat)", 30, "would have", "would not have", "might have", "could have"),
                            concept("First conditional (ce urmează)", 30, "will find", "will check", "will be", "we will", "you will", "it will", "will see"),
                            concept("Cauza", 20, "humidity", "too high", "moisture", "because"),
                            concept("Unde este", 20, "Room 9", "climate box", "moved the manuscript", "moved it"),
                        ],
                        traps("would had", "if he would have", "will found", "whatever", warning="„{}” nu este o formă corectă în acest mesaj."),
                    ),
                    "Mesaj către Dr. Hartwell",
                ),
            ],
        },
        {
            "title": "Biroul curatoarei: raportul formal",
            "story": "Manuscrisul este în cutia climatică din Room 9. Expoziția se deschide la 10:00, iar directorul vrea înainte un raport scurt și formal. Mapa cu antetul oficial are și ea cifru.",
            "questions": [
                mcq(
                    "Which sentence belongs in a formal report?",
                    ["We found the thing, all good!", "I am pleased to inform you that the manuscript has been located.", "So yeah, it is back.", "Found it. Relax."],
                    "B",
                    "“I am pleased to inform you that…” și pasivul “has been located” păstrează registrul formal.",
                    "Registru formal",
                ),
                true_false(
                    "A British formal letter that begins “Dear Sir or Madam” usually ends with “Yours faithfully”.",
                    True,
                    "Fără nume la început: “Yours faithfully”. Cu nume (Dear Mr Grey): “Yours sincerely”.",
                    "Registru formal",
                ),
                free_text(
                    "Write the short formal report to the Director (in English): what happened last night, what the situation is now and the next step. Greet and sign off formally.",
                    rubric(
                        "en",
                        35,
                        "Dear Director, I am writing to inform you that the humidity in the gallery rose sharply last night and Mr Finch moved the manuscript to Room 9. We have now located it and it has not been damaged. We will return it to the case before the exhibition opens at 10:00. Yours sincerely, Alex",
                        [
                            structure("Salut formal la început", ["dear"], "start"),
                            structure("Încheiere formală la final", ["yours sincerely", "yours faithfully", "kind regards", "best regards", "sincerely"], "end"),
                            structure("Un detaliu concret (oră sau sală)", [], pattern="number"),
                        ],
                        [
                            concept("Formulă de informare", 20, "to inform you", "I am writing to", "I would like to report", "I am pleased to"),
                            concept("Ce s-a întâmplat (Past Simple)", 25, "rose", "moved", "disappeared", "last night", "was missing"),
                            concept("Situația actuală (Present Perfect)", 30, "have located", "have now located", "has been located", "has not been damaged", "have found", "has been found", "is safe"),
                            concept("Pasul următor", 25, "will return", "will place", "will put", "next step", "we will", "we plan to", "we shall"),
                        ],
                        traps("hey", "gonna", "wanna", "all good", "no worries", "yeah", warning=INFORMAL),
                    ),
                    "Raport formal către director",
                ),
            ],
        },
    ],
}

DOSSIERS = {
    "Galeria: vitrina goală": {
        "scene": "gallery",
        "hint": "Citește și spatele hârtiilor: un singur document spune cum se compune cifrul.",
        "hint_detail": "În declarație: când ai văzut ultima dată manuscrisul (Past Simple + oră) și ce ai observat de atunci (have / has + participiu).",
        "clues": [
            clue("log", "Registrul de noapte",
                 "22:05  Gallery lights off\n22:40  Last check: manuscript in the case\n06:50  Case found empty",
                 reveal_label="Ce timp verbal folosești?",
                 reveal="The guard [[saw]] it at 22:40 (moment încheiat).\nThe manuscript [[has disappeared]] (rezultatul se vede acum).",
                 prop="register"),
            clue("voucher", "Eticheta vitrinei",
                 "Exhibit: Ashcombe Manuscript\nCase: 17\nLoan: private collection\nOn display since: Monday", prop="voucher"),
            clue("email", "E-mailul curatoarei",
                 "From: Dr. E. Hartwell\nSubject: Urgent\nI have looked everywhere. The case was locked when I left.",
                 back="P.S. „The spare case opens with the hour of the last check, then the case number.”",
                 back_label="Vezi și postscriptumul", prop="email"),
        ],
        "chest": chest("safe", "Vitrina de rezervă", "2217",
                       "O vitrină de rezervă cu patru rotițe. Aici stă lista de acces de peste noapte.",
                       "E-mailul curatoarei mai are un rând ascuns.",
                       "Ora ultimei verificări din registru (doar ora), apoi numărul vitrinei.",
                       "Lista de acces",
                       "22:45  Mr Finch (conservator), badge in\n23:10  Mr Finch, badge out\nHe went to the archive reading room."),
    },
    "Arhiva: ce s-ar fi întâmplat dacă…": {
        "scene": "archive",
        "hint": "Compară regula de conservare cu ce a măsurat senzorul aseară.",
        "hint_detail": "Mesajul are nevoie de: salut, „If he had…, it would have…”, „If we…, we will…” și o încheiere.",
        "clues": [
            clue("policy", "Regulamentul de conservare",
                 "If the humidity rises above 55%, move paper items to Room 9.\nIf an alarm fails, call security first.",
                 reveal_label="Ce condițional este?",
                 reveal="[[First conditional]]: if + present, apoi will sau imperativ.", prop="dossier"),
            clue("log", "Jurnalul senzorului",
                 "21:30  Humidity 48%\n22:45  Humidity 68%: alarm\n22:50  Alarm fault, no call sent", prop="log"),
            clue("note", "Biletul lui Finch",
                 "Room 9. Drawer 4.\nI would have called you if my phone had worked.",
                 back="„Dulapul meu: camera, sertarul, apoi prima cifră a umidității de la alarmă.”",
                 back_label="Întoarce biletul", prop="postit"),
        ],
        "chest": chest("locker", "Dulapul restauratorului", "946",
                       "Dulapul în care Finch își lasă fișa de lucru. Trei rotițe.",
                       "Biletul lui Finch are ceva scris pe spate.",
                       "Camera și sertarul de pe bilet, apoi prima cifră din umiditatea de la alarmă.",
                       "Fișa de intervenție",
                       "22:50: I moved the manuscript to the climate box in Room 9.\nIf I had left it in the case, the ink would have been damaged."),
    },
    "Biroul curatoarei: raportul formal": {
        "scene": "study",
        "hint": "Directorul vrea fapte, nu entuziasm: fără „Hey” și fără prescurtări.",
        "hint_detail": "Raportul: Dear…, ce s-a întâmplat (Past Simple), situația de acum (Present Perfect), pasul următor (will), Yours sincerely.",
        "clues": [
            clue("note", "Memo de la director",
                 "Report needed before opening.\nOpening time: 10:00\nKeep it formal: no slang.",
                 reveal_label="Arată formulele utile",
                 reveal="[[Dear Director,]]\n[[I am writing to inform you that]] …\n[[Yours sincerely,]]", prop="memo"),
            clue("boarding_pass", "Biletul de expoziție",
                 "Exhibition: Voices in Ink\nDoors open: 10:00\nGallery: 35",
                 back="„Mapa: numărul galeriei, apoi ora deschiderii (doar ora).”",
                 back_label="Întoarce biletul", prop="ticket"),
            clue("email", "Ciorna lui Finch",
                 "To: Director\nSubject: the thing\nHey, found it, all good now!! Gonna open as usual.",
                 reveal_label="Ce nu merge aici?",
                 reveal="[[Hey]], [[all good]], [[Gonna]] și „!!” sunt prea informale pentru un director.", prop="message"),
        ],
        "chest": chest("briefcase", "Mapa curatoarei", "3510",
                       "Mapa cu antetul oficial. Patru cifre.",
                       "Verifică spatele biletului de expoziție.",
                       "Numărul galeriei, apoi ora la care se deschid ușile (fără minute).",
                       "Modelul de raport",
                       "1. Dear Director,\n2. What happened (Past Simple)\n3. The situation now (Present Perfect)\n4. Next step (will)\n5. Yours sincerely"),
    },
    "Aeroportul Heathrow: verificare și detalii": {
        "scene": "airport",
        "hint": "Compară orele: când a aterizat avionul tău și când a plecat legătura?",
        "hint_detail": "Mesajul de la ghișeu are nevoie de: salut, numărul zborului, motivul întârzierii, o cerere cu “Could you please…?” și mulțumire.",
        "clues": [
            clue("board", "Panoul de plecări",
                 "13:55  BA 412  Edinburgh  DEPARTED\n16:20  BA 1446  Edinburgh  ON TIME\n16:45  BA 1390  Manchester  DELAYED",
                 prop="board"),
            clue("boarding_pass", "Boarding pass",
                 "Flight: BA 412\nFrom: London Heathrow (LHR)\nTo: Edinburgh (EDI)\nDeparture: 13:55\nGate closes: 13:35\nSeat: 23C",
                 back="Notat cu pixul, în grabă:\n„Servietă = locul meu (fără literă), apoi ultimele două cifre ale zborului.”",
                 back_label="Întoarce biletul", prop="pass"),
            clue("tag", "Valiza cu etichetă",
                 "Item: cabin suitcase\nArrived from: Bucharest (OTP)\nLanded: 13:50\nConnection: BA 412 to Edinburgh",
                 prop="suitcase"),
        ],
        "chest": chest("briefcase", "Servieta diplomat", "2312",
                       "O servietă cu cifru, uitată lângă ghișeu. Cineva și-a notat combinația cu pixul.",
                       "Ai întors toate documentele? Unul are ceva scris pe spate.",
                       "Numărul locului fără literă, apoi ultimele două cifre din BA 412.",
                       "Cardul de reprogramare",
                       "Rebooking desk, Zone C. Agents help faster when you:\n1. greet them\n2. say which flight you missed and why\n3. ask with “Could you please…?”\n4. thank them"),
    },
    "Recepția hotelului: rezolvare de probleme": {
        "scene": "hotel",
        "hint": "Pune voucherul tău lângă registrul recepției și compară rând cu rând.",
        "hint_detail": "În sesizare spune ce e greșit, ce ai rezervat de fapt (tip de cameră și număr de nopți) și ce soluție vrei, politicos.",
        "clues": [
            clue("note", "Panoul cu chei",
                 "Room 204: single\nRoom 311: single\nRoom 507: double (last one)", prop="keys"),
            clue("voucher", "Voucherul de rezervare",
                 "Hotel: The Kingsway, London\nBooking reference: KW-58213\nRoom type: Double\nNights: 3\nBreakfast: included",
                 reveal_label="Compară cu registrul",
                 reveal="Voucher: [[3 nopți, cameră dublă]]\nRegistru: [[1 noapte, cameră single]]\nReferința KW-58213 este aceeași în ambele.",
                 back="Scris de agenția de turism:\n„Seif: nopțile rezervate, nopțile din registru, apoi etajul ultimei camere duble (prima cifră).”",
                 back_label="Întoarce voucherul", prop="voucher"),
            clue("board", "Registrul de pe monitor",
                 "Booking reference: KW-58213\nRoom type: Single\nNights: 1\nStatus: ready for check-in", prop="register"),
        ],
        "chest": chest("safe", "Seiful recepției", "315",
                       "Recepționerul spune că plicul cu rezervarea ta e în seif. Trei rotițe.",
                       "Agenția ți-a lăsat un mesaj pe spatele voucherului.",
                       "Nopțile de pe voucher, nopțile din registru, apoi prima cifră a camerei 507.",
                       "Plicul corectat",
                       "Duty manager: “If a guest politely shows the confirmation, we correct the booking the same evening.”\nCere exact: a double room for 3 nights."),
    },
    "Biroul de obiecte pierdute: descriere și sinteză": {
        "scene": "lostproperty",
        "hint": "Ofițerul caută după detalii: cum arată, ce are înăuntru, unde și când l-ai avut ultima dată.",
        "hint_detail": "Scrie: salut, obiectul cu culoare și material, conținutul, stația și ora, numărul de telefon, mulțumire.",
        "clues": [
            clue("tag", "Raftul cu etichete",
                 "Item: backpack\nMaterial: leather\nColour: black\nSize: small\nMark: red label on the strap\nOwner phone: 07700 900123",
                 prop="shelf"),
            clue("boarding_pass", "Bilet Underground",
                 "From: Paddington\nTime: 09:30\nDate: today\nZone: 1\nTicket: single",
                 back="„Am plecat din Paddington cu rucsacul în spate. În el: laptop, passport copy, documents, house keys.”",
                 back_label="Întoarce biletul", prop="ticket"),
            clue("message", "Telefonul de serviciu",
                 "New voicemail: Lost Property desk\nDuration: 0:12",
                 reveal_label="Ascultă mesajul (transcriere)",
                 reveal="“Your locker opens with [[the time on your Tube ticket]], four digits.”", prop="phone"),
        ],
        "chest": chest("locker", "Dulapul securizat", "0930",
                       "Dulapul cu obiectele negre găsite astăzi. Patru rotițe.",
                       "Telefonul de serviciu are un mesaj vocal.",
                       "Ora de pe biletul de metrou, scrisă cu patru cifre.",
                       "Formularul ofițerului",
                       "Lost Property needs, in this order:\nWhat: object, colour, size, material\nInside: the contents\nWhere and when: station and time\nContact: your phone number"),
    },
    "Triaj phishing și atenție la detalii": {
        "scene": "soc",
        "hint": "Nu te uita la numele afișat, ci la adresa din spatele lui. Verifică fiecare domeniu literă cu literă.",
        "hint_detail": "Raportul spune: ce ai primit și când, ce e suspect (expeditor, link, presiune) și ce ai făcut sau nu ai făcut.",
        "clues": [
            clue("email", "Inbox: email suspect",
                 "De la: Director General\nSubiect: URGENT și confidențial\nPrimit: luni, 08:47\n\nSunt în ședință, nu mă suna. În următoarele 30 de minute autentifică-te pe portal și aprobă plata. Contez pe discreția ta.",
                 reveal_label="Arată Raw Headers",
                 reveal="From: ceo@[[compania-group-secure.co]]\nReply-To: office@[[ceo-corp-urgent.net]]\nButonul „Portal companie” duce la: http://portal-compania.[[login-verify.net]]\nX-Incident-ID: [[SEC-4471]]",
                 prop="email"),
            clue("note", "Post-it pe monitor",
                 "Domeniu oficial: compania.ro\nPlăți: se confirmă telefonic, din agendă\nMesaje suspecte: security@compania.ro",
                 back="„Terminalul de raportare cere ID-ul incidentului. Doar cifrele.”",
                 back_label="Dezlipește și întoarce", prop="postit"),
            clue("log", "Panoul de alerte SOC",
                 "08:47  ALERTĂ  mesaj extern cu nume de director\n08:49  INFO    domeniu înregistrat acum 2 zile\n08:50  INFO    niciun click raportat",
                 prop="alerts"),
        ],
        "chest": chest("terminal", "Terminal criptat de raportare", "4471",
                       "Terminalul cere ID-ul incidentului înainte să primească raportul.",
                       "Antetul ascuns al emailului conține un identificator.",
                       "Deschide emailul, apasă „Arată Raw Headers” și ia cifrele de la X-Incident-ID.",
                       "Model de raport SOC",
                       "Un raport complet: ce ai primit și la ce oră; expeditorul și linkul suspect; presiunea (termen, secret); ce ai făcut și ce NU ai făcut."),
    },
    "Client furios: diplomație și politică internă": {
        "scene": "client",
        "hint": "Separă ce poți promite singur de ce are nevoie de aprobare sau de confirmarea Operațiunilor.",
        "hint_detail": "Emailul are: salut, empatie, asumare („mă ocup personal”), următorul pas cu o oră fermă și încheiere.",
        "clues": [
            clue("message", "Escaladare VIP",
                 "De la: Doamna Marinescu, Norvik Logistic (client VIP)\nPrimit: azi, 09:30\n\nLivrarea întârzie de 5 zile. Dacă nu primesc un răspuns serios azi, reziliem contractul.",
                 prop="message"),
            clue("policy", "Dosar politică SLA",
                 "Client VIP: răspuns în aceeași zi\nPoți: confirma preluarea cazului, escalada prioritar, promite o actualizare la o oră fermă\nCompensații: se aprobă doar de director\nDate de livrare: se comunică numai după confirmarea Operațiunilor",
                 back="Notă pe verso:\n„PIN dosar: ultimele 3 cifre ale comenzii, urmate de numărul zilelor de întârziere.”",
                 back_label="Întoarce fișa", prop="dossier"),
            clue("note", "Istoric comandă",
                 "Client din: 2021\nComandă: NL-7302\nContract: anual\nIncident anterior: rezolvat după un telefon și o actualizare scrisă",
                 prop="history"),
        ],
        "chest": chest("dossier", "Dosar confidențial blocat cu PIN", "3025",
                       "Dosarul conține ce a aprobat deja directorul pentru Norvik.",
                       "Fișa SLA are ceva notat pe verso.",
                       "Ultimele 3 cifre din NL-7302, apoi numărul zilelor de întârziere din mesajul clientei.",
                       "Nota directorului",
                       "Poți promite azi: escaladare prioritară și o actualizare scrisă până la ora 15:00. Nicio compensație fără aprobare."),
    },
    "Escaladare către management: fapte clare, fără dramă": {
        "scene": "boardroom",
        "hint": "Un director caută trei lucruri: ce este în joc, de ce s-a întâmplat și ce trebuie să decidă, până când.",
        "hint_detail": "Brief în patru rânduri: Impact (cifre), Cauza confirmată, Soluția cu cost și aprobarea cerută, ETA.",
        "clues": [
            clue("board", "Dashboard metrici incident",
                 "Client: Norvik Logistic\nÎntârziere: 5 zile\nContract: 180.000 EUR pe an\nRisc: reziliere fără plan de remediere",
                 prop="dashboard"),
            clue("log", "Log erori server depozit",
                 "07:12  ERROR E-503  sistem de expediere indisponibil\n07:14  ERROR E-503  comanda NL-7302 neexpediată\n11:15  INFO         Operațiuni: blocaj în depozit confirmat",
                 prop="log"),
            clue("voucher", "Memo executiv: transport",
                 "Furnizor: curier dedicat\nCost suplimentar: 1.200 EUR\nDurată: 48 de ore de la aprobare\nOferta expiră: azi, 14:00",
                 back="„Canal Boardroom: ultimele două cifre ale codului de eroare, apoi ora la care expiră oferta.”",
                 back_label="Întoarce memo-ul", prop="memo"),
        ],
        "chest": chest("channel", "Canal securizat Boardroom", "0314",
                       "Linia directă cu directorul. Patru cifre.",
                       "Memo-ul executiv are o notă pe spate.",
                       "Din E-503 iei „03”, iar oferta expiră la ora 14.",
                       "Cum citește directorul",
                       "Patru rânduri: Impact. Cauză (numai ce e confirmat). Soluție, cu costul și decizia cerută. ETA."),
    },
}

# Amprentele probelor livrate de versiunea anterioară: dacă autorul nu le-a modificat, primesc probele noi.
PREVIOUS_CLUES = {
    "Aeroportul Heathrow: verificare și detalii": "4f0c50d3686fc766",
    "Recepția hotelului: rezolvare de probleme": "f5ca996309a021db",
    "Biroul de obiecte pierdute: descriere și sinteză": "7da63a82bc1db7b8",
    "Triaj phishing și atenție la detalii": "6673fdf8f7d19278",
    "Client furios: diplomație și politică internă": "61cfcf41f77d1637",
    "Escaladare către management: fapte clare, fără dramă": "0028ee46d05d625f",
}


def fingerprint(clues: list[dict]) -> str:
    return hashlib.sha1(json.dumps(clues, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]

# Povestirile din prima versiune: camerele neschimbate de autor primesc textul nou la actualizare.
LEGACY_STORIES = {
    'Triaj phishing și atenție la detalii': "Luni, 08:47. În inbox:\n\nDe la: Director General <ceo@compania-group-secure.co>\nSubiect: URGENT și confidențial\n\n„Sunt în ședință, nu mă suna. În următoarele 30 de minute autentifică-te aici și aprobă plata: http://portal-compania.login-verify.net. Contez pe discreția ta.”\n\nDomeniul oficial al companiei este compania.ro.",
    'Client furios: diplomație și politică internă': "09:30. Doamna Marinescu, client VIP (Norvik Logistic), scrie: „Livrarea întârzie de 5 zile. Dacă nu primesc un răspuns serios azi, reziliem contractul.”\n\nPolitica internă: poți confirma preluarea cazului, escalada prioritar și promite o actualizare la o oră clară. Compensațiile se aprobă doar de director. Nu comunici o dată de livrare neconfirmată de Operațiuni.",
    'Escaladare către management: fapte clare, fără dramă': "11:15. Operațiunile confirmă: un blocaj în depozit a oprit expedierea. Există un transport alternativ care ajunge în 48 de ore și costă în plus 1.200 EUR. Contractul Norvik valorează 180.000 EUR pe an. Directorul îți cere un brief în câteva rânduri.",
}

# Răspunsuri istorice (aceeași ordine ca întrebările: 3 camere x 3).
HISTORY = [
    {
        "mission": "london", "mode": "anonymous", "days_ago": 21, "code": "LDN7KQ",
        "players": {
            "1024": ("Baterie", ["B", "A", "I miss my flight. Give me another flight to Edinburgh right now.",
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
            "1024": ("Andrei Popescu", ["B", "B", "Hello, I am sorry, I missed my flight to Edinburgh because of a delay. Could you please put me on the next flight? Thank you.",
                                        "B", "B", "Good evening. I'm afraid there is a mistake with my booking. I reserved a double room for 3 nights. Could you check it please? Thank you.",
                                        "A", "A", "Hello, I lost a small black backpack at the station this morning. There is a laptop inside. Thank you."]),
            "2048": ("Maria Ionescu", ["B", "B", "Good afternoon. I'm sorry to bother you, but I missed flight BA 412 to Edinburgh because my plane was delayed. Could you please rebook me on the next flight? Thank you very much.",
                                       "B", "B", "Good evening. I'm afraid there seems to be a problem with my booking. I reserved a double room for 3 nights, but I see a single room. Could you please correct it? Thank you.",
                                       "A", "B", "Hello, I lost a small blue backpack with a white label. Inside there are my documents and keys. I last had it on the train at 9:30. Please call me on 07700 900456. Thank you."]),
        },
    },
    {
        "mission": "crisis", "mode": "anonymous", "days_ago": 6, "code": "CRZ9WT",
        "players": {
            "1024": ("Tastatură", ["B", "C", "Bună ziua, am primit un email suspect de la director cu un link ciudat. Nu am dat click. Mulțumesc",
                                   "B", "A", "Bună ziua, ne pare rău pentru întârziere. Nu e vina mea, depozitul a greșit. Vom reveni mâine. Cu stimă",
                                   "B", "B", "Impact: clientul vrea reziliere. Cauza este un blocaj în depozit. Propun transport alternativ, 1200 EUR, solicit aprobare."]),
            "2048": ("Stilou", ["B", "C", "Bună ziua, raportez un email suspect primit la 08:47. Expeditorul are un domeniu fals, iar linkul duce pe alt site. Mesajul cere urgent o plată. Nu am dat click și nu am răspuns. Cu stimă",
                                "B", "B", "Stimată doamnă Marinescu, înțeleg situația și îmi cer scuze pentru întârziere. Îmi asum cazul și am escaladat prioritar. Vă voi trimite o actualizare până astăzi la ora 15:00. Cu stimă",
                                "B", "B", "Impact: întârziere de 5 zile și risc de reziliere a contractului de 180.000 EUR. Cauza: blocaj în depozit. Soluție: transport alternativ, cost 1.200 EUR, solicit aprobarea. ETA: 48 de ore."]),
        },
    },
]

REAL_NAMES = {"1024": "Andrei Popescu", "2048": "Maria Ionescu"}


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
    players = {}
    for pin, name in REAL_NAMES.items():
        player = services.create_player(db, pin=pin)
        player.known_real_name = name
        players[pin] = player
    db.commit()

    for run in HISTORY:
        mission = missions[run["mission"]]
        start = utcnow() - timedelta(days=run["days_ago"])
        session = LiveSession(
            mission_id=mission.id, author_id=author.id, session_code=run["code"],
            identity_mode=run["mode"], status="completed", created_at=start, ended_at=start + timedelta(minutes=30),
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
        db.commit()


def upgrade_demo_content() -> int:
    """Aduce misiunile demo dintr-o bază mai veche la zi (probe, decor, indicii, cufere).

    Atinge numai șabloanele demo și numai camerele create înainte de cifru (chest NULL).
    Probele și textele se înlocuiesc doar dacă sunt exact cele livrate; scorurile și istoricul rămân.
    """
    specs = {spec["title"]: spec for spec in (LONDON, CRISIS)}
    changed = 0
    with SessionLocal() as db:
        missions = db.scalars(select(Mission).where(Mission.is_template.is_(True), Mission.title.in_(specs)))
        for mission in missions:
            rooms = {room["title"]: room for room in specs[mission.title]["rooms"]}
            for room in mission.rooms:
                spec = rooms.get(room.title)
                if spec is None or room.chest_puzzle_json is not None:
                    continue
                dossier = DOSSIERS[room.title]
                if room.clues_json is None or fingerprint(room.clues_json) == PREVIOUS_CLUES[room.title]:
                    room.clues_json = dossier["clues"]
                    room.chest_puzzle_json = dossier["chest"]
                    room.hint_detail = room.hint_detail or dossier["hint_detail"]
                    room.hint_text = dossier["hint"] if not room.hint_text else room.hint_text
                else:  # autorul are probe proprii: cifrul nostru nu s-ar putea deduce din ele
                    room.chest_puzzle_json = {}
                room.scene_key = room.scene_key or dossier["scene"]
                old_story = LEGACY_STORIES.get(room.title, spec["story"].replace("BA 412", "BA 1442"))
                if room.narrative_story == old_story:
                    room.narrative_story = spec["story"]
                _upgrade_free_text(room, spec)
                changed += 1
        db.commit()
    return changed


def _upgrade_free_text(room: Room, spec: dict) -> None:
    new = next(q for q in spec["questions"] if q["q_type"] == "free_text")
    for question in room.questions:
        if question.q_type != "free_text" or question.prompt_text != new["prompt_text"]:
            continue
        data = dict(question.rubric_json or {})
        data.setdefault("channel_title", new["rubric_json"]["channel_title"])
        if data.get("ideal_answer") == new["rubric_json"]["ideal_answer"].replace("BA 412", "BA 1442"):
            data["ideal_answer"] = new["rubric_json"]["ideal_answer"]
        question.rubric_json = data  # dicționar nou: SQLAlchemy vede modificarea


def add_missing_templates() -> int:
    """Bazele create de o versiune mai veche primesc și misiunile demo apărute între timp."""
    with SessionLocal() as db:
        owner = db.scalar(select(Mission.author_id).where(Mission.is_template.is_(True), Mission.title == LONDON["title"]))
        if owner is None or db.scalar(select(Mission.id).where(Mission.title == MUSEUM["title"], Mission.is_template.is_(True))):
            return 0
        db.add(build_mission(owner, MUSEUM))
        db.commit()
        return 1


def seed_if_empty() -> bool:
    with SessionLocal() as db:
        if db.scalar(select(Author.id).limit(1)):
            return False
        if config.DEMO_MODE:
            author = Author(
                email=config.DEMO_EMAIL, password_hash=security.hash_password(config.DEMO_PASSWORD),
                full_name="Profesor Demo", role_type="teacher",
            )
        else:  # fără cont demo: șabloanele aparțin unui cont tehnic în care nu se poate intra
            author = Author(
                email="sabloane@constructed.local", password_hash=security.hash_password(secrets.token_urlsafe(32)),
                full_name="Șabloane ConstructEd", role_type="teacher",
            )
        db.add(author)
        db.flush()
        missions = {key: build_mission(author.id, spec) for key, spec in (("london", LONDON), ("crisis", CRISIS), ("museum", MUSEUM))}
        db.add_all(missions.values())
        db.commit()
        if config.DEMO_MODE:
            _seed_history(db, author, missions)
        return True


if __name__ == "__main__":
    if "--reset" in sys.argv:
        import models  # noqa: F401

        Base.metadata.drop_all(engine)
        print("Datele vechi au fost șterse.")
    init_db()
    if seed_if_empty():
        print("Date demo create.")
    else:
        rooms, added = upgrade_demo_content(), add_missing_templates()
        if rooms:
            print(f"Am completat dosarele pentru {rooms} camere demo.")
        if added:
            print("Am adăugat misiunea demo nouă.")
        if not rooms and not added:
            print("Există deja date; nu am modificat nimic.")
