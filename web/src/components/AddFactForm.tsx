import { useState, type InputHTMLAttributes } from "react";
import { api, useAction } from "../api";
import type { FactType, NewFact } from "../types";
import { useToast } from "./Toast";
import { Button, Field, Problem } from "./ui";

const BLANK: NewFact = { type: "medicine", name: "", dose: "", frequency: "", value: "", unit: "", date: "" };

/** Type one entry into the record by hand. It is saved as "Not checked yet" like everything else. */
export function AddFactForm({ patientId, documentId, onDone }: { patientId: number | "me"; documentId?: number; onDone: () => void }) {
  const [f, setF] = useState<NewFact>(BLANK);
  const action = useAction();
  const toast = useToast();
  const input = (key: Exclude<keyof NewFact, "type">, label: string, props: InputHTMLAttributes<HTMLInputElement> = {}) => (
    <Field label={label}><input value={f[key]} onChange={(e) => setF({ ...f, [key]: e.target.value })} {...props} /></Field>
  );
  const save = () => action.run(async () => {
    if (f.name.trim().length < 2) throw new Error("Write the name first.");
    await api(`/patients/${patientId}/facts`, { ...f, document_id: documentId ?? null });
    toast(`${f.name.trim()} added to the record`);
    setF(BLANK);
    onDone();
  });
  return (
    <form className="stack" onSubmit={(e) => { e.preventDefault(); void save(); }}>
      <Field label="What is it?">
        <select value={f.type} onChange={(e) => setF({ ...BLANK, type: e.target.value as FactType })}>
          <option value="medicine">Medicine</option><option value="allergy">Allergy</option><option value="condition">Health condition</option>
          <option value="lab">Test result</option><option value="procedure">Surgery or procedure</option>
        </select>
      </Field>
      {input("name", "Name", { required: true })}
      {f.type === "medicine" && <div className="pair">{input("dose", "Dose", { placeholder: "500 mg" })}{input("frequency", "How often", { placeholder: "Twice a day" })}</div>}
      {f.type === "lab" && <div className="pair">{input("value", "Value", { inputMode: "decimal" })}{input("unit", "Unit")}</div>}
      {input("date", "Date", { type: "date" })}
      <Problem>{action.error}</Problem>
      <Button type="submit" variant="primary" busy={action.busy} block>Add to the record</Button>
    </form>
  );
}
