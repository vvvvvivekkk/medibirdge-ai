import type { ReactNode } from "react";
import { useAction } from "../api";
import { Sheet } from "./Sheet";
import { Button, Problem } from "./ui";

/** Asks "are you sure?" before something that is hard to undo. */
export function ConfirmSheet({ title, children, confirm, danger, run, onClose }: {
  title: string; children: ReactNode; confirm: string; danger?: boolean; run: () => Promise<unknown>; onClose: () => void;
}) {
  const action = useAction();
  const go = async () => { if (await action.run(run)) onClose(); };
  return (
    <Sheet title={title} onClose={onClose} testId="confirm-sheet"
      footer={<><Button onClick={onClose}>Cancel</Button><Button variant={danger ? "danger" : "primary"} busy={action.busy} onClick={go}>{confirm}</Button></>}>
      <div className="confirm-text">{children}</div>
      <Problem>{action.error}</Problem>
    </Sheet>
  );
}
