import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { CircleCheck } from "lucide-react";

type Toast = { id: number; text: string };
const ToastContext = createContext<(text: string) => void>(() => undefined);

/** Short confirmations such as "Reminder saved". They read out to screen readers and leave by themselves. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const next = useRef(1);
  const region = useRef<HTMLDivElement>(null);
  const show = useCallback((text: string) => {
    const id = next.current++;
    setToasts((list) => [...list.slice(-2), { id, text }]);
    setTimeout(() => setToasts((list) => list.filter((t) => t.id !== id)), 6000);
  }, []);
  // Keep toasts above any open sheet: both live in the browser's top layer, newest on top.
  useEffect(() => {
    const el = region.current;
    if (!el?.showPopover) return;
    if (el.matches(":popover-open")) el.hidePopover();
    if (toasts.length) el.showPopover();
  }, [toasts]);
  return (
    <ToastContext.Provider value={show}>
      {children}
      {/* Always on the page, so a screen reader hears the newest message. The visible copy below is hidden from it. */}
      <div className="sr-only" role="status">{toasts.at(-1)?.text}</div>
      <div ref={region} className="toasts" aria-hidden popover="manual">
        {toasts.map((t) => <p key={t.id} className="toast"><CircleCheck aria-hidden />{t.text}</p>)}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);
