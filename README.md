<div align="center">

<img src="web/public/icon.svg" width="76" alt="">

# MediBridge AI

**Your doctor should know your history before you sit down.**

Like DigiLocker, for your health. Your records stay with you, and a hospital opens them with your OTP.

[How it works](#at-the-hospital) · [How we use AI](#how-we-use-ai) · [Run it](#run-it) · [Architecture](docs/ARCHITECTURE.md)

</div>

![Reception enters the health ID and OTP, and the doctor can then see the history](docs/screens/web-reception-opened.png)

## The problem

Medical history is scattered across hospitals, files and phone photos. A new doctor sees only what the patient carries or remembers. Allergies get missed, tests get repeated, and nobody knows which medicines are current.

MediBridge puts the history on one page and updates it after every visit.

## At the hospital

```mermaid
flowchart LR
  A["Patient gives<br/>health ID"] --> B["Hospital types it<br/>into MediBridge"] --> C["OTP shows on the<br/>patient's phone"] --> D["Patient tells<br/>the OTP"] --> E["Doctor sees<br/>the history"] --> F["Today's visit<br/>is added"]
```

1. **The patient gives a health ID** (12 digits) or phone number at reception.
2. **An OTP appears in the patient's app,** with the hospital's and doctor's name.
3. **The patient tells the OTP.** It works once, for 5 minutes. Without it, nobody can open the record.
4. **The doctor sees** allergies, current medicines, conditions, test results and the original papers.
5. **The doctor saves the visit.** The next hospital starts from the updated history.

Reception sees only names and times. The doctor's access ends after 24 hours, or as soon as the patient stops it. The patient can see who opened the record. Booking ahead and sharing before arrival also works.

| OTP on the patient's phone | Doctor's view | Daily medicines and food | Allergy warning |
| :---: | :---: | :---: | :---: |
| <img src="docs/screens/phone-otp.png" width="200" alt="OTP request on the patient's phone"> | <img src="docs/screens/phone-doctor-patients.png" width="200" alt="Doctor's view of a patient's key facts"> | <img src="docs/screens/phone-daily.png" width="200" alt="Medicine reminders and food for the day"> | <img src="docs/screens/phone-allergy-warning.png" width="200" alt="Warning that amoxicillin clashes with a penicillin allergy"> |

## How we use AI

Storing files does not need AI. **Reading and explaining them does.** One assistant does five jobs:

| AI's job | What happens | How it helps the patient |
| --- | --- | --- |
| **Reads papers** | Takes a photo, scan or PDF and copies out medicines, doses, allergies, conditions, test results and dates | No typing. Old papers become a history a doctor can read quickly |
| **Answers questions** | "When was my last sugar test?" is answered from the record, with a link to the source | No searching through files |
| **Explains the record** | Says what a medicine, test or illness means in English, Telugu or Hindi | The patient understands their own reports |
| **Prepares for a visit** | Suggests questions for the doctor from points that need checking | Nothing important is forgotten |
| **Suggests food** | One day of simple Indian meals that fits the conditions, allergies and the doctor's advice | Everyday help between visits |

**Medicine reminders do not use AI.** They use fixed rules, and only for medicines a doctor has checked.

### What keeps it safe

- **It copies, it does not guess.** Text that is hard to read is marked "hard to read".
- **Nothing is trusted automatically.** Each entry says "Not checked yet" until a doctor confirms it.
- **Every entry shows its source,** so anyone can compare it with the original paper.
- **No source, no answer.** If the record does not contain it, the app says so.
- **Wrong name on the paper?** It is held back until the patient confirms it.
- **Food plans stop when they could harm.** People with kidney disease, pregnancy, insulin and similar are sent to a doctor or dietitian.

### What AI does not do

AI does not diagnose, prescribe, or decide who can open a record. Allergy and dose warnings use plain rules, so they can be tested. The current allergy list is a small demo list.

> [!NOTE]
> When AI is on, uploaded papers, record questions and food requests are sent to the Claude API. Tell users this and get their consent before using real data. Without an API key, the app still runs, but reads only typed text and shows that AI is off.

## Features

| Patient | Doctor |
| --- | --- |
| Add papers by photo, file or typing | See key facts before the patient comes in |
| One-page summary and full history | Open the original paper behind any entry |
| Medicine reminders, with alarms in the phone calendar | Confirm, correct or reject entries |
| Food ideas and the doctor's food advice | Get an allergy warning before saving a medicine |
| Allow, stop and see who opened the record | Add new medicines and stop old ones |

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
| Reception | `desk@example.com` | `demo-1234` |
| Doctor | `anita@example.com` | `demo-1234` |

To see the OTP flow, open the patient in one browser and reception in another (or a private window). Ramesh's health ID is **4821 7395 2046**.

**Turn on AI:** copy `api/.env.example` to `api/.env`, add your `ANTHROPIC_API_KEY`, and restart the server.

**Approve a new doctor or reception account:** run `python -m app.manage approve doctor@example.com` in `api/`.

**Change the website:** keep the server running, run `npm run dev` in `web/`, and open <http://localhost:5173>.

**Run the tests:** run `python -m pytest` in `api/`.

## Folders

```text
api/app/main.py       addresses the apps call
api/app/ai.py         AI reading and questions
api/app/care.py       medicine times and food
api/app/clinical.py   the doctor's summary and warnings
api/app/security.py   login and permission rules
api/app/models.py     database tables
api/tests/            automatic tests
web/src/pages/        one file for each screen
docs/                 architecture and screenshots
```

## What comes next

- [x] Records, OTP access, reception, doctor's summary, visit update
- [x] Medicine reminders, food and the assistant
- [ ] Test AI reading on sample prescriptions
- [ ] OTP by SMS, for patients without the app open
- [ ] All screens in Telugu and Hindi
- [ ] Android app from the same screens
- [ ] Nurse accounts, and reception adding new patients
- [ ] ABHA connection, insurance and government scheme help

> [!WARNING]
> This is a prototype. All people in it are imaginary. Do not store real medical records or use it for medical decisions until the [safety list](docs/ARCHITECTURE.md#7-security) is complete.
