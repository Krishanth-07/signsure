import { useCallback, useEffect, useState } from "react";
import type { Ctx } from "../App";
import { api } from "../api";
import { CARD_ICON, Icon, MicButton, Spinner } from "../components";
import { PaperView } from "../paper";
import { voiceCommand, type SpeechResult } from "../voice/useSpeech";

/** "₹10,900  (~39% / yr)" -> ["₹10,900", "~39% / yr"] */
function splitValue(v: string): [string, string] {
  const m = v.match(/^(.*?)\s{2,}\((.*)\)$/);
  return m ? [m[1], m[2]] : [v, ""];
}

export default function Explain({ ctx }: { ctx: Ctx }) {
  const { t, tts, mic, doc, cards, setCards, lang, go } = ctx;
  const [idx, setIdx] = useState(0);
  const [slow, setSlow] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!doc) return;
    let cancelled = false;
    api
      .explain(doc.document_id, lang)
      .then((c) => !cancelled && setCards(c))
      .catch(() => !cancelled && setError(true));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [doc?.document_id, lang]);

  const card = cards[idx];

  const speakCard = useCallback(
    (rate?: number) => {
      if (!card) return;
      tts.speak(card.spoken_text, card.spoken_text_en, { rate: rate ?? (slow ? 0.7 : tts.rate) });
    },
    [card, tts, slow],
  );

  useEffect(() => {
    speakCard();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [card?.key, card?.spoken_text]);

  const last = idx === cards.length - 1;
  const next = () => (last ? go(3) : setIdx(idx + 1));
  const back = () => idx > 0 && setIdx(idx - 1);
  const slower = () => {
    setSlow(true);
    speakCard(0.7);
  };

  const onVoice = (r: SpeechResult) => {
    if (ctx.voiceFailed(r)) return;
    const cmd = voiceCommand(r.transcript);
    if (cmd === "repeat") speakCard();
    else if (cmd === "slower") slower();
    else if (cmd === "next") next();
    else if (cmd === "back") back();
    else ctx.say("commandsHint");
  };

  if (error) return <p className="body">{t("error")}</p>;
  if (!card)
    return (
      <section className="screen center">
        <Spinner />
      </section>
    );

  const source = doc?.fields[card.key]?.source_text;
  const [value, rawNote] = splitValue(card.display_value);
  const rate = rawNote.match(/(\d+)%/);
  const note = rate ? t("perYear", { n: rate[1] }) : rawNote;
  const showFigure = card.missing || /[0-9]/.test(value); // skip symbol-only values like ✗ or ⚠️

  return (
    <section className="screen with-dock wide explain">
      {doc?.text && (
        <aside className="paper-col">
          <PaperView text={doc.text} highlight={source} label={t("paperLabel")} />
        </aside>
      )}
      <div className="explain-col">
      <div className="screen-head">
        <h1 className="title">{t("explainTitle")}</h1>
        <span className="counter">{t("pointOf", { n: idx + 1, total: cards.length })}</span>
      </div>

      <article className={`slip ${card.missing ? "missing" : ""} ${tts.speaking ? "speaking" : ""}`} aria-live="polite">
        <header className="slip-head">
          <span className="slip-icon">
            <Icon name={card.missing ? "question" : CARD_ICON[card.key] ?? "question"} />
          </span>
          <span className="slip-title">{card.title}</span>
          {tts.speaking && (
            <span className="speaking-mark" aria-hidden>
              <Icon name="speaker" size={20} />
            </span>
          )}
        </header>
        {showFigure && <div className="figure">{card.missing ? t("notWritten") : value}</div>}
        {note && <div className="figure-note">{note}</div>}
        <p className="slip-text">{card.spoken_text}</p>
        {source && source !== "built-in sample" && (
          <blockquote className="quote">
            <span>{t("fromPaper")}</span>
            {source}
          </blockquote>
        )}
      </article>

      <div className="toolbar">
        <button className="tool" onClick={back} disabled={idx === 0}>
          <Icon name="prev" />
          {t("back")}
        </button>
        <button className="tool" onClick={() => speakCard()}>
          <Icon name="repeat" />
          {t("repeat")}
        </button>
        <button className="tool" onClick={slower}>
          <Icon name="slow" />
          {t("slower")}
        </button>
        <button className="tool primary" onClick={next}>
          <Icon name="next" />
          {last ? t("seeWarnings") : t("next")}
        </button>
      </div>
      <p className="hint">{t("commandsHint")}</p>

      <MicButton
        mic={mic}
        onStart={tts.stop}
        onResult={onVoice}
        label={t("holdToSpeak")}
        listeningLabel={t("listening")}
        maxMs={5000}
      />
      </div>
    </section>
  );
}
