import { useEffect, useState } from "react";
import type { Ctx } from "../App";
import { api } from "../api";
import { Icon, MicButton, Spinner } from "../components";
import type { SpeechResult } from "../voice/useSpeech";

interface QA {
  q: string;
  a: string;
  en: string;
}

export default function Ask({ ctx }: { ctx: Ctx }) {
  const { t, tts, mic, doc, lang, go } = ctx;
  const [history, setHistory] = useState<QA[]>([]);
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState("");

  useEffect(() => {
    ctx.say("askSpoken");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const ask = async (q: string) => {
    if (!doc || !q.trim()) return;
    setBusy(true);
    try {
      const r = await api.ask(doc.document_id, lang, q.trim());
      setHistory((h) => [{ q: q.trim(), a: r.answer, en: r.answer_en }, ...h]);
      tts.speak(r.answer, r.answer_en);
    } catch {
      ctx.say("error");
    } finally {
      setBusy(false);
    }
  };

  const onVoice = (r: SpeechResult) => {
    if (ctx.voiceFailed(r)) return;
    ask(r.transcript);
  };

  return (
    <section className="screen with-dock">
      <h1 className="title">{t("askTitle")}</h1>
      <p className="hint left">{t("askExample")}</p>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(text);
          setText("");
        }}
      >
        <label className="field-label" htmlFor="ask-input">
          {t("typeHere")}
        </label>
        <div className="type-row">
          <input id="ask-input" value={text} onChange={(e) => setText(e.target.value)} autoComplete="off" />
          <button type="submit" disabled={busy || !text.trim()}>
            {t("send")}
          </button>
        </div>
      </form>

      {busy && <Spinner />}
      <div className="thread" aria-live="polite">
        {history.map((h, i) => (
          <div key={i} className="exchange">
            <p className="said">{h.q}</p>
            <button className="reply" onClick={() => tts.speak(h.a, h.en)}>
              <Icon name="speaker" size={20} />
              <span>{h.a}</span>
            </button>
          </div>
        ))}
      </div>

      <div className="actions">
        <button className="btn primary xl" onClick={() => go(5)}>
          {t("noMoreQuestions")}
        </button>
      </div>

      <MicButton
        mic={mic}
        onStart={tts.stop}
        onResult={onVoice}
        label={t("holdToSpeak")}
        listeningLabel={t("listening")}
        disabled={busy}
      />
    </section>
  );
}
