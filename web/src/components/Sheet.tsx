import { useId, useLayoutEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";

/**
 * A panel that slides up from the bottom on a phone and sits in the middle on a computer.
 * Built on the browser's own dialog, so focus stays inside and Escape closes it.
 * It is attached to the page body, so the styles of whatever opened it never leak in.
 */
export function Sheet({ title, onClose, children, footer, tone, testId, wide }: {
  title: string; onClose: () => void; children: ReactNode; footer?: ReactNode; tone?: "danger" | "request"; testId?: string; wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useLayoutEffect(() => {
    const dialog = ref.current;
    const opener = document.activeElement as HTMLElement | null;
    if (dialog && !dialog.open) dialog.showModal();
    // Closing puts the keyboard back on the button that opened the sheet.
    return () => { dialog?.close(); if (opener?.isConnected) opener.focus(); };
  }, []);
  return createPortal(
    <dialog
      ref={ref}
      className={`sheet${tone ? ` sheet-${tone}` : ""}${wide ? " sheet-wide" : ""}`}
      aria-labelledby={id}
      data-testid={testId}
      onCancel={(e) => { e.preventDefault(); onClose(); }}
      onClick={(e) => { if (e.target === ref.current) onClose(); }}
    >
      <div className="sheet-panel">
        <header className="sheet-head">
          <h2 id={id}>{title}</h2>
          <button type="button" className="icon-btn" aria-label="Close" onClick={onClose}><X aria-hidden /></button>
        </header>
        <div className="sheet-body">{children}</div>
        {footer && <footer className="sheet-foot">{footer}</footer>}
      </div>
    </dialog>,
    document.body,
  );
}
