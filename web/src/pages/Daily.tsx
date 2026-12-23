import { useState } from "react";
import { Link } from "react-router";
import { api, niceDate, niceTime, useLoad, type User } from "../api";
import { Action, Field, Loading, Problem } from "../ui";

type Med = {
  fact_id: number; name: string; detail: { dose?: string; frequency?: string }; checked: boolean; suggested: string[];
  reminder: { id: number; doses: { time: string; status: "" | "taken" | "skipped" }[] } | null;
};
type Plan = { meals: { when: string; food: string }[]; tips: string[]; message: string; by: "ai" | "rules" };

export function Daily({ user }: { user: User }) {
  const { data: meds, error, reload } = useLoad<Med[]>("/care/medicines");
  const { data: advice } = useLoad<{ doctor: string; date: string; text: string }[]>("/care/food");
  const [plan, setPlan] = useState<Plan | null>(null);
  const today = (meds ?? []).flatMap((m) => m.reminder?.doses.map((d) => ({ ...d, m, id: m.reminder!.id })) ?? []).sort((a, b) => a.time.localeCompare(b.time));
  const mark = (id: number, time: string, status: string) => api(`/care/reminders/${id}/dose`, { time, status }).then(reload);
  return (
    <>
      <h1>Your day</h1>
      <Problem>{error}</Problem>
      {!meds && !error && <Loading />}

      {today.length > 0 && (
        <section className="panel">
          <h2>Medicines today</h2>
          <ul className="doses">
            {today.map((d) => (
              <li key={d.id + d.time} className={d.status}>
                <time>{niceTime(d.time)}</time>
                <span><b>{d.m.name}</b> {d.m.detail.dose}<small>{d.m.detail.frequency}</small></span>
                {d.status
                  ? <span className="mark">{d.status === "taken" ? "Taken" : "Not taken"} <Action run={() => mark(d.id, d.time, "")}>Undo</Action></span>
                  : <span className="mark"><Action kind="main" run={() => mark(d.id, d.time, "taken")}>Taken</Action><Action run={() => mark(d.id, d.time, "skipped")}>Not taken</Action></span>}
              </li>
            ))}
          </ul>
          <p className="quiet">Missed one? Do not take two together. Ask your doctor or pharmacist.</p>
          <a className="btn" href="/api/care/reminders.ics">Add alarms to my phone calendar</a>
          <p className="quiet">The alarm says "Medicine time" without the medicine's name, so nobody else can read it. If you change the times, delete the old alarms and add them again.</p>
        </section>
      )}

      {meds && (
        <section className="panel">
          <h2>Set reminders</h2>
          {!meds.length && <p>Your record has no current medicines. <Link to="/records">Add a prescription</Link></p>}
          {meds.map((m) => <SetTimes key={m.fact_id} m={m} reload={reload} />)}
        </section>
      )}

      <section className="panel">
        <h2>Food</h2>
        {advice?.map((a) => <div className="advice" key={a.date + a.text}><p>{a.text}</p><p className="quiet">From {a.doctor}, {niceDate(a.date)}</p></div>)}
        <p>{user.ai ? "AI suggests one day of simple home food" : "See one day of simple home food"} that fits the conditions and allergies in your record. Your doctor's advice comes first.</p>
        <Action kind="main" run={async () => setPlan(await api("/care/food", {}))}>{plan ? "Make it again" : "Suggest food for today"}</Action>
        {plan && <div aria-live="polite" className="plan">
          <p className="notice">{plan.message}</p>
          {plan.meals.length > 0 && <>
            <dl>{plan.meals.map((m) => <div key={m.when + m.food}><dt>{m.when}</dt><dd>{m.food}</dd></div>)}</dl>
            <ul>{plan.tips.map((t) => <li key={t}>{t}</li>)}</ul>
            <p className="quiet">{plan.by === "ai" ? "Written by AI" : "From a basic list, because AI is off on this server"}. A doctor has not checked it. Show it to your doctor before changing how you eat.</p>
          </>}
        </div>}
      </section>
    </>
  );
}

function SetTimes({ m, reload }: { m: Med; reload: () => void }) {
  const saved = m.reminder?.doses.map((d) => d.time);
  const [times, setTimes] = useState<string[] | null>(null);
  const label = <p><b>{m.name}</b> {[m.detail.dose, m.detail.frequency].filter(Boolean).join(", ")}</p>;
  if (!m.checked) return <div className="set">{label}<p className="quiet">You can set a reminder once a doctor has checked this medicine.</p></div>;
  const save = async (list: string[]) => {
    await api("/care/reminders", { fact_id: m.fact_id, times: list.filter(Boolean) }, "PUT");
    setTimes(null);
    reload();
  };
  return (
    <div className="set">
      {label}
      {!times ? (
        <div className="row"><span>{saved ? `Reminder at ${saved.map(niceTime).join(", ")}` : "No reminder"}</span>
          <button className="btn" onClick={() => setTimes(saved ?? (m.suggested.length ? m.suggested : [""]))}>{saved ? "Change" : "Set times"}</button></div>
      ) : <>
        <p className="notice">{saved || m.suggested.length ? "Check these times with your prescription before saving." : "We could not tell the times from the prescription. Ask your doctor or pharmacist, then write them here."}</p>
        <div className="row">{times.map((t, i) => <Field key={i} label={`Time ${i + 1}`}><input type="time" value={t} onChange={(e) => setTimes(times.map((x, j) => j === i ? e.target.value : x))} /></Field>)}</div>
        <div className="row">
          <Action kind="main" run={async () => { if (!times.some(Boolean)) throw new Error("Write at least one time."); await save(times); }}>Save</Action>
          {times.length < 6 && <button className="btn" onClick={() => setTimes([...times, ""])}>Add a time</button>}
          {times.length > 1 && <button className="btn" onClick={() => setTimes(times.slice(0, -1))}>Remove last</button>}
          {saved && <Action run={() => save([])}>Turn off</Action>}
          <button className="btn" onClick={() => setTimes(null)}>Cancel</button>
        </div></>}
    </div>
  );
}
