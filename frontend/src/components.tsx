import { useRef, type ReactNode } from "react";
import type { Mic, SpeechResult } from "./voice/useSpeech";

/* ------------------------------------------------------------------ icons */
const PATHS: Record<string, string> = {
  rupee: "M7 4h10M7 8.5h10M7 4h3a4.5 4.5 0 0 1 0 9H7l8 7",
  calendar: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
  count: "M5 9h14M5 15h14M10 4 8 20M16 4l-2 16",
  total: "M17 4H7l6 8-6 8h10",
  plus: "M12 5v14M5 12h14",
  receipt: "M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6",
  clock: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v5l3 2",
  gold: "M4 15l3-6h10l3 6zM4 15h16v3H4zM9 9l1.5-3h3L15 9",
  alert: "M12 3 2 20h20zM12 10v4M12 17v.5",
  fast: "M4 6l7 6-7 6zM13 6l7 6-7 6z",
  camera: "M4 8h4l2-3h4l2 3h4v11H4zM12 10.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7z",
  image: "M4 5h16v14H4zM4 16l5-5 4 4 2-2 5 5M15.5 8.5h.01",
  repeat: "M4 12a8 8 0 0 1 14-5.3M20 4v4h-4M20 12a8 8 0 0 1-14 5.3M4 20v-4h4",
  slow: "M12 3a9 9 0 1 0 9 9M12 12l4-4",
  prev: "M15 5l-7 7 7 7",
  next: "M9 5l7 7-7 7",
  check: "M5 12.5l4.5 4.5L19 7",
  chat: "M4 5h16v11H9l-5 4zM8 10h.01M12 10h.01M16 10h.01",
  speaker: "M4 9h4l5-4v14l-5-4H4zM16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12",
  question: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5v.7M12 17v.5",
  stop: "M7 7h10v10H7z",
  people: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20a6.5 6.5 0 0 1 13 0M16 4.3a3.5 3.5 0 0 1 0 6.4M18 14.5a6.5 6.5 0 0 1 3.5 5.5",
};

/** Card key from the API -> icon name */
export const CARD_ICON: Record<string, string> = {
  principal: "rupee", emi: "calendar", tenure_months: "count", total_repaid: "total", extra_cost: "plus",
  processing_fee: "receipt", late_penalty: "clock", collateral: "gold", default_consequence: "alert",
  prepayment: "fast",
};

export function Icon({ name, size = 24 }: { name: string; size?: number }) {
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d={PATHS[name] ?? PATHS.question} />
    </svg>
  );
}

/* ------------------------------------------------------------------ progress */
export function Progress({ step, total = 8 }: { step: number; total?: number }) {
  return (
    <div className="progress" role="progressbar" aria-valuemin={1} aria-valuemax={total} aria-valuenow={step + 1}>
      {Array.from({ length: total }, (_, i) => (
        <span key={i} className={i < step ? "done" : i === step ? "now" : ""} />
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ thumbprint mic */
// Ridges of a thumb impression. While listening, ridges light up from the centre with the voice level.
const RIDGES = [
  { rx: 6, ry: 8, dash: "30 4" },
  { rx: 11, ry: 14, dash: "52 6 20 5" },
  { rx: 16, ry: 20.5, dash: "70 7 30 6" },
  { rx: 21, ry: 27, dash: "40 6 90 8" },
  { rx: 26, ry: 33, dash: "110 9 50 7" },
  { rx: 31, ry: 39.5, dash: "60 8 120 10" },
  { rx: 36, ry: 46, dash: "150 12 70 9" },
];

export function Thumbprint({ level = 0, live = false }: { level?: number; live?: boolean }) {
  const lit = live ? Math.max(1, Math.round(level * RIDGES.length * 1.4)) : RIDGES.length;
  return (
    <svg className="thumb" viewBox="0 0 100 110" aria-hidden>
      {RIDGES.map((r, i) => (
        <ellipse
          key={i}
          cx="50"
          cy="58"
          rx={r.rx}
          ry={r.ry}
          strokeDasharray={r.dash}
          transform={`rotate(${-8 + i * 2.5} 50 58)`}
          className={i < lit ? "ridge on" : "ridge"}
        />
      ))}
    </svg>
  );
}

/**
 * The microphone. Hold to talk (release to stop), or tap to start and tap again to stop.
 */
export function MicButton({
  mic,
  onResult,
  onStart,
  label,
  listeningLabel,
  maxMs,
  disabled,
}: {
  mic: Mic;
  onResult: (r: SpeechResult) => void;
  onStart?: () => void;
  label: string;
  listeningLabel: string;
  maxMs?: number;
  disabled?: boolean;
}) {
  const downAt = useRef(0);
  const begin = async () => {
    onStart?.();
    downAt.current = Date.now();
    const r = await mic.start({ maxMs });
    onResult(r);
  };
  const onDown = (e: React.PointerEvent) => {
    e.preventDefault();
    if (disabled) return;
    if (mic.listening) {
      mic.stop();
      return;
    }
    begin();
  };
  const onUp = () => {
    if (mic.listening && Date.now() - downAt.current > 600) mic.stop();
  };
  return (
    <div className="dock">
      <button
        className={`mic ${mic.listening ? "live" : ""}`}
        onPointerDown={onDown}
        onPointerUp={onUp}
        onPointerLeave={onUp}
        onContextMenu={(e) => e.preventDefault()}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            if (mic.listening) mic.stop();
            else begin();
          }
        }}
        disabled={disabled}
        aria-label={label}
        aria-pressed={mic.listening}
      >
        <Thumbprint level={mic.level} live={mic.listening} />
      </button>
      <div className="dock-text" role="status">
        <div className="dock-label">{mic.listening ? listeningLabel : label}</div>
        {mic.listening && mic.interim && <div className="interim">“{mic.interim}”</div>}
      </div>
    </div>
  );
}

export function Spinner({ label }: { label?: string }) {
  return (
    <div className="loading" role="status">
      <span className="spinner" aria-hidden />
      {label && <span>{label}</span>}
    </div>
  );
}

export function Notice({ tone, children }: { tone: "info" | "warn"; children: ReactNode }) {
  return <div className={`notice ${tone}`}>{children}</div>;
}
