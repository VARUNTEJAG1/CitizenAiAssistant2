import { useI18n } from "../context/I18nContext";

export const Button = ({ variant = "primary", className = "", ...p }) => {
  const styles = {
    primary: "bg-river text-white hover:bg-river-dark disabled:bg-line disabled:text-ink/50",
    secondary: "bg-white text-river border border-river hover:bg-river-soft disabled:opacity-50",
    danger: "bg-brick text-white hover:opacity-90 disabled:opacity-50",
    quiet: "text-river hover:bg-river-soft disabled:opacity-50",
  };
  return <button {...p} className={`min-h-11 px-4 rounded-md font-semibold ${styles[variant]} ${className}`} />;
};

export const Card = ({ className = "", ...p }) => <section {...p} className={`bg-white border border-line rounded-lg p-4 ${className}`} />;

export const Field = ({ label, hint, children, className = "" }) => (
  <label className={`block ${className}`}>
    <span className="block text-sm font-semibold mb-1">{label}</span>
    {children}
    {hint && <span className="block text-xs text-ink/70 mt-1">{hint}</span>}
  </label>
);

export const inputCls = "w-full min-h-11 px-3 rounded-md border border-line bg-white focus:border-river";

export const Spinner = ({ label }) => {
  const { t } = useI18n();
  return <p role="status" className="text-ink/70 py-6">{label || t("loading")}...</p>;
};

export const EmptyState = ({ children }) => <p className="text-ink/70 py-6">{children}</p>;

export const ErrorNote = ({ error, onRetry }) => {
  const { t } = useI18n();
  if (!error) return null;
  return (
    <div role="alert" className="border border-brick bg-white text-brick rounded-md p-3 my-3 flex items-center justify-between gap-3">
      <span>{error.message || String(error)}</span>
      {onRetry && <Button variant="quiet" onClick={onRetry}>{t("retry")}</Button>}
    </div>
  );
};

const MODES = {
  REAL: ["modeReal", "bg-river-soft text-river-dark border-river"],
  SANDBOX_SIMULATED: ["modeSandbox", "bg-sand-bg text-sand-text border-sand-line"],
  LOCAL_FALLBACK: ["modeLocal", "bg-white text-ink border-line"],
  NOT_CONFIGURED: ["Not configured", "bg-white text-ink/60 border-line"],
};

/** Always shows whether something is live or simulated. */
export const ModeBadge = ({ mode }) => {
  const { t } = useI18n();
  const [key, cls] = MODES[mode] || [mode, "bg-white border-line"];
  return <span className={`inline-block text-xs font-semibold px-2 py-0.5 rounded border ${cls}`}>{MODES[mode] ? (key.startsWith("mode") ? t(key) : key) : mode}</span>;
};

export const fmtDate = (iso, lang = "en") =>
  new Date(iso).toLocaleString(lang === "te" ? "te-IN" : "en-IN", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata" });
