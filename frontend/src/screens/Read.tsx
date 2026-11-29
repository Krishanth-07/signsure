import { useEffect, useRef, useState } from "react";
import type { Ctx } from "../App";
import { api, type DocumentResult } from "../api";
import { Icon, Spinner } from "../components";
import { tEn, type StrKey } from "../i18n";

export type Pending = { kind: "sample"; which: "microfinance" | "gold" } | { kind: "file"; file: File };

const BAD = ["ocr_too_short", "ocr_unavailable", "bad_image"];

export default function Read({ ctx, pending, onRetake }: { ctx: Ctx; pending: Pending; onRetake: (p: Pending) => void }) {
  const { t, tts, go, setDoc } = ctx;
  const [result, setResult] = useState<DocumentResult | null>(null);
  const [unclear, setUnclear] = useState<string[] | null>(null);
  const [error, setError] = useState(false);
  const retakeRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let cancelled = false;
    setResult(null);
    setUnclear(null);
    setError(false);
    if (pending.kind === "file") ctx.say("readingSpoken");
    const p = pending.kind === "sample" ? api.sample(pending.which) : api.upload(pending.file, pending.file.name);
    p.then((r) => {
      if (cancelled) return;
      setResult(r);
      setDoc(r);
      const missing = r.warnings.filter((w) => w.startsWith("missing:")).map((w) => w.slice(8));
      const bad = r.warnings.some((w) => BAD.includes(w));
      if (pending.kind === "file" && (bad || missing.length)) {
        const parts = bad ? ["text"] : missing;
        setUnclear(parts);
        const list = (tr: (k: StrKey) => string) => parts.map((k) => tr(`part_${k}` as StrKey)).join(", ");
        tts.speak(t("unclearSpoken", { parts: list(t) }), tEn("unclearSpoken", { parts: list(tEn) }));
      } else {
        go(2);
      }
    }).catch(() => !cancelled && setError(true));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pending]);

  if (error)
    return (
      <section className="screen center">
        <p className="body">{t("error")}</p>
        <button className="btn" onClick={() => ctx.reset()}>
          {t("back")}
        </button>
      </section>
    );

  if (unclear && result)
    return (
      <section className="screen">
        <h1 className="title">{t("unclearTitle")}</h1>
        <div className="guide-frame">
          <div className="corner tl" />
          <div className="corner tr" />
          <div className="corner bl" />
          <div className="corner br" />
          <p>{t("guide")}</p>
        </div>
        <ul className="unclear-list">
          {unclear.map((k) => (
            <li key={k}>{t(`part_${k}` as StrKey)}</li>
          ))}
        </ul>
        <div className="actions">
          <button className="btn primary xl" onClick={() => retakeRef.current?.click()}>
            <Icon name="camera" size={28} />
            {t("retake")}
          </button>
          <button className="btn quiet" onClick={() => go(2)}>
            {t("continueAnyway")}
          </button>
        </div>
        {result.ocr_text_preview && (
          <details className="ocr-details">
            <summary>Text that was read</summary>
            <pre className="ocr">{result.ocr_text_preview}</pre>
          </details>
        )}
        <input
          ref={retakeRef}
          type="file"
          accept="image/*"
          capture="environment"
          hidden
          onChange={(e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (f) onRetake({ kind: "file", file: f });
          }}
        />
      </section>
    );

  return (
    <section className="screen center">
      <Spinner label={t("reading")} />
    </section>
  );
}
