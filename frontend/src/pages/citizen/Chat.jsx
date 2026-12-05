import { useEffect, useRef, useState } from "react";
import { api } from "../../services/api";
import { useI18n } from "../../context/I18nContext";
import VoiceRecorder from "../../components/VoiceRecorder";
import { Button, ErrorNote, inputCls } from "../../components/ui";

const CONV_KEY = "ca_conversation";

async function speak(text, lang) {
  // Server text-to-speech first. If it is not available, the browser's own voice reads the reply.
  try {
    const res = await api.synthesize(text, lang);
    if (res.ok) { const url = URL.createObjectURL(await res.blob()); const a = new Audio(url); a.onended = () => URL.revokeObjectURL(url); await a.play(); return; }
  } catch { /* fall through */ }
  if ("speechSynthesis" in window) {
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang === "te" ? "te-IN" : "en-IN";
    window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);
  }
}

export default function Chat() {
  const { t, lang } = useI18n();
  const [conv, setConv] = useState(() => localStorage.getItem(CONV_KEY) || null);
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState("");
  const [notice, setNotice] = useState("");
  const [heard, setHeard] = useState(false);
  const [awaiting, setAwaiting] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const end = useRef(null);

  useEffect(() => {
    if (!conv) return;
    api.chatHistory(conv).then((h) => {
      setMessages(h.map((m) => ({ role: m.role, content: m.content })));
      const last = h[h.length - 1];
      setAwaiting(Boolean(last?.role === "assistant" && last.meta?.awaiting_confirmation));
    }).catch(() => {});
  }, []); // eslint-disable-line
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [messages, busy]);

  async function send(message) {
    const body = message.trim();
    if (!body || busy) return;
    setBusy(true); setError(null); setNotice(""); setHeard(false); setText("");
    setMessages((m) => [...m, { role: "user", content: body }]);
    try {
      const r = await api.chat(body, conv || undefined);
      if (!conv) { setConv(r.conversation_id); localStorage.setItem(CONV_KEY, r.conversation_id); }
      setMessages((m) => [...m, { role: "assistant", content: r.reply, lang: r.language }]);
      setAwaiting(r.awaiting_confirmation);
    } catch (e) { setError(e); } finally { setBusy(false); }
  }
  const fresh = () => { localStorage.removeItem(CONV_KEY); setConv(null); setMessages([]); setAwaiting(false); };

  return (
    <div className="flex flex-col h-[calc(100vh-9rem)] md:h-[calc(100vh-4rem)]">
      <div className="flex items-center justify-between mb-2">
        <h1 className="text-2xl font-semibold">{t("ask")}</h1>
        <Button variant="quiet" onClick={fresh}>{t("newChat")}</Button>
      </div>
      <div className="flex-1 overflow-y-auto bg-white border border-line rounded-lg p-3 space-y-3" aria-live="polite">
        {messages.length === 0 && <p className="text-ink/70">{t("welcomeSub")}</p>}
        {messages.map((m, i) => (
          <div key={i} className={m.role === "user" ? "text-right" : ""}>
            <div className={`inline-block max-w-[85%] text-left whitespace-pre-wrap rounded-lg px-3 py-2 ${m.role === "user" ? "bg-river text-white" : "bg-paper border border-line"}`}>{m.content}</div>
            {m.role === "assistant" && <div><button onClick={() => speak(m.content, m.lang || lang)} className="text-xs text-river underline font-semibold mt-1">{t("listen")}</button></div>}
          </div>
        ))}
        {busy && <p className="text-ink/70" role="status">{t("thinking")}...</p>}
        <div ref={end} />
      </div>
      <ErrorNote error={error} />
      {awaiting && !busy && (
        <div className="flex items-center gap-2 mt-2" role="group" aria-label={t("confirmHint")}>
          <span className="text-sm text-ink/80 mr-1">{t("confirmHint")}</span>
          <Button onClick={() => send(lang === "te" ? "అవును" : "yes")}>{t("yes")}</Button>
          <Button variant="secondary" onClick={() => send(lang === "te" ? "కాదు" : "no")}>{t("no")}</Button>
        </div>
      )}
      {notice && <p role="alert" className="text-sm text-brick mt-2">{notice}</p>}
      {heard && <p className="text-sm text-ink/80 mt-2">{t("transcriptHint")}</p>}
      <form onSubmit={(e) => { e.preventDefault(); send(text); }} className="flex flex-wrap gap-2 mt-2">
        <input value={text} onChange={(e) => setText(e.target.value)} className={`${inputCls} flex-1 min-w-48`} placeholder={t("chatPlaceholder")} aria-label={t("chatPlaceholder")} />
        <VoiceRecorder disabled={busy} onNotice={setNotice} onTranscript={(tr) => { setText(tr); setHeard(true); }} />
        <Button type="submit" disabled={busy || !text.trim()}>{t("send")}</Button>
      </form>
    </div>
  );
}
