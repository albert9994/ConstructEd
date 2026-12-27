# Cum funcționează ConstructEd

## Drumul unui jucător

```mermaid
flowchart TD
    subgraph autor["La pregătire (Game Master)"]
        edit["Editor de misiuni:<br>camere, probe, cifru, indicii, barem"]
        ai["Asistent: model AI (opțional) sau șabloane locale<br>(schiță de misiune și barem; autorul le verifică)"]
        ai -.-> edit
        file["Fișier JSON<br>(export / import)"] <--> edit
    end
    edit --> live["Sesiune live: cod + QR"]
    live --> auth["Intrare fără parolă:<br>QR sau cod, apoi PIN de 4 cifre"]
    auth --> mode{"Mod ales la lansare"}
    mode -->|Anonim| nick["Nickname"]
    mode -->|Identificat| real["Nume real"]
    nick --> scene
    real --> scene
    subgraph room["O cameră (se repetă)"]
        scene["Scenă cu obiecte de atins"] --> inv["Probe în inventar<br>(bilet întors, antet de email, registru)"]
        inv --> chest["Cufăr cu cifru de 3-4 cifre"]
        scene --> locks["Lacăte rezolvate pe rând"]
        chest -->|deschide ultimul lacăt| locks
    end
    locks --> eval
    subgraph eval["Evaluare deterministă, în 3 straturi"]
        s1["1. Structură"] --> s2["2. Concepte și aliasuri"] --> s3["3. Capcane de ton"]
    end
    eval --> report["Feedback și raport"]
    report --> out["Dashboard live, Mod Proiector,<br>CSV, PDF, istoric pe PIN"]
```

În timpul jocului nu se apelează niciun model AI. Același răspuns primește de fiecare dată același punctaj.

## Ce știe browserul și ce rămâne pe server

```mermaid
sequenceDiagram
    participant T as Telefon
    participant S as Server (FastAPI)
    participant D as SQLite
    T->>S: GET /api/play/{id}
    S->>D: camera curentă și progresul
    S-->>T: povestea, probele, lacătul activ (fără barem, fără cifru)
    T->>S: POST /discover (obiect examinat, întors sau comparat)
    S->>D: progress_json
    T->>S: POST /chest {cod}
    S-->>T: închis sau deschis (proba secretă vine doar la deschidere)
    T->>S: POST /answer
    S->>D: punctajul evaluatorului
    S-->>T: feedback și lacătul următor
```

- **Cufărul** blochează doar ultimul lacăt al camerei, iar regula este verificată de server. După două indicii, jucătorul poate cere cifrul, ca nimeni să nu rămână blocat într-o oră de curs. Cufărul nu schimbă scorul; badge-ul „Spărgător de Seifuri” se dă doar dacă toate au fost deschise fără cifrul arătat.
- **Refresh sau alt telefon:** obiectele examinate, cufărul deschis și răspunsurile sunt în baza de date. Ciorna unui răspuns netrimis și treapta de indiciu deschisă rămân în browserul respectiv.
- **Textul de pe spatele unui document** ajunge în browser odată cu proba. Cine știe să deschidă uneltele de dezvoltator îl poate citi; cifrul în sine nu este trimis.

## Walkie-talkie

Mesajul organizatorului se salvează pe sesiune (text, număr de ordine, oră). Telefoanele îl preiau prin interogarea de stare pe care o fac oricum la 4 secunde, deci nu e nevoie de WebSockets. Închiderea bannerului se ține minte în browser; un mesaj nou îl redeschide. Se păstrează doar ultimul mesaj.

## Componente

| Fișier | Rol |
|---|---|
| `routers/player.py` | jocul: stare, descoperiri, cufăr, răspunsuri, avansare |
| `routers/sessions.py`, `export.py` | sesiuni live, proiector, CSV |
| `services.py`, `evaluator.py` | punctaj, badge-uri, progres, raport |
| `mission_io.py`, `wizard.py` | export / import validat strict și schițele de misiuni |
| `seed.py` | misiunile demo: scene, probe, cifruri, indicii |
| `static/js/play.js`, `scenes.js` | ecranul de joc și desenele SVG |
| `static/js/sound.js`, `confetti.js` | sunet sintetizat (Web Audio) și confetti, fără fișiere externe |

Totul se servește local: nu există CDN-uri, fonturi sau imagini descărcate de pe internet.
