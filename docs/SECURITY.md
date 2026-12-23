# Security

Who could misuse MediBridge AI, what stops them today, what the 2026-12-23 review found, and what is knowingly left open in the prototype.

This is a prototype with imaginary data. It is **not** ready for real medical records. The list of work needed before real patients is in [`ARCHITECTURE.md`, section 7](ARCHITECTURE.md#7-security).

## 1. What we protect

1. **The medical record**: facts (allergies, medicines, conditions, test results), visits and the original papers.
2. **Who can open it**: only the patient, and a doctor the patient allowed.
3. **The truth of the record**: a wrong fact must not look checked, and a checked fact must not change silently.
4. **Whether a person has an account at all.** Having a health record somewhere is private too.

## 2. Threat model in plain words

A threat model is a list of who might misuse the system and how.

| Who | What they might try | What stops it today | What is still weak |
| --- | --- | --- | --- |
| Another patient | Open someone else's record by changing the ID in the address | `open_record` gives a patient only their own record; any other ID answers "Record not found" | – |
| A doctor without permission | Open a record with no consent, or after it ended | `open_record` needs an active consent for that doctor and that patient. Consent ends after 24 hours or when the patient stops it | – |
| A doctor with permission | Look at more than needed, or keep looking later | Access is to one named doctor, for 24 hours. Every view, download, addition and check is in the access log the patient reads | Within 24 hours the doctor sees the whole record. There is no partial sharing |
| Reception staff | Read medical details | Reception routes return names, dates of birth and times only | Reception and doctors are matched by the hospital name they typed. There is no real hospital registry |
| Someone with a hospital account | Guess the OTP | 6 digits, valid 5 minutes, works once, ends after 5 wrong tries, and at most 10 wrong tries per patient per hour across all requests. Parallel guesses cannot share a try | The limiter is in memory (resets on restart, one server only) |
| Someone with a hospital account | Find out who has an account by typing IDs or phone numbers | The answer is the same for a real and an unknown ID | The **register** screen still says when a phone or email is already used |
| A caller pretending to be the hospital (social engineering: tricking a person instead of breaking the software) | Get the patient to read out the OTP | The OTP screen names the hospital and the doctor. Hospital accounts need administrator approval. Access appears in the log and can be stopped | Depends on the patient reading the screen. Approval is done by hand |
| A fake doctor | Register as a doctor | New doctor and reception accounts are blocked until approved with `python -m app.manage approve` | Checking who they really are is manual and not defined |
| Someone guessing passwords | Log in as a user | 8 login tries per email per 10 minutes. scrypt password hashes. A wrong email takes as long as a wrong password | No second login step for hospital staff. In-memory limiter |
| Someone who steals the database file | Read passwords or reuse logins | Passwords are scrypt hashes. Session tokens are stored only as SHA-256 hashes | Medical facts and uploaded files are **not** encrypted on disk. Expired sessions are not deleted |
| Someone uploading a harmful file | Make the browser run it as a web page | The file type is decided from the content, not the name. Only PDF, JPEG, PNG, WebP and plain text are accepted. Text is served as `text/plain`, and every response has `X-Content-Type-Options: nosniff`, so the browser does not guess another type | Size is checked after the body is received. No rate limit on uploads. No virus scan |
| A patient or a paper with crafted text (prompt injection: text written to make an AI ignore its instructions) | Make the assistant say something false or unsafe | Answers must cite stored facts; insurance answers are kept only if their quotes really occur in the policy. The AI cannot change permissions, facts' trust labels or reminders | Fact names typed by a patient reach the assistant prompt unescaped. Not tested with a real key |
| The AI reader making a mistake | Put a wrong medicine or allergy into the record | Every copied fact is "not checked" until a doctor confirms. Reminders only for checked medicines. A paper with another person's name is held back | A paper whose name cannot be read is not name-checked |
| A patient | Hide an allergy from the doctor | A patient can dispute a fact but not remove it; the doctor still sees it, labelled "disputed" | – |
| A developer by accident | Commit keys or real data; log medical text | `.gitignore` covers `.env` and `api/data/`. Error logs record only the kind of error, never the content | No automatic secret scan. No CI |
| The AI provider | Receive private data | The app runs with AI off. The README tells operators to get consent first | No contract or privacy review yet |

## 3. Controls that exist

| Control | Detail | Where |
| --- | --- | --- |
| Single access rule | Every route that touches medical data calls `open_record` first. It returns the patient or refuses | `api/app/security.py` |
| OTP | 6 digits, 5 minutes, one use, 5 wrong tries per request, 10 wrong tries per patient per hour | `api/app/main.py` (`OTP_MINUTES`, `OTP_TRIES`, `ask_for_record`) |
| Limits on asking | A hospital account can ask 60 times an hour; one patient can be asked for 6 times in 10 minutes | `api/app/main.py` |
| Consent | 24 hours, to one doctor, can be stopped by the patient at any time. By appointment: until 24 hours after the appointment | `api/app/main.py`, `active_consent` in `security.py` |
| Access log | Viewing, downloading a file, adding, checking and sharing are written to a log the patient can read | `log` in `security.py` |
| Sessions | Random token; only its hash is stored; lasts 12 hours; log out ends it. Website: HttpOnly, SameSite=Lax cookie. App: Bearer token | `security.py` |
| Passwords | scrypt with a random salt per password | `security.py` |
| Account approval | Doctor and reception accounts cannot act until approved | `doctor_only`, `hospital_only`, `api/app/manage.py` |
| Files | Type from content, 10 MB limit, random stored name, text served as `text/plain`, `nosniff` on every response | `sniff`, `read_upload`, `document_file` in `main.py` |
| No caching of API answers | `Cache-Control: no-store` on `/api`, `Referrer-Policy: no-referrer` | `main.py` |
| CORS (which other websites may call the server) | Only the app origins in `MEDIBRIDGE_APP_ORIGINS`, without cookies | `main.py`, `config.py` |
| Trust labels | Copied facts start "not checked". Corrections add a new fact and keep the old one | `api/app/clinical.py`, `main.py` |
| Rules, not AI, for safety | Permissions, allergy warnings, reminder times and the summary are plain code | `security.py`, `clinical.py`, `care.py` |
| Quiet logs | Errors log the error type only | `main.py` |

## 4. Review of 2026-12-23

An independent security review read the server code and tried to break the rules above.

**Access control:** the review found no route where one account can read another patient's data without consent.

**Findings fixed the same day.** Each has a test in `api/tests/test_review_fixes.py`. H = high, M = medium.

| ID | Problem | Kind |
| --- | --- | --- |
| H1 | An unbounded "for N days" value crashed the summary | Availability, safety |
| H2 | Correcting a stopped medicine made it current again | Record truth |
| M1 | A correction wiped dose and frequency; a multi-fact correction dropped facts | Record truth |
| M2 | OTP responses revealed whether an account exists | Privacy |
| M3 | OTP guesses were limited per request, not per patient | OTP guessing |
| M4 | Guesses sent at the same time could beat the 5-try counter | OTP guessing |
| M5 | An old paper without a date brought back a stopped medicine | Record truth |
| M6 | Doctor file downloads were not in the access log | Audit |
| M7 | Reading a policy PDF blocked the server | Availability |
| M8 | Error logs could contain medical text | Privacy |

## 5. Accepted limits of the prototype

These are known and left open on purpose for now. Each must be closed, or accepted again in writing, before real data. Backlog IDs are in [`DEVELOPMENT_PLAN.md`](DEVELOPMENT_PLAN.md).

| Limit | Risk | Plan |
| --- | --- | --- |
| Register says "phone/email already used" | Someone can find out who has an account | B10 |
| Upload size is checked after the body is received | A very large upload uses memory before it is refused | B9 |
| No rate limit on document uploads | Storage can be filled; AI cost can be run up | B9 |
| Confirm, reject and dispute change trust in place | Only corrections keep history | B12 |
| Patient-typed fact names reach the assistant prompt unescaped | Prompt injection through the record | B13 |
| Cookie `Secure` flag is off unless `COOKIE_SECURE=1` | On plain http the cookie can be read on the network | Set it in every deployment (release checklist) |
| Expired sessions are not deleted | Old rows pile up | B11 |
| Rate limiter is in memory | Resets on restart; does not work across servers | B19 |
| SQLite, no encryption of data or files on disk | Not suitable for a shared service | B17, B18 |
| OTP is shown in the app, not sent by SMS | Patient must have the app open; phone numbers are not verified | B14 |
| A paper whose patient name cannot be read is not name-checked | Another person's facts can enter the record (labelled "not checked") | B5 |
| Brand and generic medicine names are not joined | A dose conflict can be missed | B6 |
| The rule-based reader reads only simple layouts (recall 54.6% on 105 imaginary typed papers) | The summary is incomplete | B1, B7 |
| The AI reader is not evaluated (no API key was available) | Its error rate is unknown | B1 |
| No second login step for hospital staff, no hospital registry | A stolen staff password is enough to ask for OTPs | To be decided |
| No backups, no account deletion | Data loss; a patient cannot leave | B18, B21 |

## 6. Rules for the team

- Imaginary data only, until consent and ethics approval exist.
- Never commit `api/.env`, keys, databases or real papers.
- Legal questions (India's DPDP Act, medical device rules) are answered by a lawyer or the ethics committee, not by the team and not by this document.
- A change to `api/app/security.py`, to permissions or to the OTP flow needs a test and a second reviewer.
- Do not log request bodies, facts, questions or file contents.

## 7. Reporting a problem

Do not put details in a public issue. Tell the team and the guide directly. Say what you did, what you saw and what you expected. A fix follows the pattern in [`TESTING.md`, section 8](TESTING.md#8-how-to-add-a-test-for-a-bug): a failing test first, then the fix, then a line in `PROGRESS.md`. A private reporting address is to be decided.
