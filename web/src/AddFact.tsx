import { useState } from "react";
import { api } from "./api";
import { Action, Field } from "./ui";

export function AddFact({ patientId, documentId, onDone }: { patientId: number | "me"; documentId?: number; onDone: () => void }) {
  const blank = { type: "medicine", name: "", dose: "", frequency: "", value: "", unit: "", date: "" };
  const [f, setF] = useState(blank);
  const input = (key: keyof typeof f, label: string, props: object = {}) =>
    <Field label={label}><input value={f[key]} onChange={(e) => setF({ ...f, [key]: e.target.value })} {...props} /></Field>;
  return (
    <div className="stack">
      <Field label="What is it?"><select value={f.type} onChange={(e) => setF({ ...blank, type: e.target.value })}>
        <option value="medicine">Medicine</option><option value="allergy">Allergy</option><option value="condition">Health condition</option>
        <option value="lab">Test result</option><option value="procedure">Surgery or procedure</option></select></Field>
      {input("name", "Name", { required: true })}
      {f.type === "medicine" && <div className="pair">{input("dose", "Dose", { placeholder: "500 mg" })}{input("frequency", "How often", { placeholder: "Twice a day" })}</div>}
      {f.type === "lab" && <div className="pair">{input("value", "Value", { inputMode: "decimal" })}{input("unit", "Unit")}</div>}
      {input("date", "Date", { type: "date" })}
      <Action kind="main" run={async () => {
        if (f.name.trim().length < 2) throw new Error("Write the name first.");
        await api(`/patients/${patientId}/facts`, { ...f, document_id: documentId ?? null });
        setF(blank);
        onDone();
      }}>Add to the record</Action>
    </div>
  );
}
