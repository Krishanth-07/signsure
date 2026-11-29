import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, type Card, type Config, type DocumentResult } from "./api";
import { Notice, Progress } from "./components";
import { makeT, tEn, type Lang, type StrKey, type T } from "./i18n";
import Lender from "./pages/Lender";
import Ask from "./screens/Ask";
import Check from "./screens/Check";
import Consent from "./screens/Consent";
import Explain from "./screens/Explain";
import Family from "./screens/Family";
import Read, { type Pending } from "./screens/Read";
import RedFlags from "./screens/RedFlags";
import Welcome from "./screens/Welcome";
import { useMic, speechSupported, type Mic, type SpeechResult, type VoiceError } from "./voice/useSpeech";
import { useTTS, type TTS } from "./voice/useTTS";

export interface Ctx {
  lang: Lang;
  t: T;
  tts: TTS;
  mic: Mic;
  /** speak a UI string in the chosen language (English voice fallback if needed) */
  say: (key: StrKey, vars?: Record<string, string | number>) => Promise<void>;
  go: (step: number) => void;
  doc: DocumentResult | null;
  setDoc: (d: DocumentResult | null) => void;
  cards: Card[];
  setCards: (c: Card[]) => void;
  attempts: number[];
  setAttempts: (a: number[]) => void;
  passed: boolean;
  setPassed: (p: boolean) => void;
  reset: () => void;
  /**
   * Handle a failed listen. Returns true when the result was an error the app has now explained
   * (spoken + shown), so the screen should not treat it as an answer.
   */
  voiceFailed: (r: SpeechResult) => boolean;
}

const VOICE_ERROR_KEY: Record<VoiceError, StrKey> = {
  "no-speech": "noisy",
  blocked: "micBlocked",
  "no-mic": "errNoMic",
  network: "errNetwork",
  unsupported: "speechUnsupported",
};

function loadLang(): Lang {
  try {
    const l = localStorage.getItem("signsure.lang.v2");
    if (l === "ta" || l === "hi" || l === "en") return l;
  } catch {
    /* storage blocked */
  }
  return "en";
}

export default function App() {
  if (window.location.pathname.replace(/\/$/, "") === "/lender") return <Lender />;
  return <Flow />;
}

function Flow() {
  const [lang, setLangState] = useState<Lang>(loadLang);
  const [step, setStep] = useState(0);
  const [pending, setPending] = useState<Pending | null>(null);
  const [doc, setDoc] = useState<DocumentResult | null>(null);
  const [cards, setCards] = useState<Card[]>([]);
  const [attempts, setAttempts] = useState<number[]>([0, 0, 0]);
  const [passed, setPassed] = useState(false);
  const [config, setConfig] = useState<Config | null>(null);

  const t = useMemo(() => makeT(lang), [lang]);

  // On each new step, move keyboard/screen-reader focus to the new screen's heading.
  const firstRender = useRef(true);
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    // Some screens show a spinner first, so wait (up to 2 s) for the heading to appear.
    // Don't take focus away if the person has already moved into the new screen.
    let tries = 0;
    const id = window.setInterval(() => {
      const active = document.activeElement;
      const userMoved = active && active !== document.body && document.querySelector("main")?.contains(active);
      const h = document.querySelector<HTMLElement>("main h1");
      if (userMoved || h || ++tries > 20) {
        clearInterval(id);
        if (h && !userMoved) {
          h.tabIndex = -1;
          h.focus({ preventScroll: true });
        }
      }
    }, 100);
    return () => clearInterval(id);
  }, [step]);
  const tts = useTTS(lang);
  const mic = useMic(lang);

  useEffect(() => {
    api.config().then(setConfig).catch(() => setConfig({ ai_mode: "offline", model: null, thresholds: {} }));
  }, []);

  const setLang = (l: Lang) => {
    setLangState(l);
    try {
      localStorage.setItem("signsure.lang.v2", l);
    } catch {
      /* ignore */
    }
  };

  const say = useCallback(
    (key: StrKey, vars?: Record<string, string | number>) => tts.speak(t(key, vars), tEn(key, vars)),
    [tts, t],
  );

  // Voice problems are explained once, spoken and on screen, instead of a generic "it is noisy".
  const [voiceIssue, setVoiceIssue] = useState<StrKey | null>(null);
  const [langFallback, setLangFallback] = useState(false);
  const voiceFailed = useCallback(
    (r: SpeechResult) => {
      if (r.langFallback) setLangFallback(true);
      if (!r.empty) return false;
      const key = VOICE_ERROR_KEY[r.error ?? "no-speech"];
      if (r.error && r.error !== "no-speech") setVoiceIssue(key);
      tts.speak(t(key), tEn(key));
      return true;
    },
    [tts, t],
  );

  // Browser back button moves between steps instead of leaving the app.
  const stepRef = useRef(0);
  const go = useCallback(
    (s: number, fromHistory = false) => {
      tts.stop();
      mic.stop();
      if (!fromHistory && s !== stepRef.current) {
        if (s === 0) window.history.replaceState({ step: 0 }, "");
        else window.history.pushState({ step: s }, "");
      }
      stepRef.current = s;
      setStep(s);
      window.scrollTo(0, 0);
    },
    [tts, mic],
  );
  useEffect(() => {
    window.history.replaceState({ step: 0 }, "");
    const onPop = (e: PopStateEvent) => {
      const s = typeof e.state?.step === "number" ? e.state.step : 0;
      // Step 1 is the one-off "reading your paper" screen: going back past it returns to the start.
      go(s === 1 ? 0 : s, true);
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const reset = useCallback(() => {
    setDoc(null);
    setCards([]);
    setAttempts([0, 0, 0]);
    setPassed(false);
    setPending(null);
    go(0);
  }, [go]);

  const ctx: Ctx = {
    lang, t, tts, mic, say, go, doc, setDoc, cards, setCards, attempts, setAttempts, passed, setPassed, reset,
    voiceFailed,
  };

  const startWith = (p: Pending) => {
    setDoc(null);
    setCards([]);
    setAttempts([0, 0, 0]);
    setPassed(false);
    setPending(p);
    go(1);
  };

  return (
    <div className="app">
      <header className="top">
        <div className="top-row">
          <button className="brand" onClick={reset} aria-label={t("home")}>
            Sign<span>Sure</span>
          </button>
          <div className="step-name">
            <span>{t("stepOf", { n: step + 1 })}</span>
            <strong>{t(`step${step}` as StrKey)}</strong>
          </div>
        </div>
        <Progress step={step} />
      </header>
      <div className="notices">
        {config?.ai_mode === "offline" && step === 0 && <Notice tone="info">{t("offlineBanner")}</Notice>}
        {tts.missingVoice && <Notice tone="warn">{t("voiceMissing", { lang: t("langName") })}</Notice>}
        {!speechSupported && <Notice tone="warn">{t("speechUnsupported")}</Notice>}
        {speechSupported && voiceIssue && <Notice tone="warn">{t(voiceIssue)}</Notice>}
        {!voiceIssue && mic.micError && <Notice tone="warn">{t("micBlocked")}</Notice>}
        {langFallback && lang !== "en" && <Notice tone="info">{t("langFallback", { lang: t("langName") })}</Notice>}
      </div>

      <main>
        {step === 0 && <Welcome ctx={ctx} setLang={setLang} onStart={startWith} />}
        {step === 1 && pending && <Read ctx={ctx} pending={pending} onRetake={startWith} />}
        {step === 2 && <Explain ctx={ctx} />}
        {step === 3 && <RedFlags ctx={ctx} />}
        {step === 4 && <Ask ctx={ctx} />}
        {step === 5 && <Check ctx={ctx} />}
        {step === 6 && <Family ctx={ctx} />}
        {step === 7 && <Consent ctx={ctx} />}
      </main>
    </div>
  );
}
