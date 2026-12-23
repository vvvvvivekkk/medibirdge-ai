import { useEffect, useState } from "react";
import { Link } from "react-router";
import { Bell, BellOff, CalendarPlus, Check, Minus, Pill, Plus, Trash2, Undo2, Utensils, X } from "lucide-react";
import { api, download, useAction, useLoad } from "../api";
import { dayNumber, indiaDay, niceDate, niceDay, niceTime, weekday } from "../format";
import { scheduleMedicineAlarms } from "../platform";
import type { CareDay, CareMedicine, DoseStatus, FoodAdvice, FoodPlan, User } from "../types";
import { Sheet } from "../components/Sheet";
import { useToast } from "../components/Toast";
import { ActionButton, Button, EmptyState, Field, LoadProblem, Notice, PageHeader, Problem, Skeleton } from "../components/ui";

type Dose = { key: string; reminderId: number; time: string; status: DoseStatus; med: CareMedicine };

export function Daily({ user }: { user: User }) {
  const meds = useLoad<CareMedicine[]>("/care/medicines");
  const history = useLoad<CareDay[]>("/care/history?days=7");
  const [setting, setSetting] = useState<CareMedicine | null>(null);
  const reload = () => { meds.reload(); history.reload(); };

  const doses: Dose[] = (meds.data ?? [])
    .flatMap((med) => med.reminder?.doses.map((d) => ({ ...d, key: `${med.reminder!.id}-${d.time}`, reminderId: med.reminder!.id, med })) ?? [])
    .sort((a, b) => a.time.localeCompare(b.time));
  const alarmTimes = [...new Set(doses.map((d) => d.time))].sort().join(",");
  useEffect(() => {
    if (meds.data) void scheduleMedicineAlarms(alarmTimes ? alarmTimes.split(",") : []);
  }, [alarmTimes, meds.data !== null]);

  return (
    <>
      <PageHeader title="Your day" lead={niceDay(indiaDay())} />
      <LoadProblem message={meds.error} retry={meds.reload} />
      {meds.loading && <section className="panel"><Skeleton lines={5} /></section>}

      {meds.data && (
        <section className="panel" aria-labelledby="today-title">
          <h2 id="today-title">Medicines today</h2>
          {doses.length > 0 ? <>
            <ul className="doses" data-testid="doses">{doses.map((d) => <DoseRow key={d.key} dose={d} reload={reload} />)}</ul>
            <Notice tone="warn">Missed one? Do not take two together. Ask your doctor or pharmacist.</Notice>
          </> : (
            <EmptyState icon={Bell} title="No reminders yet">
              {meds.data.length ? "Set times for your medicines below. They will appear here as a checklist every day." : "When your record has current medicines, you can set reminder times for them here."}
            </EmptyState>
          )}
        </section>
      )}

      {doses.length > 0 && <Week history={history} />}

      {meds.data && (
        <section className="panel" aria-labelledby="reminders-title">
          <h2 id="reminders-title">Reminder times</h2>
          {!meds.data.length && <p>Your record has no current medicines. <Link to="/records">Add a prescription</Link></p>}
          <ul className="reminders">{meds.data.map((m) => <ReminderRow key={m.fact_id} med={m} onSet={() => setSetting(m)} />)}</ul>
          {doses.length > 0 && <>
            <ActionButton icon={CalendarPlus} run={() => download("/care/reminders.ics", "medicine-times.ics")}>Add alarms to my phone calendar</ActionButton>
            <p className="muted">The alarm says “Medicine time” without the medicine's name, so nobody else can read it. If you change the times, delete the old alarms and add them again.</p>
          </>}
        </section>
      )}

      <Food ai={user.ai} />
      {setting && <TimesSheet med={setting} onClose={() => setSetting(null)} onSaved={reload} />}
    </>
  );
}

function DoseRow({ dose: d, reload }: { dose: Dose; reload: () => void }) {
  const action = useAction();
  const mark = (status: DoseStatus) => action.run(async () => {
    await api(`/care/reminders/${d.reminderId}/dose`, { time: d.time, status });
    reload();
  });
  return (
    <li className={`dose${d.status ? ` dose-${d.status}` : ""}`} data-testid="dose" data-status={d.status || "due"}>
      <time>{niceTime(d.time)}</time>
      <div className="dose-what">
        <p><b>{d.med.name}</b> {d.med.detail.dose}</p>
        {d.med.detail.frequency && <p className="muted">{d.med.detail.frequency}</p>}
        <Problem>{action.error}</Problem>
      </div>
      <div className="dose-actions">
        {d.status
          ? <>
              <p className="dose-state">{d.status === "taken" ? <><Check aria-hidden />Taken</> : <><Minus aria-hidden />Not taken</>}</p>
              <Button small variant="ghost" icon={Undo2} busy={action.busy} onClick={() => mark("")}>Undo</Button>
            </>
          : <>
              <Button small icon={X} busy={action.busy} onClick={() => mark("skipped")}>Not taken</Button>
              <Button small variant="primary" icon={Check} busy={action.busy} onClick={() => mark("taken")}>Taken</Button>
            </>}
      </div>
    </li>
  );
}

function Week({ history }: { history: ReturnType<typeof useLoad<CareDay[]>> }) {
  if (history.error) return <section className="panel"><h2>Last 7 days</h2><LoadProblem message={history.error} retry={history.reload} /></section>;
  if (!history.data) return <section className="panel"><h2>Last 7 days</h2><Skeleton lines={2} /></section>;
  const today = indiaDay();
  return (
    <section className="panel" aria-labelledby="week-title" data-testid="week">
      <h2 id="week-title">Last 7 days</h2>
      <ol className="week">
        {history.data.map((d) => {
          const state = d.due === 0 ? "none" : d.taken >= d.due ? "all" : d.taken > 0 ? "some" : d.day === today ? "open" : "missed";
          const words = d.due === 0 ? "No medicines due" : `${d.taken} of ${d.due} taken${d.skipped ? `, ${d.skipped} not taken` : ""}`;
          return (
            <li key={d.day} className={`week-day week-${state}${d.day === today ? " week-today" : ""}`} aria-label={`${niceDay(d.day)}: ${words}`}>
              <span className="week-name" aria-hidden>{d.day === today ? "Today" : weekday(d.day)}</span>
              <span className="week-ring" aria-hidden>{state === "all" ? <Check /> : dayNumber(d.day)}</span>
              <span className="week-count" aria-hidden>{d.due === 0 ? "None" : `${d.taken}/${d.due}`}</span>
            </li>
          );
        })}
      </ol>
      <p className="muted">Doses you marked as taken, out of the doses due each day. A tick means all were taken.</p>
    </section>
  );
}

function ReminderRow({ med: m, onSet }: { med: CareMedicine; onSet: () => void }) {
  const times = m.reminder?.doses.map((d) => d.time);
  return (
    <li className="reminder" data-testid="reminder">
      <span className="reminder-icon"><Pill aria-hidden /></span>
      <div>
        <p><b>{m.name}</b></p>
        <p className="muted">{[m.detail.dose, m.detail.frequency].filter(Boolean).join(", ") || "No dose written"}</p>
        {!m.checked ? <p className="reminder-off">You can set a reminder once a doctor has checked this medicine.</p>
          : times ? <p className="reminder-on"><Bell aria-hidden />Reminder at {times.map((t, i) => <span key={t}>{i > 0 && ", "}<span className="nowrap">{niceTime(t)}</span></span>)}</p>
          : <p className="reminder-off"><BellOff aria-hidden />No reminder</p>}
      </div>
      {m.checked && <Button small onClick={onSet}>{times ? "Change" : "Set times"}</Button>}
    </li>
  );
}

function TimesSheet({ med: m, onClose, onSaved }: { med: CareMedicine; onClose: () => void; onSaved: () => void }) {
  const saved = m.reminder?.doses.map((d) => d.time);
  const [times, setTimes] = useState<string[]>(saved ?? (m.suggested.length ? m.suggested : [""]));
  const action = useAction();
  const toast = useToast();
  const save = (list: string[], done: string, turnOff = false) => action.run(async () => {
    if (list.length === 0 && !turnOff) throw new Error("Write at least one time.");
    await api("/care/reminders", { fact_id: m.fact_id, times: list }, "PUT");
    toast(done);
    onSaved();
    onClose();
  });
  const guessed = !saved && m.suggested.length > 0;
  return (
    <Sheet title={`Reminder for ${m.name}`} onClose={onClose} testId="times-sheet"
      footer={<>
        {saved && <Button variant="danger-quiet" icon={BellOff} busy={action.busy} onClick={() => save([], "Reminder turned off", true)}>Turn off</Button>}
        <Button variant="primary" busy={action.busy} onClick={() => save(times.filter(Boolean), "Reminder saved")}>Save times</Button>
      </>}>
      <p className="sheet-kicker">{[m.detail.dose, m.detail.frequency].filter(Boolean).join(", ") || "No dose written"}</p>
      <Notice tone="warn">
        {saved || guessed
          ? <>{guessed && "We guessed these times from the prescription. "}Check these times with your prescription before saving.</>
          : "We could not tell the times from the prescription. Ask your doctor or pharmacist, then write them here."}
      </Notice>
      <div className="times">
        {times.map((t, i) => (
          <div className="time-row" key={i}>
            <Field label={`Time ${i + 1}`}><input type="time" value={t} onChange={(e) => setTimes(times.map((x, j) => (j === i ? e.target.value : x)))} /></Field>
            {times.length > 1 && <button type="button" className="icon-btn" aria-label={`Remove time ${i + 1}`} onClick={() => setTimes(times.filter((_, j) => j !== i))}><Trash2 aria-hidden /></button>}
          </div>
        ))}
        {times.length < 6 && <Button icon={Plus} onClick={() => setTimes([...times, ""])}>Add a time</Button>}
      </div>
      <Problem>{action.error}</Problem>
    </Sheet>
  );
}

function Food({ ai }: { ai: boolean }) {
  const advice = useLoad<FoodAdvice[]>("/care/food");
  const [plan, setPlan] = useState<FoodPlan | null>(null);
  return (
    <section className="panel" aria-labelledby="food-title">
      <h2 id="food-title"><Utensils aria-hidden />Food</h2>
      <LoadProblem message={advice.error} retry={advice.reload} />
      {advice.data?.map((a) => (
        <blockquote className="advice" key={a.date + a.text} data-testid="food-advice">
          <p>{a.text}</p>
          <footer>From {a.doctor}, {niceDate(a.date)}</footer>
        </blockquote>
      ))}
      <p>{ai ? "AI suggests one day of simple home food" : "See one day of simple home food"} that fits the conditions and allergies in your record. Your doctor's advice comes first.</p>
      <ActionButton variant={plan ? "secondary" : "primary"} run={async () => setPlan(await api<FoodPlan>("/care/food", {}))}>{plan ? "Make it again" : "Suggest food for today"}</ActionButton>
      <div aria-live="polite">
        {plan && (
          <div className="plan" data-testid="food-plan">
            <Notice tone="warn">{plan.message}</Notice>
            {plan.meals.length > 0 && <>
              <dl className="meals">{plan.meals.map((m) => <div key={m.when + m.food}><dt>{m.when}</dt><dd>{m.food}</dd></div>)}</dl>
              {plan.tips.length > 0 && <ul className="tips">{plan.tips.map((t) => <li key={t}>{t}</li>)}</ul>}
              <p className="muted">{plan.by === "ai" ? "Written by AI" : "From a basic list"}. A doctor has not checked it. Show it to your doctor before changing how you eat.</p>
            </>}
          </div>
        )}
      </div>
      <p className="muted">Meals follow the food you eat. <Link to="/profile">Change it in your profile</Link></p>
    </section>
  );
}
