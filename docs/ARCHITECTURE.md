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

## 2. How the hospital opens a record

The patient owns the record, like documents in DigiLocker. The hospital uses MediBridge software and opens it with the patient's OTP.

```mermaid
sequenceDiagram
  actor P as Patient
  participant S as MediBridge
  actor R as Reception
  actor D as Doctor
  P->>R: Gives health ID or phone number
  R->>S: Types it and chooses the doctor
  S-->>P: Shows an OTP with the hospital's name
  P->>R: Tells the OTP
  R->>S: Types the OTP
  S-->>R: Name and date of birth only
  S-->>D: Allergies, medicines, conditions, test results
  Note over P,D: The consultation
  D->>S: Saves diagnosis, medicines and food advice
  S-->>P: Updated record, reminders and food advice
```

| Rule | Value |
| --- | --- |
| OTP | 6 digits, 5 minutes, works once, ends after 5 wrong tries |
| Who gets access | One named doctor, not the whole hospital |
| How long | 24 hours, or until the patient stops it |
| Reception | Sees name, date of birth and time. Never medical details |
| Wrong ID | The hospital gets the same answer as for a real ID, so it cannot find out who has an account |

A doctor can also do this without a receptionist. Patients can book ahead and share when booking; that access lasts until 24 hours after the appointment.

**The OTP appears inside the patient's app.** SMS is not connected yet. It needs an SMS company and sender registration in India. The place to add it is marked in `ask_for_record` in `api/app/main.py`.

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
| Daily | `/daily` | Medicines to take today, reminders, food |
| Hospital | `/hospital` | Health ID, who has access, stop access, access log |
| Book a doctor | `/appointments` | Book, share, cancel |
| Ask | `/ask` | Questions, simple explanations, what to ask the doctor |

An OTP request appears on top of every patient page.

### Reception

| Page | Address | What it does |
| --- | --- | --- |
| Reception | `/` after login | Ask for a record, enter the OTP, see today's patients |

### Doctor

| Page | Address | What it does |
| --- | --- | --- |
| Patients | `/` after login | Open with OTP; each patient with allergies, medicines and conditions |
| Record: Summary | `/patient/:id` | Front sheet; confirm, correct or reject each entry |
| Record: Full history | `?tab=history` | Every paper and visit by date |
| Record: Add today's visit | `?tab=visit` | Diagnosis, new and stopped medicines, food advice, allergy warning |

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
| Explain the record in simple words, prepare questions | AI, using only stored facts | Same reason, in the patient's language |
| Suggest a day of food | AI, then checked by rules | Rules drop meals that match a recorded allergy |
| Decide who must not get a food plan | Plain rules | Kidney disease, pregnancy, insulin and similar need a professional |
| Medicine reminder times | Plain rules, confirmed by the patient | A wrong time could cause harm |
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
  USERS ||--o{ ACCESS_REQUESTS : "gets OTP for"
  ACCESS_REQUESTS ||--o| CONSENTS : creates
  FACTS ||--o| REMINDERS : has
  REMINDERS ||--o{ DOSE_LOG : "marked in"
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
- New doctor and reception accounts are blocked until an administrator approves them.
- Every medical address on the server goes through one check, `open_record`.
- OTPs and logins have a limit on wrong tries.
- File type is decided from the content, with a 10 MB limit.
- Viewing, adding, checking and sharing are written to a log the patient can read.

Needed before real patients:

- SMS to confirm phone numbers and send OTPs, and a second login step for hospital staff
- A proper list of hospitals. Today, reception and doctors are matched by the hospital name they typed
- A dietitian's review of the food plans
- Encrypted storage, backups and a tested restore
- Account deletion and data export
- An independent security test
- A legal review for the Digital Personal Data Protection Act and medical device rules
- A pharmacist-reviewed drug database

## 8. Daily care

**Medicine reminders.** Only current medicines that a doctor has checked can have reminders. "Twice a day" or "1-0-1" becomes suggested times, and the patient confirms them. If the wording is unclear, such as "once a week" or "if needed", the app suggests nothing. When a doctor stops a medicine, its reminder disappears.

**Alarms.** A website cannot reliably ring a phone, so the patient adds alarms to the phone calendar. They say "Medicine time" without a name, because an old alarm must never tell someone to take a stopped medicine. The Android app will have its own notifications.

**Food.** The doctor's advice is shown first. The suggestion covers one day, has no calorie or weight targets, and says a doctor has not checked it.

## 9. Android app plan

The website already works on phones and can be added to the home screen. For a real Android app:

1. Add **Capacitor** to `web/`. It puts the same React screens inside an Android project, so nothing is built twice.
2. Open the `android/` folder in **Android Studio** to run it on an emulator or your phone.
3. Make the app log in with `client: "mobile"` and keep the returned token in Android's secure storage. The server already supports this.
4. Set the server's https address in the app, and allow the app's address on the server (CORS).
5. Add the native camera, then notifications for OTP requests and medicines.
6. Test, then make a signed build for the Play Store.

A separate Kotlin app is only worth it if the app later needs something Capacitor cannot do.

## 10. Roadmap

| Phase | Work | State |
| --- | --- | --- |
| 1 | Records, OTP access, reception, doctor summary, visit update, reminders, food, assistant | Built |
| 2 | Test all AI jobs on sample papers, connect SMS | Next |
| 3 | Android app | Planned |
| 4 | Nurses, reception adding new patients, doctor timings, all screens in Telugu and Hindi | Planned |
| 5 | ABHA and ABDM connection, insurance and scheme help | Planned |
| 6 | Small pilot with approvals | After the safety list above |
