import { useEffect, useRef, useState } from "react";
import type { Ctx } from "../App";
import { api } from "../api";
import { Icon, Spinner, Thumbprint } from "../components";
import { okSound } from "../voice/sounds";

const RECORD_MS = 10000;

export default function Consent({ ctx }: { ctx: Ctx }) {
  const { t, tts, mic, doc, lang, go, passed, attempts } = ctx;
  const [state, setState] = useState<"idle" | "recording" | "saving" | "done" | "error">("idle");
  const [left, setLeft] = useState(RECORD_MS / 1000);
  const [transcript, setTranscript] = useState("");
  const [ref, setRef] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const tick = useRef<number>(0);
  const userStopped = useRef(false);
  const stopRecording = () => {
    userStopped.current = true;
    mic.stop();
  };

  const emi = doc?.fields.emi?.value ?? "";
  const months = doc?.fields.tenure_months?.value ?? "";

  useEffect(() => {
    if (passed) ctx.say("consentSpoken");
    return () => clearInterval(tick.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const save = async (text: string, audio: Blob | null) => {
    if (!doc) return;
    setState("saving");
    try {
      const r = await api.consent({
        document_id: doc.document_id,
        language: lang,
        transcript: text,
        attempts,
        passed,
        audio,
      });
      setRef(r.reference);
      setState("done");
      okSound();
      const spelled = r.reference.replace("-", "").split("").join(" ");
      ctx.say("savedSpoken", { ref: spelled });
    } catch {
      setState("error");
    }
  };

  const record = async () => {
    tts.stop();
    chunks.current = [];
    setTranscript("");
    setLeft(RECORD_MS / 1000);
    setState("recording");
    const started = Date.now();
    tick.current = window.setInterval(() => {
      setLeft(Math.max(0, Math.ceil((RECORD_MS - (Date.now() - started)) / 1000)));
    }, 250);

    userStopped.current = false;
    const result = await mic.start({
      maxMs: RECORD_MS,
      keepStream: true,
      onStream: (stream) => {
        try {
          const rec = new MediaRecorder(stream);
          rec.ondataavailable = (e) => e.data.size && chunks.current.push(e.data);
          rec.start();
          recorder.current = rec;
        } catch {
          recorder.current = null; // MediaRecorder unsupported: save transcript only
        }
      },
    });
    // Browsers end recognition on their own after a pause. Keep recording audio until the
    // 10 seconds are up or the borrower taps stop, so the proof isn't cut short.
    while (!userStopped.current && Date.now() - started < RECORD_MS && recorder.current?.state === "recording") {
      await new Promise((r) => setTimeout(r, 100));
    }
    clearInterval(tick.current);

    const audio = await new Promise<Blob | null>((resolve) => {
      const rec = recorder.current;
      if (!rec || rec.state === "inactive") return resolve(chunks.current.length ? new Blob(chunks.current) : null);
      rec.onstop = () => resolve(chunks.current.length ? new Blob(chunks.current, { type: rec.mimeType || "audio/webm" }) : null);
      rec.stop();
    });
    mic.releaseStream();
    setTranscript(result.transcript);
    // Keep the recording when the voice was captured, even if words weren't recognised
    // (the audio itself is the proof). Only give up when nothing usable was captured.
    if (!audio || (result.empty && result.quiet)) {
      setState("idle");
      ctx.voiceFailed({ ...result, empty: true });
      return;
    }
    save(result.transcript, audio);
  };

  const [typed, setTyped] = useState("");

  if (!passed)
    return (
      <section className="screen center">
        <p className="body">{t("notPassed")}</p>
        <button className="btn primary" onClick={() => go(5)}>
          {t("toCheck")}
        </button>
      </section>
    );

  if (state === "done")
    return (
      <section className="screen center done">
        <div className="stamp ok big" role="img" aria-label={t("understood")}>
          <Icon name="check" size={56} />
          <span>{t("understood")}</span>
        </div>
        <dl className="receipt">
          <div>
            <dt>{t("reference")}</dt>
            <dd className="ref">{ref}</dd>
          </div>
          <div>
            <dt>{t("colDate")}</dt>
            <dd>{new Date().toLocaleString()}</dd>
          </div>
          {transcript && (
            <div>
              <dt>{t("youSaid")}</dt>
              <dd>“{transcript}”</dd>
            </div>
          )}
        </dl>
        <div className="actions">
          <button className="btn primary" onClick={() => ctx.reset()}>
            {t("startOver")}
          </button>
          <a className="btn quiet" href="/lender">
            {t("lenderLink")}
          </a>
        </div>
      </section>
    );

  const recording = state === "recording";
  return (
    <section className="screen">
      <h1 className="title">{t("consentTitle")}</h1>
      <p className="body">{t("consentSpoken")}</p>
      <p className="hint left">{t("consentExample", { emi: `₹${Number(emi).toLocaleString("en-IN")}`, months: String(months) })}</p>

      {state === "saving" ? (
        <Spinner label={t("saving")} />
      ) : (
        <div className="record">
          <button
            className={`mic big ${recording ? "live" : ""}`}
            onClick={recording ? stopRecording : record}
            aria-label={recording ? t("stop") : t("record")}
          >
            <Thumbprint level={mic.level} live={recording} />
          </button>
          <div className="dock-label">{recording ? t("recording", { s: left }) : t("record")}</div>
          {recording && mic.interim && <div className="interim">“{mic.interim}”</div>}
          {state === "error" && <p className="notice warn">{t("error")}</p>}
        </div>
      )}

      {state === "idle" || state === "error" ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (typed.trim()) save(typed.trim(), null);
          }}
        >
          <label className="field-label" htmlFor="consent-input">
            {t("typeConsent")}
          </label>
          <div className="type-row">
            <input
              id="consent-input"
              value={typed}
              placeholder={t("consentTyped")}
              onChange={(e) => setTyped(e.target.value)}
              autoComplete="off"
            />
            <button type="submit" disabled={!typed.trim()}>
              {t("saveConsent")}
            </button>
          </div>
        </form>
      ) : null}
    </section>
  );
}
