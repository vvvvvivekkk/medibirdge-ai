/** Every shape the server sends or accepts. Keep this the only place they are written down. */

export type Role = "patient" | "doctor" | "staff";

export type User = {
  id: number; role: Role; name: string; email: string; ai: boolean;
  health_id?: string; phone?: string; food?: string; dob?: string; sex?: string; blood_group?: string; emergency_contact?: string;
  speciality?: string; hospital?: string; approved?: boolean;
};
export type Session = { user: User; token?: string };

export type Trust = "unverified" | "verified" | "disputed";
export type FactType = "allergy" | "condition" | "medicine" | "lab" | "procedure";
export type Source = { kind: "document" | "visit" | "patient"; id: number | null; label: string };
export type Earlier = { date: string; value: string; unit: string };
export type Fact = {
  id: number; type: FactType; name: string;
  detail: { dose?: string; frequency?: string; duration_days?: number; value?: string; unit?: string };
  date: string; trust: Trust; unclear: boolean; quote: string; stopped_on: string;
  source: Source; ids?: number[]; sources?: Source[]; last_seen?: string; earlier?: Earlier[];
};
export type Flag = { level: "high" | "check"; text: string; fact_ids: number[] };
export type Brief = {
  patient: { id: number; name: string; age: number | null; sex: string; blood_group: string; emergency_contact: string };
  allergies: Fact[]; conditions: Fact[]; medicines: Fact[]; past_medicines: Fact[]; labs: Fact[]; procedures: Fact[];
  flags: Flag[]; missing: string[]; unverified: number; total: number; access_until?: string;
};
export type FactCheck = "confirm" | "correct" | "reject" | "dispute";
export type FactCorrection = { name: string; dose: string; frequency: string; value: string; unit: string };
export type NewFact = { type: FactType; name: string; dose: string; frequency: string; value: string; unit: string; date: string };

export type DocStatus = "reading" | "read" | "needs_typing" | "failed" | "wrong_name";
export type TimelineItem = {
  kind: "document" | "visit" | "told"; id: number; date: string; title: string; subtitle: string;
  doc_kind?: string; status?: DocStatus; complaint?: string; notes?: string; diet?: string; facts: Fact[];
};
export type Doc = {
  id: number; patient_id: number; title: string; kind: string; provider: string; date: string; mime: string;
  status: DocStatus; note: string; facts: Fact[];
};

export type DoctorCard = { id: number; name: string; speciality: string; hospital: string };
export type Preview = { age: number | null; sex: string; allergies: string[]; conditions: string[]; medicines: string[]; flags: Flag[] };
export type Appointment = {
  id: number; starts_at: string; reason: string; status: "booked" | "completed" | "cancelled"; shared: boolean;
  doctor: DoctorCard; patient: { id: number; name: string }; preview?: Preview;
};
/** What reception sees: names and times, nothing medical. */
export type DeskRow = { id: number; starts_at: string; status: Appointment["status"]; patient: { name: string }; doctor: { name: string } };

export type HospitalDoctor = { id: number; name: string; speciality: string };
export type RecordRequest = { id: number; minutes: number };
export type Opened = { patient: string; dob: string; sex: string; doctor: string; patient_id?: number; appointment_id?: number };
export type OtpRequest = { id: number; otp: string; doctor: string; hospital: string; expires_at: string };
export type Consent = { id: number; doctor: string; hospital: string; expires_at: string };
export type LogEntry = { id: number; who: string; action: string; at: string };

export type DoseStatus = "" | "taken" | "skipped";
export type CareMedicine = {
  fact_id: number; name: string; detail: { dose?: string; frequency?: string }; checked: boolean; suggested: string[];
  reminder: { id: number; doses: { time: string; status: DoseStatus }[] } | null;
};
export type CareDay = { day: string; due: number; taken: number; skipped: number };
export type FoodAdvice = { doctor: string; date: string; text: string };
export type FoodPlan = { meals: { when: string; food: string }[]; tips: string[]; message: string; by: "ai" | "rules" };

export type AskTask = "ask" | "explain" | "prepare";
export type AskAnswer = { found: boolean; answer: string; facts: Fact[] };

export type Schedule = { days: number[]; start: string; end: string; slot_minutes: number; break_start: string; break_end: string };

export type SchemeFit = "likely" | "check" | "no";
export type Scheme = { id: string; name: string; fits: SchemeFit; why: string; how_to_check: string; url: string };
export type SchemeResult = { checked_on: string; items: Scheme[]; note: string };
export type Policy = { id: number; title: string; uploaded_at: string; status: "ready" | "unreadable" };
export type PolicyAnswer = { found: boolean; answer: string; quotes: string[]; by: "ai" | "search" };

export type NewMedicine = { name: string; dose: string; frequency: string; duration_days: number };
export type VisitInput = {
  appointment_id: number | null; complaint: string; notes: string; diet: string; warnings_seen: boolean;
  diagnoses: string[]; allergies: string[]; stop_ids: number[]; medicines: NewMedicine[];
};
