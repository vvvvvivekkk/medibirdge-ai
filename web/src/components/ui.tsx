import { cloneElement, useId, type ButtonHTMLAttributes, type ReactElement, type ReactNode } from "react";
import { Link } from "react-router";
import { ArrowLeft, CircleAlert, Info, RotateCw, TriangleAlert, type LucideIcon } from "lucide-react";
import { useAction } from "../api";

export function Logo({ small }: { small?: boolean }) {
  return (
    <span className={`logo${small ? " logo-small" : ""}`}>
      <svg viewBox="0 0 40 40" aria-hidden="true">
        <rect width="40" height="40" rx="10" />
        <path d="M8 28v-3a12 12 0 0 1 24 0v3M6 29h28M20 15v9M15.5 19.5h9" />
      </svg>
      <span>MediBridge</span>
    </span>
  );
}

type Variant = "primary" | "secondary" | "ghost" | "danger" | "danger-quiet";
type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; icon?: LucideIcon; busy?: boolean; block?: boolean; small?: boolean };

export const buttonClass = (variant: Variant = "secondary", block = false, small = false) =>
  `btn btn-${variant}${block ? " btn-block" : ""}${small ? " btn-small" : ""}`;

export function Button({ variant, icon: Icon, busy, block, small, children, disabled, type = "button", ...rest }: ButtonProps) {
  return (
    <button type={type} className={buttonClass(variant, block, small)} disabled={disabled || busy} aria-busy={busy || undefined} {...rest}>
      {busy ? <span className="spinner" aria-hidden /> : Icon && <Icon aria-hidden />}
      <span>{children}</span>
    </button>
  );
}

/** A button that runs one request, blocks double taps and shows what went wrong under itself. */
export function ActionButton({ run, children, ...rest }: Omit<ButtonProps, "onClick" | "busy"> & { run: () => Promise<unknown> }) {
  const action = useAction();
  return (
    <>
      <Button {...rest} busy={action.busy} onClick={() => action.run(run)}>{children}</Button>
      <Problem>{action.error}</Problem>
    </>
  );
}

type Control = ReactElement<{ id?: string; "aria-describedby"?: string }>;

/** A labelled form control. The hint is read out after the label, not as part of its name. */
export function Field({ label, hint, children }: { label: string; hint?: string; children: Control }) {
  const id = useId();
  return (
    <div className="field">
      <label className="field-label" htmlFor={id}>{label}</label>
      {hint && <span className="field-hint" id={`${id}-hint`}>{hint}</span>}
      {cloneElement(children, { id, "aria-describedby": hint ? `${id}-hint` : undefined })}
    </div>
  );
}

const NOTICE_ICON = { info: Info, warn: TriangleAlert, danger: CircleAlert } as const;

export function Notice({ tone = "info", title, children, alert }: { tone?: keyof typeof NOTICE_ICON; title?: string; children?: ReactNode; alert?: boolean }) {
  const Icon = NOTICE_ICON[tone];
  return (
    <div className={`notice notice-${tone}`} role={alert ? "alert" : undefined}>
      <Icon aria-hidden />
      <div>{title && <strong>{title}</strong>}{children}</div>
    </div>
  );
}

export const Problem = ({ children }: { children?: string }) => (children ? <Notice tone="danger" alert>{children}</Notice> : null);

/** A failed load: says what happened and offers to try again. */
export function LoadProblem({ message, retry }: { message: string; retry?: () => void }) {
  if (!message) return null;
  return (
    <div className="notice notice-danger" role="alert">
      <CircleAlert aria-hidden />
      <div>{message}{retry && <button type="button" className="link-btn" onClick={retry}><RotateCw aria-hidden />Try again</button>}</div>
    </div>
  );
}

export function Skeleton({ lines = 3, block }: { lines?: number; block?: boolean }) {
  return (
    <div className={`skeleton${block ? " skeleton-block" : ""}`} role="status" aria-label="Loading">
      {Array.from({ length: lines }, (_, i) => <span key={i} />)}
    </div>
  );
}

export function EmptyState({ icon: Icon, title, children, action }: { icon: LucideIcon; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty">
      <span className="empty-icon"><Icon aria-hidden /></span>
      <p className="empty-title">{title}</p>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

export function PageHeader({ title, lead, back, action }: { title: string; lead?: ReactNode; back?: { to: string; label: string }; action?: ReactNode }) {
  return (
    <header className="page-head">
      {back && <Link className="back" to={back.to}><ArrowLeft aria-hidden />{back.label}</Link>}
      <div className="page-head-row">
        <div>
          <h1>{title}</h1>
          {lead && <p className="lead">{lead}</p>}
        </div>
        {action}
      </div>
    </header>
  );
}

export function Segmented<T extends string>({ label, value, options, onChange }: {
  label: string; value: T; options: readonly (readonly [T, string])[]; onChange: (v: T) => void;
}) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      {options.map(([key, text]) => (
        <button key={key} type="button" aria-pressed={value === key} onClick={() => onChange(key)}>{text}</button>
      ))}
    </div>
  );
}
