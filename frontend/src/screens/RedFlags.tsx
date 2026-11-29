import { useEffect, useRef, useState } from "react";
import type { Ctx } from "../App";
import { Icon } from "../components";
import { warnSound } from "../voice/sounds";

export default function RedFlags({ ctx }: { ctx: Ctx }) {
  const { t, tts, doc, lang, go } = ctx;
  const flags = doc?.red_flags ?? [];
  const [current, setCurrent] = useState(-1);
  const run = useRef(0);

  const playAll = async () => {
    const my = ++run.current;
    tts.stop();
    if (!flags.length) {
      await ctx.say("noFlags");
      return;
    }
    await ctx.say("redFlagsIntro");
    for (let i = 0; i < flags.length; i++) {
      if (run.current !== my) return;
      setCurrent(i);
      await warnSound();
      if (run.current !== my) return;
      await tts.speak(flags[i].messages[lang].spoken_text, flags[i].messages.en.spoken_text);
    }
    if (run.current === my) setCurrent(-1);
  };

  useEffect(() => {
    playAll();
    return () => {
      run.current++;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const playOne = async (i: number) => {
    run.current++;
    setCurrent(i);
    await warnSound();
    await tts.speak(flags[i].messages[lang].spoken_text, flags[i].messages.en.spoken_text);
  };

  return (
    <section className="screen">
      <div className="screen-head">
        <h1 className="title">{t("redFlagsTitle")}</h1>
        {flags.length > 0 && <span className="counter danger">{flags.length}</span>}
      </div>

      {flags.length === 0 && (
        <div className="all-clear">
          <Icon name="check" size={28} />
          <p>{t("noFlags")}</p>
        </div>
      )}

      <ol className="flags">
        {flags.map((f, i) => (
          <li key={i}>
            <button className={`flag ${current === i ? "now" : ""}`} onClick={() => playOne(i)}>
              <span className="flag-title">
                <Icon name={f.code === "missing" ? "question" : "alert"} size={22} />
                {f.messages[lang].title}
              </span>
              <span className="flag-text">{f.messages[lang].spoken_text}</span>
              {f.code !== "missing" && f.value !== undefined && (
                <span className="flag-meter">
                  <strong>
                    {f.code === "high_interest"
                      ? t("perYear", { n: Math.round(f.value) })
                      : t(f.code === "high_fee" ? "ofLoan" : "ofEmi", { n: Math.round(f.value) })}
                  </strong>
                  <span>{t("warnLevel", { n: f.threshold ?? 0 })}</span>
                </span>
              )}
            </button>
          </li>
        ))}
      </ol>
      <p className="fine-print">{t("thresholdsNote")}</p>

      <div className="actions">
        <button className="btn primary xl" onClick={() => go(4)}>
          {t("askQuestion")}
        </button>
        <button className="btn quiet" onClick={playAll}>
          <Icon name="repeat" />
          {t("repeat")}
        </button>
      </div>
    </section>
  );
}
