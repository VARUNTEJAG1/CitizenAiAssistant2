import { useState } from "react";
import { api } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useI18n } from "../context/I18nContext";
import { Button, Card, ErrorNote, Field, inputCls } from "../components/ui";

export default function Login() {
  const { login } = useAuth();
  const { t, lang, setLang } = useI18n();
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ identifier: "", full_name: "", email: "", phone: "", password: "", again: "" });
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault(); setError(null);
    if (mode === "register" && form.password !== form.again) { setError(new Error(t("passwordsDiffer"))); return; }
    setBusy(true);
    try {
      const r = mode === "login"
        ? await api.login(form.identifier.trim(), form.password)
        : await api.register({ full_name: form.full_name, email: form.email.trim() || null, phone: form.phone.trim() || null, preferred_language: lang, password: form.password });
      login(r);
    } catch (err) { setError(err); } finally { setBusy(false); }
  }

  return (
    <div className="min-h-screen grid place-items-center p-4">
      <div className="w-full max-w-md">
        <div className="flex justify-between items-center mb-4">
          <h1 className="text-2xl font-semibold text-river-dark">{t("appName")}</h1>
          <div className="flex border border-line rounded-md overflow-hidden bg-white" role="group" aria-label={t("language")}>
            {[["en", "English"], ["te", "తెలుగు"]].map(([c, n]) => (
              <button key={c} onClick={() => setLang(c)} aria-pressed={lang === c}
                className={`px-3 min-h-10 text-sm font-semibold ${lang === c ? "bg-river text-white" : "hover:bg-river-soft"}`}>{n}</button>))}
          </div>
        </div>
        <Card>
          <div className="flex gap-2 mb-4" role="tablist">
            {[["login", t("signIn")], ["register", t("register")]].map(([m, label]) => (
              <button key={m} role="tab" aria-selected={mode === m} onClick={() => { setMode(m); setError(null); }}
                className={`flex-1 min-h-11 rounded-md font-semibold border ${mode === m ? "bg-river text-white border-river" : "border-line hover:bg-river-soft"}`}>{label}</button>))}
          </div>
          <form onSubmit={submit} className="space-y-3">
            {mode === "login" ? (
              <Field label={t("identifier")}><input required className={inputCls} value={form.identifier} onChange={set("identifier")} autoComplete="username" /></Field>
            ) : (
              <>
                <Field label={t("fullName")}><input required minLength={2} className={inputCls} value={form.full_name} onChange={set("full_name")} autoComplete="name" /></Field>
                <Field label={t("email")}><input type="email" className={inputCls} value={form.email} onChange={set("email")} autoComplete="email" /></Field>
                <Field label={t("phone")}><input type="tel" className={inputCls} value={form.phone} onChange={set("phone")} autoComplete="tel" placeholder="+91" /></Field>
              </>
            )}
            <Field label={t("password")} hint={mode === "register" ? t("passwordHint") : undefined}>
              <input required type="password" minLength={mode === "register" ? 8 : 1} className={inputCls} value={form.password} onChange={set("password")}
                autoComplete={mode === "login" ? "current-password" : "new-password"} />
            </Field>
            {mode === "register" && (
              <Field label={t("confirmPassword")}><input required type="password" minLength={8} className={inputCls} value={form.again} onChange={set("again")} autoComplete="new-password" /></Field>)}
            <ErrorNote error={error} />
            <Button type="submit" className="w-full" disabled={busy || (mode === "register" && !form.email && !form.phone)}>
              {mode === "login" ? t("signInBtn") : t("registerBtn")}
            </Button>
            {mode === "login" && <p className="text-sm text-ink/70">{t("forgot")}</p>}
          </form>
        </Card>
      </div>
    </div>
  );
}
