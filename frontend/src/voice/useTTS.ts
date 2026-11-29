import { useCallback, useEffect, useRef, useState } from "react";
import { BCP47, type Lang } from "../i18n";

function findVoice(all: SpeechSynthesisVoice[], bcp: string): SpeechSynthesisVoice | undefined {
  const norm = (s: string) => s.replace("_", "-").toLowerCase();
  const want = norm(bcp);
  const base = want.split("-")[0];
  // Voices installed on the device first: online voices can stall without a good connection.
  const voices = [...all].sort((a, b) => Number(b.localService) - Number(a.localService));
  return (
    voices.find((v) => norm(v.lang) === want) ||
    voices.find((v) => norm(v.lang).startsWith(base + "-")) ||
    voices.find((v) => norm(v.lang) === base)
  );
}

/** Speak a short text in a specific language, outside the hook (used by the language buttons). */
export function speakOnce(text: string, bcp: string) {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  const v = findVoice(window.speechSynthesis.getVoices(), bcp);
  if (v) u.voice = v;
  u.lang = v?.lang || bcp;
  setTimeout(() => window.speechSynthesis.speak(u), 30);
}

export interface TTS {
  supported: boolean;
  /** true when the chosen language has no installed voice (we speak English instead) */
  missingVoice: boolean;
  speaking: boolean;
  rate: number;
  setRate: (r: number) => void;
  /** Speak `text` in the UI language. If no voice for it, speak `fallbackEn` with an English voice. */
  speak: (text: string, fallbackEn?: string, opts?: { rate?: number }) => Promise<void>;
  stop: () => void;
}

export function useTTS(lang: Lang): TTS {
  const supported = typeof window !== "undefined" && "speechSynthesis" in window;
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [speaking, setSpeaking] = useState(false);
  const [rate, setRate] = useState(0.95);
  const token = useRef(0);

  useEffect(() => {
    if (!supported) return;
    const load = () => setVoices(window.speechSynthesis.getVoices());
    load();
    window.speechSynthesis.addEventListener("voiceschanged", load);
    return () => window.speechSynthesis.removeEventListener("voiceschanged", load);
  }, [supported]);

  const langVoice = findVoice(voices, BCP47[lang]);
  const enVoice = findVoice(voices, "en-IN") || findVoice(voices, "en-GB") || findVoice(voices, "en-US");
  // Voices load async; only report "missing" once the list has arrived.
  const missingVoice = supported && voices.length > 0 && !langVoice && lang !== "en";

  const stop = useCallback(() => {
    token.current++;
    if (supported) window.speechSynthesis.cancel();
    setSpeaking(false);
  }, [supported]);

  const speak = useCallback(
    (text: string, fallbackEn?: string, opts?: { rate?: number }) =>
      new Promise<void>((resolve) => {
        if (!supported || !text) return resolve();
        const my = ++token.current;
        window.speechSynthesis.cancel();
        const useFallback = !langVoice && lang !== "en" && voices.length > 0 && !!fallbackEn;
        const u = new SpeechSynthesisUtterance(useFallback ? fallbackEn! : text);
        const voice = useFallback ? enVoice : langVoice;
        if (voice) u.voice = voice;
        u.lang = voice?.lang || (useFallback ? "en-IN" : BCP47[lang]);
        u.rate = opts?.rate ?? rate;
        let done = false;
        const finish = () => {
          if (done) return;
          done = true;
          clearTimeout(safety);
          if (token.current === my) setSpeaking(false);
          resolve();
        };
        // Some browsers never fire `end`; don't let the flow hang.
        const safety = window.setTimeout(finish, 2500 + u.text.length * 110 / (u.rate || 1));
        // If the voice never starts at all (stalled online voice, no audio device), give up quickly.
        let started = false;
        const noStart = window.setTimeout(() => {
          if (!started && token.current === my) {
            window.speechSynthesis.cancel();
            finish();
          }
        }, 4000);
        u.onstart = () => {
          started = true;
          clearTimeout(noStart);
        };
        u.onend = () => {
          clearTimeout(noStart);
          finish();
        };
        u.onerror = () => {
          clearTimeout(noStart);
          finish();
        };
        setSpeaking(true);
        // Chrome quirk: speaking right after cancel() can be dropped without a tick.
        setTimeout(() => window.speechSynthesis.speak(u), 30);
      }),
    [supported, langVoice, enVoice, lang, voices.length, rate],
  );

  useEffect(() => () => stop(), [stop]);

  return { supported, missingVoice, speaking, rate, setRate, speak, stop };
}
