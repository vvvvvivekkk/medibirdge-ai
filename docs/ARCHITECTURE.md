# Architecture

How MediBridge AI is built, page by page and flow by flow. New to coding? Read sections 1 to 3 first.

## 1. The big picture

There is **one server** and **two apps**. The website and the Android app ask the same server for everything, so rules such as "only doctors with permission can open a record" are written once.

```mermaid
flowchart LR
  W["Website<br/>React, phone and computer"] --> API
  M["Android app<br/>next phase"] -.-> API
  API["Server<br/>Python, FastAPI"] --> DB[("Database<br/>facts, visits, permissions")]
  API --> F[("File store<br/>original papers")]
  API --> AI["AI reader<br/>Claude"]
```

| Part | What it does | Now | For real use |
| --- | --- | --- | --- |
| Website | The screens | React, TypeScript, Vite | Same |
| Server | Rules, login, data | FastAPI | Same, behind https |
| Database | Stores facts | SQLite file | PostgreSQL |
| File store | Stores original papers | A folder | Encrypted cloud storage in India |
| AI | Reads papers, answers questions | Claude API | Same, after a privacy and contract review |

## 2. How the doctor knows the history at the appointment

```mermaid
sequenceDiagram
  actor P as Patient
  participant S as MediBridge
  actor D as Doctor
  P->>S: Books a time and chooses "Yes, share it"
  S->>S: Creates permission for this doctor only
  D->>S: Opens the appointment list
  S-->>D: Allergies, current medicines, conditions, things to check
  D->>S: Opens the full record
  S->>S: Writes it in the patient's access log
  Note over P,D: The consultation
  D->>S: Saves diagnosis, new medicines, stopped medicines
  S-->>D: Warns if a medicine clashes with a recorded allergy
  S-->>P: The record is updated for the next visit
```

| Situation | How the doctor gets access | How long |
| --- | --- | --- |
| Booked and shared | Automatic, before the patient arrives | From booking until 24 hours after the appointment |
| Booked, not shared | Patient taps "Share my history" later, or shows a code | As above, or 24 hours for a code |
| Walk-in | Patient shows a 6-digit code. It works once, for 10 minutes | 24 hours |
| Cancelled, or patient taps "Stop access" | Access given for that booking, or all access for that doctor, ends at once | None |

Permission goes to **one named doctor**, not to everybody in the hospital. Reception and nurse accounts are not built yet. When they are, reception should see the booking but not medical details.

**Emergency access is not built.** Opening a record without permission needs legal and clinical rules first.

## 3. Pages

### Patient

| Page | Address | What it does |
| --- | --- | --- |
| Welcome | `/` | Explains the app |
| Log in, Register | `/login`, `/register` | Accounts |
| Summary | `/` after login | The same front sheet the doctor sees |
| Papers | `/records` | Take a photo, upload, type in, see the full history |
| One paper | `/document/:id` | The original beside what was copied from it |
| Doctors | `/appointments` | Book, share, cancel |
| Sharing | `/sharing` | Who has access, stop access, make a code, access log |
| Ask | `/ask` | Questions about the record, answered with sources |

### Doctor

| Page | Address | What it does |
| --- | --- | --- |
| Appointments | `/` after login | Each patient with allergies, medicines and conditions; box for a walk-in code |
| Record: Summary | `/patient/:id` | Front sheet; confirm, correct or reject each entry |
| Record: Full history | `?tab=history` | Every paper and visit by date |
| Record: Add today's visit | `?tab=visit` | Diagnosis, new and stopped medicines, allergy warning |

## 4. The life of one paper

```mermaid
flowchart TD
  A["Photo, PDF or text"] --> B["Original is saved"]
  B --> C["AI copies out the facts"]
  C --> D{"Same name<br/>as the patient?"}
  D -- No --> E["Held back until the<br/>patient confirms it"]
  D -- Yes --> F["Added as<br/>'Not checked yet'"]
  E --> F
  F --> G{"Doctor checks"}
  G -- Correct --> H["Checked by a doctor"]
  G -- Mistake --> I["Corrected copy is added,<br/>old one is kept in the database"]
```

A patient can report a mistake but cannot hide an entry. A doctor will always see that an allergy was recorded and that the patient disagrees.

## 5. What AI does and what plain rules do

| Job | Done by | Why |
| --- | --- | --- |
| Read a photo or scan | AI | Every hospital's paper looks different |
| Answer a question about the record | AI, using only stored facts | People ask in their own words |
| Build the doctor's summary | Plain rules | Same facts must always give the same page |
| Allergy and dose warnings | Plain rules | Must be testable and explainable |
| Decide who can open a record | Plain rules | Never leave security to AI |
| Diagnose or prescribe | The doctor | Not a job for this app |

The code is in [`api/app/ai.py`](../api/app/ai.py) and [`api/app/clinical.py`](../api/app/clinical.py). The allergy list is a **small demo list**, so no warning does not mean a medicine is safe.

## 6. Database

```mermaid
erDiagram
  USERS ||--o{ DOCUMENTS : has
  USERS ||--o{ FACTS : has
  USERS ||--o{ APPOINTMENTS : books
  USERS ||--o{ CONSENTS : gives
  USERS ||--o{ ACCESS_LOG : "is shown"
  APPOINTMENTS ||--o| CONSENTS : creates
  APPOINTMENTS ||--o| VISITS : "ends as"
  DOCUMENTS ||--o{ FACTS : "source of"
  VISITS ||--o{ FACTS : "source of"
  FACTS ||--o| FACTS : replaces
```

`FACTS` is the most important table. One row is one allergy, condition, medicine, test result or procedure, with its date, its source and whether a doctor has checked it.

## 7. Security

Built:

- Passwords are stored as scrypt hashes. Logins last 12 hours and can be ended.
- New doctor accounts are blocked until an administrator approves their registration number.
- Every medical address on the server goes through one check, `open_record`.
- Codes and logins have a limit on wrong tries.
- File type is decided from the content, with a 10 MB limit.
- Viewing, adding, checking and sharing are written to a log the patient can read.

Needed before real patients:

- Phone OTP login and a second step for doctors
- Encrypted storage, backups and a tested restore
- Account deletion and data export
- An independent security test
- A legal review for the Digital Personal Data Protection Act and medical device rules
- A pharmacist-reviewed drug database

## 8. Android app plan

The website already works on phones and can be added to the home screen. For a real Android app:

1. Add **Capacitor** to `web/`. It puts the same React screens inside an Android project, so nothing is built twice.
2. Open the `android/` folder in **Android Studio** to run it on an emulator or your phone.
3. Make the app log in with `client: "mobile"` and keep the returned token in Android's secure storage. The server already supports this.
4. Set the server's https address in the app, and allow the app's address on the server (CORS).
5. Add the native camera, then appointment notifications.
6. Test, then make a signed build for the Play Store.

A separate Kotlin app is only worth it if the app later needs something Capacitor cannot do.

## 9. Roadmap

| Phase | Work | State |
| --- | --- | --- |
| 1 | Records, sharing, appointments, doctor summary, visit update | Built |
| 2 | Test AI reading on sample papers, Telugu and Hindi screens | Next |
| 3 | Android app | Planned |
| 4 | Hospital accounts: reception, nurses, doctor timings | Planned |
| 5 | ABHA and ABDM connection, insurance and scheme help | Planned |
| 6 | Small pilot with approvals | After the safety list above |
