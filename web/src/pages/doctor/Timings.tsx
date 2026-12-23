import { useEffect, useState, type FormEvent } from "react";
import { api, useAction, useLoad } from "../../api";
import { niceTime } from "../../format";
import type { Schedule } from "../../types";
import { useToast } from "../../components/Toast";
import { Button, Field, LoadProblem, Notice, PageHeader, Problem, Skeleton } from "../../components/ui";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const SLOT_LENGTHS = [10, 15, 20, 30, 45, 60];
const minutes = (t: string) => { const [h, m] = t.split(":").map(Number); return h! * 60 + m!; };

/** How many appointment times one working day gives, so the doctor sees the effect before saving. */
function slotsPerDay(s: Schedule): number {
  if (!s.start || !s.end || minutes(s.end) <= minutes(s.start)) return 0;
  let count = 0;
  for (let t = minutes(s.start); t + s.slot_minutes <= minutes(s.end); t += s.slot_minutes) {
    const inBreak = s.break_start && s.break_end && t < minutes(s.break_end) && t + s.slot_minutes > minutes(s.break_start);
    if (!inBreak) count++;
  }
  return count;
}

export function Timings() {
  const { data, error, reload, loading } = useLoad<Schedule>("/doctor/schedule");
  const [s, setS] = useState<Schedule | null>(null);
  const action = useAction();
  const toast = useToast();
  useEffect(() => { if (data) setS(data); }, [data]);

  const save = (e: FormEvent) => {
    e.preventDefault();
    if (!s) return;
    void action.run(async () => {
      if (!s.days.length) throw new Error("Choose at least one working day.");
      setS(await api<Schedule>("/doctor/schedule", s, "PUT"));
      toast("Timings saved");
    });
  };
  const hasBreak = Boolean(s && (s.break_start || s.break_end));
  return (
    <div className="narrow">
      <PageHeader title="Your timings" lead="Patients can book only inside these hours. Appointments already booked are never changed." />
      <LoadProblem message={error} retry={reload} />
      {loading && <section className="panel"><Skeleton lines={6} /></section>}
      {s && (
        <form className="panel stack" onSubmit={save} data-testid="timings-form">
          <fieldset className="day-toggles">
            <legend>Working days</legend>
            <div>
              {DAYS.map((name, i) => (
                <label key={name}>
                  <input type="checkbox" checked={s.days.includes(i)} onChange={(e) => setS({ ...s, days: e.target.checked ? [...s.days, i].sort() : s.days.filter((d) => d !== i) })} />
                  <span aria-label={name}><span aria-hidden>{name.slice(0, 3)}</span></span>
                </label>
              ))}
            </div>
          </fieldset>
          <div className="pair">
            <Field label="First appointment"><input type="time" required value={s.start} onChange={(e) => setS({ ...s, start: e.target.value })} /></Field>
            <Field label="Day ends at"><input type="time" required value={s.end} onChange={(e) => setS({ ...s, end: e.target.value })} /></Field>
          </div>
          <Field label="Length of one appointment">
            <select value={s.slot_minutes} onChange={(e) => setS({ ...s, slot_minutes: Number(e.target.value) })}>
              {SLOT_LENGTHS.map((m) => <option key={m} value={m}>{m} minutes</option>)}
            </select>
          </Field>
          <label className="check">
            <input type="checkbox" checked={hasBreak} onChange={(e) => setS({ ...s, break_start: e.target.checked ? "13:00" : "", break_end: e.target.checked ? "14:00" : "" })} />
            <span>I take a break in the middle of the day</span>
          </label>
          {hasBreak && (
            <div className="pair">
              <Field label="Break starts"><input type="time" required value={s.break_start} onChange={(e) => setS({ ...s, break_start: e.target.value })} /></Field>
              <Field label="Break ends"><input type="time" required value={s.break_end} onChange={(e) => setS({ ...s, break_end: e.target.value })} /></Field>
            </div>
          )}
          <Notice>
            {slotsPerDay(s) > 0
              ? <>This gives <b>{slotsPerDay(s)} appointment times</b> on each working day, from {niceTime(s.start)} to {niceTime(s.end)}{hasBreak && s.break_start && s.break_end ? `, with a break from ${niceTime(s.break_start)} to ${niceTime(s.break_end)}` : ""}.</>
              : "These times do not give any appointment. Check that the day ends after it starts."}
          </Notice>
          <Problem>{action.error}</Problem>
          <Button type="submit" variant="primary" busy={action.busy} block>Save timings</Button>
        </form>
      )}
    </div>
  );
}
