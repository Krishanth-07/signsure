import { useEffect, useRef, useState } from "react";
import type { Ctx } from "../App";
import { api, type CheckResult } from "../api";
import { Icon, MicButton, Spinner } from "../components";
import type { StrKey } from "../i18n";
import { okSound } from "../voice/sounds";
import { yesNo, type SpeechResult } from "../voice/useSpeech";

type Phase = "intro" | "ask" | "thinking" | "confirm" | "passed";
const SILENCE_MS = 8000;
const LOW_CONFIDENCE = 0.6;

export default function Check({ ctx }: { ctx: Ctx }) {
  const { t, tts, mic, doc, lang, go } = ctx;
  const [qi, setQi] = useState(0);
  const [phase, setPhase] = useState<Phase>(ctx.passed ? "passed" : "intro");
  const [heard, setHeard] = useState("");
  const [ticks, setTicks] = useState([false, false, false]);
  const [choices, setChoices] = useState<{ label: string; transcript: string }[] | null>(null);
  const [typed, setTyped] = useState("");

  const qiRef = useRef(0);
  const attemptsRef = useRef<number[]>([0, 0, 0]);
  const silences = useRef(0);
  const timer = useRef<number>(0);
  const pending = useRef<CheckResult | null>(null);
  const alive = useRef(true);

  const clearTimer = () => clearTimeout(timer.current);

  const showChoices = async (q: number) => {
    clearTimer();
    if (!doc) return;
    try {
      setChoices(await api.choices(doc.document_id, q, lang));
    } catch {
      /* keep the text box */
    }
    if (alive.current) ctx.say("tapAnswer");
  };

  const startSilenceTimer = (q: number) => {
    clearTimer();
    timer.current = window.setTimeout(() => {
      if (!alive.current || mic.listening) return;
      silences.current++;
      if (silences.current === 1) askQuestion(q); // repeat the question once
      else showChoices(q); // second silence: tappable answers
    }, SILENCE_MS);
  };

  const askQuestion = async (q: number) => {
    clearTimer();
    setPhase("ask");
    setHeard("");
    await ctx.say(`q${q}` as StrKey);
    if (alive.current && qiRef.current === q) startSilenceTimer(q);
  };

  const apply = async (r: CheckResult) => {
    const q = qiRef.current;
    const a = [...attemptsRef.current];
    a[q]++;
    attemptsRef.current = a;
    ctx.setAttempts(a);
    if (r.correct) {
      setTicks((tk) => tk.map((v, i) => (i === q ? true : v)));
      okSound();
      await tts.speak(r.feedback_spoken, r.feedback_spoken_en);
      if (!alive.current) return;
      setChoices(null);
      silences.current = 0;
      if (q < 2) {
        qiRef.current = q + 1;
        setQi(q + 1);
        askQuestion(q + 1);
      } else {
        setPhase("passed");
        ctx.setPassed(true);
        ctx.say("passedSpoken");
      }
    } else {
      // Re-explain this one point more simply, with an example, then ask again.
      setPhase("ask");
      await tts.speak(r.feedback_spoken, r.feedback_spoken_en, { rate: 0.85 });
      if (!alive.current) return;
      silences.current = 0;
      askQuestion(q);
    }
  };

  const evaluate = async (transcript: string, confidence: number, trusted: boolean) => {
    if (!doc) return;
    clearTimer();
    const q = qiRef.current;
    setPhase("thinking");
    let r: CheckResult;
    try {
      r = await api.check(doc.document_id, q, transcript, lang);
    } catch {
      await ctx.say("error");
      setPhase("ask");
      return;
    }
    if (!alive.current) return;
    if (q < 2 && r.parsed_value === null) {
      setPhase("ask");
      await ctx.say("didNotCatch");
      startSilenceTimer(q);
      return;
    }
    if (!trusted && confidence > 0 && confidence < LOW_CONFIDENCE && r.parsed_value !== null && r.confirm_spoken) {
      // Low confidence: confirm instead of guessing.
      pending.current = r;
      setPhase("confirm");
      await tts.speak(r.confirm_spoken, r.confirm_spoken_en ?? undefined);
      return;
    }
    apply(r);
  };

  const confirm = (yes: boolean) => {
    const r = pending.current;
    pending.current = null;
    if (yes && r) apply(r);
    else askQuestion(qiRef.current);
  };

  const onVoice = async (r: SpeechResult) => {
    clearTimer();
    if (phase === "confirm") {
      if (ctx.voiceFailed(r)) return;
      const yn = yesNo(r.transcript);
      if (yn) confirm(yn === "yes");
      else if (pending.current?.confirm_spoken)
        tts.speak(pending.current.confirm_spoken, pending.current.confirm_spoken_en ?? undefined);
      return;
    }
    if (r.empty) {
      const serious = r.error && r.error !== "no-speech";
      silences.current++;
      ctx.voiceFailed(r); // explains the problem out loud and on screen
      // Mic not usable at all: offer the tap answers straight away. Otherwise after two tries.
      if (serious || silences.current >= 2) showChoices(qiRef.current);
      else startSilenceTimer(qiRef.current);
      return;
    }
    setHeard(r.transcript);
    evaluate(r.transcript, r.confidence, false);
  };

  useEffect(() => {
    alive.current = true;
    if (!ctx.passed) {
      (async () => {
        await ctx.say("checkIntro");
        if (alive.current) askQuestion(0);
      })();
    }
    return () => {
      alive.current = false;
      clearTimer();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (phase === "passed")
    return (
      <section className="screen center">
        <div className="stamp ok" aria-hidden>
          <Icon name="check" size={48} />
        </div>
        <h1 className="title">{t("passedTitle")}</h1>
        <p className="body">{t("passedBody")}</p>
        <div className="actions">
          <button className="btn primary xl" onClick={() => go(6)}>
            {t("continue")}
          </button>
        </div>
      </section>
    );

  return (
    <section className="screen with-dock">
      <div className="screen-head">
        <h1 className="title">{t("checkTitle")}</h1>
        <ol className="qsteps" aria-label={t("questionOf", { n: qi + 1 })}>
          {ticks.map((ok, i) => (
            <li key={i} className={`${ok ? "ok" : ""} ${i === qi ? "now" : ""}`}>
              {ok ? <Icon name="check" size={18} /> : i + 1}
            </li>
          ))}
        </ol>
      </div>

      <button className="question" onClick={() => askQuestion(qi)}>
        <span className="question-label">
          <Icon name="speaker" size={18} />
          {t("questionOf", { n: qi + 1 })}
        </span>
        {t(`q${qi}` as StrKey)}
      </button>

      {heard && (
        <p className="said" role="status">
          <span>{t("youSaid")}</span> {heard}
        </p>
      )}

      {phase === "confirm" && pending.current && (
        <div className="confirm" role="alert">
          <p>{pending.current.confirm_spoken}</p>
          <div className="pair">
            <button className="btn primary" onClick={() => confirm(true)}>
              {t("yes")}
            </button>
            <button className="btn" onClick={() => confirm(false)}>
              {t("no")}
            </button>
          </div>
        </div>
      )}

      {phase === "thinking" && <Spinner />}

      {choices && phase !== "confirm" && (
        <div className="choices">
          <p className="hint left">{t("tapAnswer")}</p>
          {choices.map((c) => (
            <button key={c.label} className="btn choice" onClick={() => evaluate(c.transcript, 1, true)}>
              {c.label}
            </button>
          ))}
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (typed.trim()) evaluate(typed, 1, true);
          setTyped("");
        }}
      >
        <label className="field-label" htmlFor="answer-input">
          {t("typeAnswer")}
        </label>
        <div className="type-row">
          <input
            id="answer-input"
            value={typed}
            onFocus={clearTimer}
            onChange={(e) => {
              clearTimer();
              setTyped(e.target.value);
            }}
            autoComplete="off"
          />
          <button type="submit" disabled={!typed.trim()}>
            {t("send")}
          </button>
        </div>
      </form>

      <MicButton
        mic={mic}
        onStart={() => {
          tts.stop();
          clearTimer();
        }}
        onResult={onVoice}
        label={t("holdToSpeak")}
        listeningLabel={t("listening")}
        maxMs={8000}
        disabled={phase === "intro" || phase === "thinking"}
      />
    </section>
  );
}
