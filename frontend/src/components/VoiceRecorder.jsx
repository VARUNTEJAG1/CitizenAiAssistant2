import { useEffect, useRef, useState } from "react";
import { api } from "../services/api";
import { useI18n } from "../context/I18nContext";
import { Button } from "./ui";

/** Records audio, sends it for transcription and hands the text back to be edited before sending.
 *  If recording or recognition is not possible, it says so and the person simply types. */
export default function VoiceRecorder({ onTranscript, onNotice, disabled }) {
  const { t, lang } = useI18n();
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [secs, setSecs] = useState(0);
  const rec = useRef(null);
  const chunks = useRef([]);
  const timer = useRef(null);
  const supported = typeof navigator !== "undefined" && navigator.mediaDevices && typeof MediaRecorder !== "undefined";

  useEffect(() => () => { clearInterval(timer.current); rec.current?.stream?.getTracks().forEach((x) => x.stop()); }, []);
  if (!supported) return null;

  async function start() {
    onNotice("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      chunks.current = [];
      mr.ondataavailable = (e) => e.data.size && chunks.current.push(e.data);
      mr.onstop = async () => {
        stream.getTracks().forEach((x) => x.stop());
        const blob = new Blob(chunks.current, { type: mr.mimeType || "audio/webm" });
        setBusy(true);
        try {
          const ext = blob.type.includes("ogg") ? "ogg" : blob.type.includes("mp4") ? "mp4" : "webm";
          const r = await api.transcribe(blob, `recording.${ext}`, lang);
          if (r.status === "ok") onTranscript(r.transcript);
          else onNotice(r.message);
        } catch (e) { onNotice(e.message); } finally { setBusy(false); }
      };
      mr.start();
      rec.current = mr;
      setSecs(0);
      timer.current = setInterval(() => setSecs((s) => s + 1), 1000);
      setRecording(true);
    } catch { onNotice(t("micDenied")); }
  }
  function stop() { clearInterval(timer.current); rec.current?.stop(); setRecording(false); }

  return recording ? (
    <div className="flex items-center gap-2">
      <span className="rec-dot inline-block w-3 h-3 rounded-full bg-brick" aria-hidden="true" />
      <span role="status" className="text-sm font-semibold">{t("recording")} {secs}s</span>
      <Button variant="danger" onClick={stop}>{t("stopRecording")}</Button>
    </div>
  ) : (
    <Button variant="secondary" onClick={start} disabled={disabled || busy}>{busy ? `${t("thinking")}...` : t("record")}</Button>
  );
}
