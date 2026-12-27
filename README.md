# ConstructEd

Misiuni interactive tip escape room pentru clasă și simulări de criză pentru HR / L&D.
FastAPI + SQLite + HTML/Vanilla JS. Fără build step. Tailwind este inclus local, deci interfața nu are nevoie de internet.

## Pornire (Python 3.11 sau mai nou)

O singură comandă:

```sh
sh start.sh
```

sau manual:

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Pe Debian / Ubuntu, dacă `venv` lipsește: `sudo apt install python3-venv`. Pe Windows: `py -m venv .venv`, `.venv\Scripts\activate`, apoi aceleași comenzi.

Terminalul afișează două adrese: cea de pe calculator (`http://localhost:8000`) și cea pentru telefoane (`http://192.168.x.x:8000`).

> `uvicorn main:app --reload` funcționează pentru dezvoltare, dar ascultă **doar pe calculatorul tău**: telefoanele nu pot intra. La clasă folosește `python main.py`.

Baza de date (`data/constructed.db`) se creează și se populează singură la prima pornire.

## Conturi și date demo

| | |
|---|---|
| Autor | `profesor@demo.ro` / `demo1234` (buton „Completează date demo”) |
| Jucători cu istoric | PIN `1024` (Andrei Popescu), PIN `2048` (Maria Ionescu) |
| Misiuni | „Operațiunea London Express” (educație), „Audit de Criză” (corporate) |

Revenire la datele inițiale (șterge tot): `python seed.py --reset`, cu serverul oprit.

## Înainte de o oră sau un workshop

1. Calculatorul și telefoanele trebuie să fie în **aceeași rețea**. Unele rețele de școală sau firmă blochează traficul între dispozitive; atunci folosește un hotspot.
2. Permite portul 8000 în firewall (Ubuntu: `sudo ufw allow 8000/tcp`).
3. Testează o dată de pe un telefon, scanând QR-ul sesiunii.
4. **Închide accesul demo**, altfel oricine din rețea poate intra ca profesor și vedea răspunsurile. Copiază `.env.example` în `.env` și:
   - pornește o dată, creează-ți contul tău;
   - pune `DEMO_MODE=false` și `ALLOW_REGISTRATION=false`, apoi repornește.
5. Codurile QR conțin adresa calculatorului. Dacă IP-ul se schimbă (altă rețea), QR-urile vechi nu mai merg, dar **PIN-ul merge**. Pentru o adresă fixă setează `PUBLIC_BASE_URL`.

## Cum se folosește

- **Autor:** Misiuni → Lansează → alegi Anonim sau Identificat → proiectezi codul și QR-ul → urmărești progresul (actualizare la 3 secunde) → Pauză / Încheie.
- **Jucător:** scanează QR-ul → „Prima dată aici” (primește PIN + legitimație) sau „Am deja un PIN” → nickname ori nume real → joacă. Refresh-ul sau schimbarea telefonului nu pierd progresul.
- **Editare:** misiunile care au deja răspunsuri sau o sesiune deschisă sunt blocate, ca istoricul să rămână corect. Folosește „Duplică”.

## Ecranul de joc

- **Hartă** a camerelor și **lacăte** rezolvate pe rând: cerința unui lacăt închis nu este trimisă în browser.
- **Probe din dosar** (cel mult 3 pe cameră) și un **indiciu** opțional. Se editează în „Editează” la cameră. Un rând „Etichetă: valoare” apare ca un câmp de document; „Detaliu ascuns” apare abia după apăsare.
- **Consola** pentru răspunsul liber: titlul se alege la întrebare; contorul devine verde la numărul minim de cuvinte.
- Probele și indiciul nu influențează scorul.

**Actualizare de la prima versiune:** repornește serverul. Coloanele noi se adaugă singure, fără ștergeri, iar camerele demo primesc dosarele. Textele demo modificate de tine rămân neschimbate, la fel și copiile misiunilor făcute înainte (poți adăuga probe din editor sau duplica din nou șablonul).

## Evaluarea răspunsurilor (`evaluator.py`)

Deterministă, fără AI la momentul jocului.

1. **Structură** (implicit 20%): număr minim de cuvinte, salut, încheiere, detaliu concret.
2. **Concepte** (restul): un singur alias găsit dă punctele conceptului; se compară rădăcinile, fără diacritice.
3. **Capcane de ton:** fiecare expresie interzisă scade implicit 15% din punctaj.

Fiecare întrebare are o singură încercare. Pragul camerei nu blochează accesul, doar marchează camera „De consolidat”.

**Limită de știut:** evaluarea caută cuvinte și expresii, nu înțelege sensul. O înșiruire de cuvinte-cheie poate lua punctaj. Pentru note oficiale, profesorul ar trebui să verifice răspunsurile din raport.

## Barem automat (`rubric_generator.py`)

Doar la configurarea întrebării. Cu `GEMINI_API_KEY` sau `OPENAI_API_KEY` în `.env` cere baremul unui LLM; fără cheie sau la eroare folosește un generator local. Generatorul local e mai simplu: verifică bifele și adaugă aliasuri, apoi probează cu „Testează baremul”.

Cu cheie API, cerința și răspunsul ideal sunt trimise furnizorului ales. Nu trimite date personale.

## Securitate și limite

- Parole cu bcrypt, sesiuni JWT în cookie HttpOnly, limitare a încercărilor de parolă, PIN și cod.
- **PIN-ul de 4 cifre nu este o parolă puternică.** Un coleg insistent poate nimeri PIN-ul altcuiva. Nu pune pe el date sensibile. Sunt maximum 10.000 de jucători.
- Serverul rulează pe HTTP în rețeaua locală. Pentru acces din internet (de acasă) pune aplicația pe un server cu HTTPS.
- Un singur proces de server (limitarea de încercări e în memorie).
- Fiecare autor vede doar sesiunile și istoricul din sesiunile lui.

## Teste

```sh
pip install -r requirements-dev.txt
pytest
playwright install chromium
python main.py                      # într-un terminal
python tests/e2e_playwright.py      # în altul; adaugă date de test în baza locală
```

## Structură

```
main.py  config.py  database.py  models.py  schemas.py  security.py  deps.py
services.py  evaluator.py  rubric_generator.py  seed.py  qr.py  netinfo.py
routers/     auth, missions, sessions, player, pages
templates/   pagini Jinja2
static/      CSS, JavaScript, Tailwind (licență MIT)
tests/       pytest + Playwright
```
