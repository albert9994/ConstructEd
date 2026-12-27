# ConstructEd

ConstructEd transformă o lecție sau un training într-un escape room pe telefon. Jucătorii scanează un QR, caută prin scene desenate, întorc bilete pe spate, sparg cufere cu cifru și scriu răspunsuri care primesc punctaj pe loc. Profesorul sau omul de HR vede totul live.

Rulează pe un singur calculator, în rețeaua locală: FastAPI, SQLite și JavaScript simplu, fără build step și fără nimic descărcat de pe internet în timpul jocului.

[Cum funcționează, cu diagrame](HOW_IT_WORKS.md)

## Pornire (Python 3.11 sau mai nou)

```sh
sh start.sh
```

sau, pas cu pas:

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Pe Debian / Ubuntu, dacă `venv` lipsește: `sudo apt install python3-venv`. Pe Windows: `py -m venv .venv`, `.venv\Scripts\activate`, apoi aceleași comenzi.

Terminalul afișează două adrese: una pentru calculator (`http://localhost:8000`) și una pentru telefoane (`http://192.168.x.x:8000`). Baza de date (`data/constructed.db`) se creează și se populează la prima pornire.

> `uvicorn main:app --reload` e bun pentru dezvoltare, dar ascultă doar pe calculatorul tău. La clasă pornește cu `python main.py`, altfel telefoanele nu pot intra.

## Conturi și date demo

| | |
|---|---|
| Autor | `profesor@demo.ro` / `demo1234` (buton „Completează date demo”) |
| Jucători cu istoric | PIN `1024` (Andrei Popescu), PIN `2048` (Maria Ionescu) |
| Misiuni | „Operațiunea London Express” și „Enigma de la British Museum” (educație), „Audit de Criză” (corporate) |

`python seed.py --reset`, cu serverul oprit, șterge tot și readuce datele inițiale. Pentru o prezentare, urmează [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md).

## Ce face jucătorul

- **Explorează scena.** Fiecare cameră are o ilustrație cu obiecte care pulsează până sunt atinse. Ce examinează intră în inventar și rămâne la îndemână, inclusiv în timp ce scrie.
- **Caută detaliile ascunse.** Unele documente se întorc pe spate; altele au un buton de verificare, cum ar fi antetul complet al unui email sau comparația cu registrul hotelului.
- **Sparge cufărul.** Cifrul de 3 sau 4 cifre e ascuns în probe. Rotițele merg cu degetul, cu butoanele sau de la tastatură. După două indicii se poate cere cifrul, ca nimeni să nu rămână blocat.
- **Deschide lacătele pe rând.** Ultimul lacăt al camerei cere cufărul deschis. Răspunsul liber se scrie într-o consolă care face parte din poveste, cu un contor care devine verde la numărul minim de cuvinte.
- **Evadează.** La final primește confetti, un badge, rezultatul pe competențe și raportul complet.

Sunetele sunt generate în browser și se opresc din butonul de difuzor. Probele, indiciile și cufărul nu schimbă scorul.

## Ce face Game Master-ul

- Lansează o sesiune **anonimă** sau **identificată** și urmărește progresul live (actualizare la 3 secunde), cu pauză și încheiere.
- **Walkie-talkie:** trimite un mesaj (scris sau din cele rapide) tuturor jucătorilor din sesiune. Apare în câteva secunde ca banner, cu un sunet scurt dacă nu e pe mut. Cine intră în joc după mai mult de 10 minute nu mai vede mesajul vechi.
- **Creează cu Asistentul:** categorie, subiect, nivel și ton dau o schiță de 3 camere. Cu `GEMINI_API_KEY` sau `OPENAI_API_KEY` o scrie un model AI (verifică tot ce produce, inclusiv dacă cifrurile reies din probe). Fără cheie vine din șabloane: întrebările verifică metoda de lucru, iar din noțiunile scrise ca „termen = explicație” (cel puțin 3) se fac grile din materie.
- **Exportă / Importă JSON:** o misiune întreagă într-un fișier de cel mult 500 KB, de dat unui coleg. Importul refuză fișierele cu câmpuri necunoscute, tipuri greșite sau cod HTML. Fișierul conține răspunsurile și cifrurile, deci nu-l trimite elevilor.
- **Mod Proiector:** QR mare, cod, numărul de conectați și câți sunt în fiecare cameră sau au evadat. Fără nume și fără note pe ecran.
- **Exportă CSV:** participanți, PIN, punctaj pe cameră, total, badge-uri și ora. Separatorul e `;` și zecimalele au virgulă, ca în Excel cu setări românești.
- **Printează / Salvează PDF:** sumarul sesiunii sau raportul unui jucător.
- **Editează misiuni:** povestea, întrebările și baremul, plus secțiuni pliabile pentru indicii, probe și cufăr. Misiunile cu răspunsuri sau cu o sesiune deschisă sunt blocate; folosește „Duplică”.

## Înainte de o oră sau un workshop

1. Calculatorul și telefoanele trebuie să fie în aceeași rețea. Unele rețele de școală sau firmă blochează traficul între dispozitive; atunci folosește un hotspot.
2. Permite portul 8000 în firewall (Ubuntu: `sudo ufw allow 8000/tcp`).
3. Testează o dată de pe un telefon, scanând QR-ul sesiunii.
4. **Închide accesul demo**, altfel oricine din rețea intră ca profesor și vede răspunsurile. Copiază `.env.example` în `.env`, pornește o dată, creează-ți contul, apoi pune `DEMO_MODE=false` și `ALLOW_REGISTRATION=false` și repornește.
5. QR-urile conțin adresa calculatorului. Dacă IP-ul se schimbă, QR-urile vechi nu mai merg, dar PIN-ul merge.

## Acces din internet (reverse proxy sau Cloudflare Tunnel)

1. În `.env`: `PUBLIC_BASE_URL=https://constructed.exemplu.ro`, `HOST=127.0.0.1`, `DEMO_MODE=false`, `ALLOW_REGISTRATION=false`. **Fă-ți contul înainte să publici adresa**: cu contul demo deschis, oricine din lume ar intra ca profesor.
2. Cloudflare Tunnel: `cloudflared tunnel --url http://127.0.0.1:8000` pentru o probă; pentru domeniul tău, un tunel cu nume care trimite spre același URL.
3. Cu nginx sau alt proxy, păstrează antetul `Host` și trimite `X-Forwarded-Proto` și `X-Forwarded-For` (`proxy_set_header Host $host;` etc.).
4. QR-urile folosesc atunci adresa publică, iar cookie-urile primesc `Secure`. Proxy pe alt calculator: pune IP-ul lui în `FORWARDED_ALLOW_IPS`.
5. Pornire automată după repornire: vezi [`deploy/constructed.service`](deploy/constructed.service).

## Actualizare dintr-o versiune mai veche

Oprește serverul, fă o copie (`cp -r data ../constructed-data-backup`), apoi pornește versiunea nouă. Coloanele noi se adaugă singure, fără ștergeri, camerele demo primesc scenele și cuferele, iar misiunea de la British Museum apare în listă (dacă o ștergi, revine la următoarea pornire). Textele demo pe care le-ai modificat rămân neschimbate. Copiile de misiuni făcute înainte nu primesc cufere: adaugă-le din editor sau duplică din nou șablonul.

## Evaluarea răspunsurilor (`evaluator.py`)

Deterministă, fără AI în timpul jocului.

1. **Structură** (implicit 20%): număr minim de cuvinte, salut, încheiere, detaliu concret.
2. **Concepte** (restul): un singur alias găsit dă punctele conceptului; se compară rădăcinile, fără diacritice.
3. **Capcane de ton:** fiecare expresie interzisă scade implicit 15% din punctaj.

Fiecare întrebare are o singură încercare. Pragul camerei nu blochează accesul, doar marchează camera „De consolidat”.

**Limită de știut:** evaluarea caută cuvinte și expresii, nu înțelege sensul. O înșiruire de cuvinte-cheie poate lua punctaj. Pentru note oficiale, verifică răspunsurile din raport.

## Barem automat (`rubric_generator.py`) și asistentul de misiuni (`wizard.py`)

Folosit doar când configurezi o întrebare. Cu `GEMINI_API_KEY` sau `OPENAI_API_KEY` în `.env` cere baremul unui LLM; fără cheie sau la eroare folosește un generator local, mai simplu. Verifică bifele, adaugă aliasuri și probează cu „Testează baremul”.

Cu cheie API, cerința și răspunsul ideal (la barem) sau subiectul și noțiunile (la asistent) ajung la furnizorul ales. Nu trimite date personale.

## Securitate și limite

- Parole cu bcrypt, sesiuni JWT în cookie HttpOnly, limitare a încercărilor de parolă, PIN și cod.
- **PIN-ul de 4 cifre nu este o parolă puternică.** Un coleg insistent poate nimeri PIN-ul altcuiva. Nu lega de el date sensibile. Sunt maximum 10.000 de jucători.
- În rețeaua locală serverul folosește HTTP. Pentru acces de acasă pune-l în spatele HTTPS.
- Un singur proces de server.
- Fiecare autor vede doar sesiunile și istoricul din sesiunile lui.
- Un jucător priceput poate citi din browser textul de pe spatele documentelor înainte să le întoarcă. Baremul și cifrul nu sunt trimise.

## Teste

```sh
pip install -r requirements-dev.txt
pytest
playwright install chromium
python main.py                      # într-un terminal
python tests/e2e_playwright.py      # în altul; adaugă date de test în baza locală
```

Testele de telefon folosesc emulare de iPhone în Chromium, nu Safari.

## Structură

```
main.py  config.py  database.py  models.py  schemas.py  security.py  deps.py
services.py  evaluator.py  rubric_generator.py  wizard.py  mission_io.py
seed.py  export.py  qr.py  netinfo.py
routers/     auth, missions, sessions, player, pages
templates/   pagini Jinja2
static/      CSS, JavaScript, Tailwind (licență MIT)
deploy/      serviciu systemd
tests/       pytest + Playwright
```
