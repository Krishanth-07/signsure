import { useCallback, useRef, useState } from "react";
import { BCP47, type Lang } from "../i18n";
import { useVolume } from "./useVolume";

/** Why listening failed, in terms the app can explain to the borrower. */
export type VoiceError =
  | "no-speech"      // heard nothing (noise / too quiet / silent)
  | "blocked"        // microphone permission denied
  | "no-mic"         // no microphone found / in use by another app
  | "network"        // the browser's speech service can't be reached
  | "unsupported";   // this browser has no speech recognition

export interface SpeechResult {
  transcript: string;
  /** 0..1; 0 means the browser did not report one */
  confidence: number;
  /** nothing recognised */
  empty: boolean;
  /** mic level stayed very low the whole time */
  quiet: boolean;
  error?: VoiceError;
  /** recognition fell back to English because the browser doesn't support the chosen language */
  langFallback?: boolean;
}

const SR: any =
  typeof window !== "undefined" ? (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition : null;

export const speechSupported = !!SR;

// Android Chrome lets only one consumer use the microphone: opening our own stream for the
// volume meter would make speech recognition fail. There we animate from recognition events instead.
const IS_ANDROID = typeof navigator !== "undefined" && /Android/i.test(navigator.userAgent);

// Remember languages the browser refused, so we don't fail on every press.
const unsupportedLangs = new Set<string>();

function mapError(code: string): VoiceError | "lang" | null {
  switch (code) {
    case "no-speech":
      return "no-speech";
    case "not-allowed":
    case "service-not-allowed":
      return "blocked";
    case "audio-capture":
      return "no-mic";
    case "network":
      return "network";
    case "language-not-supported":
      return "lang";
    default:
      return null; // 'aborted' etc.
  }
}

/**
 * Push-to-talk speech recognition (Web Speech API) + live volume meter.
 * start() begins listening at once; stop() ends it; the promise from start() resolves with the result.
 */
export function useMic(lang: Lang) {
  const vol = useVolume();
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [pulse, setPulse] = useState(0); // meter substitute when we can't open our own stream
  const recRef = useRef<any>(null);
  const timerRef = useRef<number>(0);
  const activeRef = useRef(false);
  const stopRequested = useRef(false);

  const stop = useCallback(() => {
    clearTimeout(timerRef.current);
    stopRequested.current = true;
    try {
      recRef.current?.stop();
    } catch {
      /* already stopped */
    }
  }, []);

  const start = useCallback(
    (opts?: { maxMs?: number; keepStream?: boolean; onStream?: (s: MediaStream) => void }) =>
      new Promise<SpeechResult>((resolve) => {
        if (activeRef.current) {
          // Already listening: treat a second press as "stop" and let the first call resolve.
          stop();
          return resolve({ transcript: "", confidence: 0, empty: true, quiet: false });
        }
        activeRef.current = true;
        stopRequested.current = false;
        setInterim("");
        setListening(true); // show "listening" immediately so a quick release is caught

        const useMeter = !IS_ANDROID || !!opts?.keepStream || !SR;
        const streamReady = useMeter
          ? vol.start().then((s) => {
              if (s && opts?.onStream) opts.onStream(s);
              return s;
            })
          : Promise.resolve(null);

        const finish = (r: SpeechResult) => {
          clearTimeout(timerRef.current);
          activeRef.current = false;
          setListening(false);
          setPulse(0);
          streamReady.then(() => {
            const peak = opts?.keepStream ? vol.peak() : vol.stop();
            resolve({ ...r, quiet: useMeter ? peak < 0.03 : false });
          });
        };

        if (!SR) {
          // No recognition (Firefox, some in-app browsers): still allow recording via the stream.
          timerRef.current = window.setTimeout(
            () => finish({ transcript: "", confidence: 0, empty: true, quiet: false, error: "unsupported" }),
            opts?.maxMs ?? 4000,
          );
          return;
        }

        const run = (bcp: string, isFallback: boolean) => {
          const rec = new SR();
          recRef.current = rec;
          rec.lang = bcp;
          rec.interimResults = true;
          rec.continuous = true;
          rec.maxAlternatives = 1;
          let finalText = "";
          let allText = "";
          let confSum = 0;
          let confN = 0;
          let err: VoiceError | "lang" | null = null;

          rec.onresult = (e: any) => {
            finalText = "";
            allText = "";
            confSum = 0;
            confN = 0;
            for (let i = 0; i < e.results.length; i++) {
              const r = e.results[i];
              const txt = String(r[0].transcript || "").trim();
              allText += (allText ? " " : "") + txt;
              if (r.isFinal) {
                finalText += (finalText ? " " : "") + txt;
                if (typeof r[0].confidence === "number" && r[0].confidence > 0) {
                  confSum += r[0].confidence;
                  confN++;
                }
              }
            }
            setInterim(allText);
            setPulse(0.5 + Math.random() * 0.4);
          };
          rec.onsoundstart = () => setPulse(0.4);
          rec.onerror = (e: any) => {
            err = mapError(String(e?.error || ""));
          };
          rec.onend = () => {
            if (err === "lang" && !isFallback && !stopRequested.current) {
              // e.g. Tamil recognition not available in this browser: retry in Indian English.
              unsupportedLangs.add(bcp);
              return run("en-IN", true);
            }
            const text = (finalText || allText).trim();
            finish({
              transcript: text,
              confidence: confN ? confSum / confN : 0,
              empty: !text,
              quiet: false,
              error: text ? undefined : err === "lang" ? "unsupported" : err ?? "no-speech",
              langFallback: isFallback || undefined,
            });
          };
          try {
            rec.start();
            if (stopRequested.current) rec.stop(); // released before recognition started
          } catch {
            finish({ transcript: "", confidence: 0, empty: true, quiet: false, error: "no-mic" });
          }
        };

        const want = BCP47[lang];
        run(unsupportedLangs.has(want) ? "en-IN" : want, unsupportedLangs.has(want));
        timerRef.current = window.setTimeout(() => stop(), opts?.maxMs ?? 15000);
      }),
    [lang, vol, stop],
  );

  return {
    supported: speechSupported,
    listening,
    interim,
    level: IS_ANDROID ? pulse : vol.level,
    micError: vol.error,
    start,
    stop,
    stream: vol.stream,
    releaseStream: vol.stop,
  };
}

export type Mic = ReturnType<typeof useMic>;

/** Lowercase, strip punctuation; keeps Tamil/Devanagari marks. */
export function norm(s: string) {
  return s
    .toLowerCase()
    .replace(/[.,!?;:"'()\[\]{}।]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

const YES = ["yes", "yeah", "yep", "correct", "right", "aamaa", "aama", "amam", "aamam", "ama", "ஆமா", "ஆமாம்", "ஆம்", "சரி",
  "sari", "haan", "han", "ha", "हाँ", "हां", "जी", "ji", "sahi", "सही"];
const NO = ["no", "nope", "wrong", "illai", "illa", "illada", "இல்லை", "இல்ல", "nahi", "nahin", "nai", "नहीं", "ना", "galat", "गलत"];

export function yesNo(text: string): "yes" | "no" | null {
  const words = norm(text).split(" ");
  if (words.some((w) => NO.includes(w))) return "no";
  if (words.some((w) => YES.includes(w))) return "yes";
  return null;
}

const COMMANDS: Record<"repeat" | "slower" | "next" | "back", string[]> = {
  repeat: ["repeat", "again", "once more", "marupadiyum", "marupadi", "மறுபடியும்", "மறுபடி", "திரும்ப", "phir se", "फिर से", "दोबारा", "dobara"],
  slower: ["slow", "slower", "slowly", "mella", "மெல்ல", "மெதுவா", "மெதுவாக", "methuva", "dheere", "धीरे", "आराम से"],
  next: ["next", "go on", "continue", "adutthu", "aduthu", "அடுத்து", "அடுத்தது", "aage", "आगे", "अगला", "agla"],
  back: ["back", "previous", "go back", "pinnaal", "pinnal", "pinnadi", "பின்னால்", "பின்னாடி", "முந்தைய", "peeche", "पीछे", "pichla", "पिछला"],
};

export function voiceCommand(text: string): keyof typeof COMMANDS | null {
  const t = " " + norm(text) + " ";
  for (const [cmd, words] of Object.entries(COMMANDS) as [keyof typeof COMMANDS, string[]][]) {
    if (words.some((w) => t.includes(" " + w + " ") || (/[^\x00-\x7f]/.test(w) && t.includes(w)))) return cmd;
  }
  return null;
}
