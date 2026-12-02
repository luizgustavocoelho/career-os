"use client";
import {
  Children,
  cloneElement,
  isValidElement,
  ReactElement,
  useCallback,
  useEffect,
  useId,
  useState,
  useRef,
} from "react";
import {
  AlertCircle,
  ArrowUpRight,
  LoaderCircle,
  Plus,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Info,
  Clock,
} from "lucide-react";
import Link from "next/link";
import { api } from "@/lib/api";

/**
 * SkipLink - Provides a "Skip to main content" link for keyboard users.
 * Only visible when focused.
 */
export function SkipLink() {
  return (
    <a
      href="#main-content"
      className="skip-link"
      style={{
        position: "absolute",
        top: "-100%",
        left: "50%",
        transform: "translateX(-50%)",
        padding: "12px 24px",
        background: "var(--accent)",
        color: "#fff",
        borderRadius: "8px",
        zIndex: 1000,
        fontWeight: 600,
        fontSize: "14px",
        textDecoration: "none",
        whiteSpace: "nowrap",
      }}
      onFocus={(e) => {
        e.target.style.top = "12px";
      }}
      onBlur={(e) => {
        e.target.style.top = "-100%";
      }}
    >
      Pular para o conteúdo principal
    </a>
  );
}

/**
 * FocusTrap - Traps focus within a container for modals/dialogs.
 */
export function FocusTrap({
  children,
  active = true,
  onEscape,
}: {
  children: React.ReactNode;
  active?: boolean;
  onEscape?: () => void;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const previousActiveElement = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!active) return;
    const container = containerRef.current;
    if (!container) return;

    previousActiveElement.current = document.activeElement as HTMLElement;
    container.focus();

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && onEscape) {
        onEscape();
        return;
      }
      if (e.key !== "Tab") return;

      const focusableElements = container.querySelectorAll<HTMLElement>(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
      );
      const firstElement = focusableElements[0];
      const lastElement = focusableElements[focusableElements.length - 1];

      if (e.shiftKey) {
        if (document.activeElement === firstElement) {
          e.preventDefault();
          lastElement?.focus();
        }
      } else {
        if (document.activeElement === lastElement) {
          e.preventDefault();
          firstElement?.focus();
        }
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      previousActiveElement.current?.focus();
    };
  }, [active, onEscape]);

  return (
    <div
      ref={containerRef}
      tabIndex={-1}
      style={{ outline: "none" }}
    >
      {children}
    </div>
  );
}

/**
 * VisuallyHidden - Utility for screen-reader-only text.
 */
export function VisuallyHidden({ children }: { children: React.ReactNode }) {
  return (
    <span className="sr-only">{children}</span>
  );
}

/**
 * StatusIndicator - Non-color-dependent status indicator with icon and text.
 */
export function StatusIndicator({
  status,
  label,
  tone = "",
}: {
  status: "success" | "warning" | "error" | "info" | "pending" | "running";
  label: string;
  tone?: string;
}) {
  const icons = {
    success: <CheckCircle2 size={14} />,
    warning: <AlertTriangle size={14} />,
    error: <XCircle size={14} />,
    info: <Info size={14} />,
    pending: <Clock size={14} />,
    running: <LoaderCircle className="spin" size={14} />,
  };

  const statusLabels: Record<string, string> = {
    success: "Concluído",
    warning: "Atenção",
    error: "Erro",
    info: "Informação",
    pending: "Pendente",
    running: "Executando",
  };

  const icon = icons[status];
  const defaultLabel = statusLabels[status] || label;

  return (
    <span
      className={`status-indicator ${tone}`}
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: "6px",
        fontSize: "12px",
        fontWeight: 500,
      }}
    >
      <span
        style={{
          display: "inline-flex",
          alignItems: "center",
          justifyContent: "center",
          width: "18px",
          height: "18px",
          flexShrink: 0,
        }}
        aria-hidden="true"
      >
        {icon}
      </span>
      <span>{label || defaultLabel}</span>
    </span>
  );
}

export function useLoad<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const reload = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const value = await api<T>(path);
      setData(value);
      return value;
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [path]);
  useEffect(() => {
    let active = true;
    api<T>(path)
      .then((v) => {
        if (active) {
          setData(v);
          setError("");
        }
      })
      .catch((e) => {
        if (active) setError(e.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [path]);
  return { data, setData, error, loading, reload };
}
export function Loading() {
  return (
    <div className="loading" role="status">
      <LoaderCircle className="spin" size={22} /> Carregando seu espaço…
    </div>
  );
}
export function ErrorBox({ message }: { message?: string }) {
  return message ? (
    <div className="error" role="alert">
      <AlertCircle size={18} />
      <span>{message}</span>
    </div>
  ) : null;
}
export function Empty({
  title,
  description,
  href,
  action,
}: {
  title: string;
  description: string;
  href?: string;
  action?: string;
}) {
  return (
    <div className="empty">
      <div className="empty-icon">
        <Plus size={24} />
      </div>
      <h3>{title}</h3>
      <p>{description}</p>
      {href && (
        <Link className="button primary" href={href}>
          {action}
          <ArrowUpRight size={16} />
        </Link>
      )}
    </div>
  );
}
export function Heading({
  eyebrow,
  title,
  description,
  children,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {children && <div className="heading-actions">{children}</div>}
    </div>
  );
}
export function Field({
  label,
  children,
  hint,
}: {
  label: string;
  children: React.ReactNode;
  hint?: string;
}) {
  const id = useId();
  return (
    <label className="field">
      <span id={`${id}-label`}>{label}</span>
      {Children.map(children, (child) =>
        isValidElement(child) &&
        typeof child.type === "string" &&
        ["input", "textarea", "select"].includes(child.type)
          ? cloneElement(child as ReactElement<Record<string, unknown>>, {
              "aria-labelledby": `${id}-label`,
              "aria-describedby": hint ? `${id}-hint` : undefined,
            })
          : child,
      )}
      {hint && <small id={`${id}-hint`}>{hint}</small>}
    </label>
  );
}
export function Score({
  value,
  small = false,
}: {
  value: number | null;
  small?: boolean;
}) {
  return (
    <div
      className={`score ${small ? "small" : ""} ${value !== null && value >= 80 ? "high" : ""}`}
      aria-label={value === null ? "Score pendente" : `Score ${value}%`}
    >
      <b>{value === null ? "—" : Math.round(value)}</b>
      {!small && <span>de 100</span>}
    </div>
  );
}
export function Badge({
  children,
  tone = "",
}: {
  children: React.ReactNode;
  tone?: string;
}) {
  return <span className={`badge ${tone}`}>{children}</span>;
}
