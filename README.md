<div align="center">

<img src="web/public/icon.svg" width="76" alt="">

# MediBridge AI

**Your doctor should know your history before you sit down.**

One medical history for every hospital visit. The patient decides who can open it.

[How it works](#at-the-appointment) · [How we use AI](#how-we-use-ai) · [Run it](#run-it) · [Architecture](docs/ARCHITECTURE.md)

</div>

![The doctor's appointment list, showing each patient's allergies, medicines and conditions](docs/screens/web-doctor-appointments.png)

## The problem

Medical history is scattered across hospitals, files and phone photos. A new doctor sees only what the patient carries or remembers. Allergies get missed, tests get repeated, and nobody knows which medicines are current.

MediBridge puts the history on one page and updates it after every visit.

## At the appointment

1. **The patient books** and answers one question: can this doctor read my history?
2. **The doctor sees the key facts in the appointment list:** allergies, current medicines and conditions.
3. **The doctor opens the full record** to see test results, past treatment and the original papers.
4. **The doctor saves today's visit.** New and stopped medicines go into the record.
5. **The next hospital starts from the updated history.**

No appointment? The patient shows a 6-digit code that works once. Access ends after 24 hours, or as soon as the patient stops it. The patient can see who opened the record.

| Patient's summary | Booking and sharing | Doctor's list | Allergy warning |
| :---: | :---: | :---: | :---: |
| <img src="docs/screens/phone-patient-summary.png" width="200" alt="Patient summary on a phone"> | <img src="docs/screens/phone-booking.png" width="200" alt="Booking form asking whether to share the history"> | <img src="docs/screens/phone-doctor-appointments.png" width="200" alt="Doctor's appointment list on a phone"> | <img src="docs/screens/phone-allergy-warning.png" width="200" alt="Warning that amoxicillin clashes with a penicillin allergy"> |

## How we use AI

Storing files does not need AI. **Reading them does.** AI has two jobs here:

| AI's job | What happens | How it helps the patient |
| --- | --- | --- |
| **Reads papers** | Takes a photo, scan or PDF and copies out medicines, doses, allergies, conditions, test results and dates | No typing. Old papers become a history a doctor can read quickly |
| **Answers questions** | "When was my last sugar test?" is answered from the record, with a link to the source | No searching through files |

### What keeps it safe

- **It copies, it does not guess.** Text that is hard to read is marked "hard to read".
- **Nothing is trusted automatically.** Each entry says "Not checked yet" until a doctor confirms it.
- **Every entry shows its source,** so anyone can compare it with the original paper.
- **No source, no answer.** If the record does not contain it, the app says so.
- **Wrong name on the paper?** It is held back until the patient confirms it.

### What AI does not do

AI does not diagnose, prescribe, or decide who can open a record. Allergy and dose warnings use plain rules, so they can be tested. The current allergy list is a small demo list.

> [!NOTE]
> When AI is on, uploaded papers and questions about the record are sent to the Claude API. Tell users this and get their consent before using real data. Without an API key, the app still runs, but reads only typed text and shows that AI is off.

## Features

| Patient | Doctor |
| --- | --- |
| Add papers by photo, file or typing | See key facts before the patient comes in |
| One-page summary and full history | Open the original paper behind any entry |
| Book, share or cancel | Confirm, correct or reject entries |
| Stop access at any time | Get an allergy warning before saving a medicine |
| See who opened the record | Add new medicines and stop old ones |

## Run it

You need [Python 3.11+](https://www.python.org/downloads/) and [Node.js 22+](https://nodejs.org/).

**1. Build the website**

```bash
cd web
npm install
npm run build
```

**2. Start the server**

```bash
cd ../api
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed               # adds imaginary patients and doctors
uvicorn app.main:app
```

**3. Open <http://localhost:8000>**

| Try it as | Email | Password |
| --- | --- | --- |
| Patient | `ramesh@example.com` | `demo-1234` |
| Doctor | `anita@example.com` | `demo-1234` |

**Turn on AI:** copy `api/.env.example` to `api/.env`, add your `ANTHROPIC_API_KEY`, and restart the server.

**Approve a new doctor:** run `python -m app.manage approve doctor@example.com` in `api/`.

**Change the website:** keep the server running, run `npm run dev` in `web/`, and open <http://localhost:5173>.

**Run the tests:** run `python -m pytest` in `api/`.

## Folders

```text
api/app/main.py       addresses the apps call
api/app/ai.py         AI reading and questions
api/app/clinical.py   the doctor's summary and warnings
api/app/security.py   login and permission rules
api/app/models.py     database tables
api/tests/            automatic tests
web/src/pages/        one file for each screen
docs/                 architecture and screenshots
```

## What comes next

- [x] Records, sharing, appointments, doctor's summary and visit update
- [ ] Test AI reading on sample prescriptions
- [ ] Telugu and Hindi
- [ ] Android app from the same screens
- [ ] Hospital reception and nurse accounts
- [ ] ABHA connection, insurance and government scheme help

> [!WARNING]
> This is a prototype. All people in it are imaginary. Do not store real medical records or use it for medical decisions until the [safety list](docs/ARCHITECTURE.md#7-security) is complete.
