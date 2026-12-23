<div align="center">

<img src="web/public/icon.svg" width="76" alt="">

# MediBridge

**Your doctor should know your history before you sit down.**

Like DigiLocker, for your health. Your records stay with you, and a hospital opens them with your OTP.

[How it works](#at-the-hospital) · [How we use AI](#how-we-use-ai) · [Run it](#run-it) · [Test results](#how-well-it-works) · [Android app](docs/ANDROID.md) · [Progress](PROGRESS.md)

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
| Government scheme check, and questions about an insurance policy answered with its exact words | Set working days and appointment times |
| Download all of your own data as one file | |

<p>
<img src="docs/screens/phone-home.png" width="24%" alt="Patient home with the health ID card">
<img src="docs/screens/phone-otp.png" width="24%" alt="The OTP request on the patient's phone">
<img src="docs/screens/phone-daily.png" width="24%" alt="Medicines for today">
<img src="docs/screens/phone-doctor-record.png" width="24%" alt="The doctor's view of a patient">
</p>

## How well it works

We wrote 135 imaginary typed papers for 30 imaginary patients, with known answers, and ran the app on them
([full results and how to repeat them](api/eval/RESULTS.md)). AI was switched off for this run, so the numbers are
for the simple built-in reader. **The AI reader has not been measured yet.**

| Question | Result |
| --- | --- |
| How many of the true facts does the simple reader find? | 173 of 317 (54.6%). Simple layouts are read well, tables and short forms mostly not |
| Wrong facts shown as trusted | 0 of 16. Every fact stays "not checked" until a doctor confirms it |
| Reminders set for a wrong medicine | 0 of 78 tries |
| Papers of another person held back | 7 of 10. The 3 misses had no readable name |
| A stopped medicine brought back by an old paper | 0 of 7 |

The server has 52 automatic tests, and a browser test walks through every screen at phone and computer size.
An independent security review found no way for one account to read another patient's record; the 10 problems
it did find are fixed and each has a test ([details](docs/SECURITY.md)).

## Android app

The same screens build into an Android app with medicine alarms: `cd web && npm run android:apk`.
It builds, but has not been run on a phone yet. See [docs/ANDROID.md](docs/ANDROID.md).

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

**Run the tests:** run `python -m pytest` in `api/`, and `bash web/e2e/run.sh` for the browser test. See [docs/TESTING.md](docs/TESTING.md).

## Folders

```text
api/app/main.py       addresses the apps call
api/app/ai.py         AI reading and questions
api/app/care.py       medicine times and food
api/app/clinical.py   the doctor's summary and warnings
api/app/security.py   login and permission rules
api/app/models.py     database tables
api/tests/            automatic tests
api/app/coverage.py   government schemes and insurance questions
api/eval/             imaginary papers and the measurements on them
web/src/pages/        one file for each screen
web/src/platform.ts   the only file that differs between website and Android app
web/android/          the Android project
web/e2e/              the browser test
docs/                 architecture, plan, testing, security and screenshots
```

## For the team

| File | What it is for |
| --- | --- |
| [PROGRESS.md](PROGRESS.md) | What is done, what is broken, what is next |
| [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md) | Phases, roles, backlog and risks |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Setup, rules and the pull-request checklist |
| [docs/TESTING.md](docs/TESTING.md) | Every test and how to run it |
| [docs/SECURITY.md](docs/SECURITY.md) | Who could misuse what, and what stops them |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Pages, flows, database |

## What comes next

- [x] Records, OTP access, reception, doctor's summary, visit update
- [x] Medicine reminders, food and the assistant
- [x] Schemes and insurance help, doctor timings, download my data
- [x] Measurements on imaginary papers, security review, accessibility review
- [x] Android project that builds
- [ ] Run the Android app on a phone and see an alarm ring
- [ ] Measure the AI reader on the same papers
- [ ] OTP by SMS, for patients without the app open
- [ ] All screens in Telugu and Hindi
- [ ] Nurse accounts, and reception adding new patients
- [ ] ABHA connection

> [!WARNING]
> This is a prototype. All people in it are imaginary. Do not store real medical records or use it for medical decisions until the [safety list](docs/ARCHITECTURE.md#7-security) is complete.
