# Hackathon Scenarios (`constructed-mission` v1)

Two English crisis simulations ready for **one-click import** into ConstructEd (`Missions` → **Import JSON**, or `POST /api/missions/import`). Both strictly conform to `schemas.MissionFile` (`format: "constructed-mission"`, `version: 1`) and use `language: "en"` rubrics tuned for the 3-layer deterministic evaluator (`evaluator.py`).

## Included Missions

| File | Category | Rooms | Est. Time | Purpose |
|---|---|---|---|---|
| `01_zero_hour_breach_corporate.json` | `corporate` | 3 | 18 min | Flagship corporate/tech crisis: Black Friday Eve payment outage, red-herring CDN blame, angry $2.4M ARR CTO, and GDPR boardroom decision. |
| `02_five_minute_demo_classroom_crisis.json` | `education` | 2 | 5 min | Purpose-built **live jury demo**: leaked Capstone folder 10 minutes before stage + venue Wi-Fi collapse pivot. Instant comprehension + dramatic 3-layer grading showcase. |

## Presenter Cheat Sheet (Chest PINs & Answers)

### 1. `Zero-Hour Breach: Payment Gateway Outage`
| Room | Chest | PIN | MCQ Answers |
|---|---|---|---|
| 1. SOC War Room: Triage Under Fire | Emergency Key Terminal | **`7409`** | `B`, `C` |
| 2. Enterprise Desk: The Threatening Anchor Client | CFO & Legal Pre-Approved Brief | **`3085`** | `B`, `A` |
| 3. Boardroom Call: The 10:00 Market Open Decision | Boardroom Secure Line | **`1824`** | `B`, `C` |

### 2. `Demo Crisis: The Leaked Capstone Deck` (Recommended for Live Stage Demo)
| Room | Chest | PIN | MCQ Answers |
|---|---|---|---|
| 1. Team War Room: 10 Minutes to Stage | Faculty Submission Locker | **`2044`** | `B`, `C` |
| 2. Hall B Stage: The 60-Second Pivot | Stage Backup Case | **`312`** | `B` |

## One-Step Import

1. Open the ConstructEd Game Master dashboard and log in.
2. Click **Import JSON** (or POST the file body to `/api/missions/import`).
3. Select either `.json` file from this folder — ConstructEd validates every field strictly and creates a launch-ready mission with scenes, clues, chests, and 3-layer rubrics intact.
