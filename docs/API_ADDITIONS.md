# API additions (contract for this round)

Backend and frontend are being built at the same time against this contract. All existing endpoints and their
response shapes stay exactly as they are. Everything here is additive.

Times are India time strings. Dates are `YYYY-MM-DD`. Errors use `{"detail": "plain sentence"}`.

## App support

- Every endpoint also accepts `Authorization: Bearer <token>` (already true: see `read_token`).
  `POST /api/auth/login` and `/register` with `"client": "mobile"` return `{user, token}`.
- CORS: allow the origins in env `MEDIBRIDGE_APP_ORIGINS` (comma separated; default
  `https://localhost,capacitor://localhost,http://localhost`), methods GET/POST/PUT/PATCH/DELETE,
  headers `Authorization, Content-Type`, **no credentials** (cookies are for the same-origin website only).

## Doctor timings

- `GET /api/doctor/schedule` (doctor) →
  `{"days":[0,1,2,3,4,5], "start":"10:00", "end":"17:00", "slot_minutes":30, "break_start":"13:00", "break_end":"14:00"}`
  `days`: 0 = Monday … 6 = Sunday. `break_start`/`break_end` may both be `""` for no break.
  A doctor who never saved one gets the default above (Mon–Sat).
- `PUT /api/doctor/schedule` (doctor), same body → same body. `slot_minutes` is one of 10, 15, 20, 30, 45, 60.
  422 with a plain sentence when times are out of order.
- `GET /api/doctors/{id}/slots?day=` keeps its shape (`["10:00", ...]`) and now follows that doctor's schedule.
  Existing bookings are never changed by a schedule edit.

## Medicine history

- `GET /api/care/history?days=7` (patient; days 1–30) →
  `[{"day":"2026-12-17","due":3,"taken":2,"skipped":1}, ...]` oldest first, one item per day, ending today.
  `due` counts the dose times of reminders that exist now. Days before a reminder existed may over-count; that is acceptable.

## My data

- `GET /api/me/export` (patient) → a JSON file download (`Content-Disposition: attachment; filename="medibridge-my-data.json"`)
  with profile, all facts (including rejected and superseded, with trust state and source), documents (metadata only),
  visits, appointments, permissions given, reminders, and the access log. Never includes password hashes, tokens or OTPs.

## Coverage help

- `POST /api/schemes/check` (patient), body `{"state":"Telangana","govt_employee":false}` (both optional) →
  ```json
  {"checked_on":"2026-12-23",
   "items":[{"id":"vay-vandana","name":"Ayushman Vay Vandana card","fits":"likely","why":"...","how_to_check":"...","url":"https://beneficiary.nha.gov.in"}],
   "note":"We cannot confirm eligibility. Only the official check can."}
  ```
  `fits` is `"likely"`, `"check"` or `"no"`. Uses the patient's date of birth from their profile.
  Rules only, no AI. The only facts allowed are listed in the backend brief.
- `GET /api/insurance/policies` (patient) → `[{"id":1,"title":"...","uploaded_at":"...Z","status":"ready"|"unreadable"}]`
- `POST /api/insurance/policies` (patient), multipart `file` (PDF or text, same 10 MB limit and content sniffing as documents)
  and optional `title` → `{"id":1,"status":"ready"}`. Policy text is stored for search; it never creates medical facts.
- `DELETE /api/insurance/policies/{id}` (patient, own only) → `{"ok":true}`
- `POST /api/insurance/ask` (patient), body `{"policy_id":1,"question":"Is cataract surgery covered?"}` →
  `{"found":true,"answer":"...","quotes":["exact words from the policy", "..."],"by":"ai"|"search"}`
  With AI off: keyword search returns the best matching passages as `quotes`, `by:"search"`, and `answer` says these are
  matching parts of the policy, not an interpretation. With AI on: the answer must be supported by quotes that really
  occur in the policy text, otherwise `found:false`. Always ends by saying the insurer decides the claim.
