import { useRef } from "react";
import type { Ctx } from "../App";
import { Icon } from "../components";
import { HeroPaper } from "../paper";
import { BCP47, langName, makeT, tEn, type Lang } from "../i18n";
import { speakOnce } from "../voice/useTTS";
import type { Pending } from "./Read";

const LANGS: { code: Lang; label: string }[] = [
  { code: "en", label: "English" },
  { code: "ta", label: "தமிழ்" },
  { code: "hi", label: "हिंदी" },
];

export default function Welcome({
  ctx,
  setLang,
  onStart,
}: {
  ctx: Ctx;
  setLang: (l: Lang) => void;
  onStart: (p: Pending) => void;
}) {
  const { t, lang } = ctx;
  const photoRef = useRef<HTMLInputElement>(null);
  const uploadRef = useRef<HTMLInputElement>(null);

  const pickLang = (l: Lang) => {
    setLang(l);
    // The button speaks its own name and the welcome line, in that language.
    const welcome = makeT(l)("welcomeSpoken");
    const voices = "speechSynthesis" in window ? window.speechSynthesis.getVoices() : [];
    const hasVoice = voices.some((v) => v.lang.replace("_", "-").toLowerCase().startsWith(l));
    if (hasVoice || l === "en" || voices.length === 0) speakOnce(`${langName(l)}. ${welcome}`, BCP47[l]);
    else speakOnce(`${tEn("langName")}. ${tEn("welcomeSpoken")}`, "en-IN");
  };

  const onFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (f) onStart({ kind: "file", file: f });
  };

  const trySamplePhoto = async () => {
    const res = await fetch("/samples/gold_loan.png");
    const blob = await res.blob();
    onStart({ kind: "file", file: new File([blob], "gold_loan.png", { type: "image/png" }) });
  };

  return (
    <section className="screen welcome wide">
      <div className="welcome-main">
      <div className="lang-switch" role="radiogroup" aria-label={t("chooseLanguage")}>
        {LANGS.map((l) => (
          <button
            key={l.code}
            role="radio"
            aria-checked={lang === l.code}
            className={lang === l.code ? "sel" : ""}
            onClick={() => pickLang(l.code)}
          >
            {l.label}
          </button>
        ))}
      </div>

      <h1 className="headline">{t("welcomeTitle")}</h1>
      <p className="body">{t("welcomeBody")}</p>

      <div className="actions">
        <button className="btn primary xl" onClick={() => photoRef.current?.click()}>
          <Icon name="camera" size={28} />
          {t("takePhoto")}
        </button>
        <button className="btn quiet" onClick={() => uploadRef.current?.click()}>
          <Icon name="image" />
          {t("upload")}
        </button>
      </div>

      <h2 className="section-title">{t("orSample")}</h2>
      <div className="slips">
        <button className="slip-btn" onClick={() => onStart({ kind: "sample", which: "microfinance" })}>
          <span className="slip-name">{t("sampleMicro")}</span>
          <span className="slip-amount">₹50,000</span>
          <span className="slip-detail">{t("sampleMicroDetail")}</span>
        </button>
        <button className="slip-btn" onClick={() => onStart({ kind: "sample", which: "gold" })}>
          <span className="slip-name">{t("sampleGold")}</span>
          <span className="slip-amount">₹40,000</span>
          <span className="slip-detail">{t("sampleGoldDetail")}</span>
        </button>
      </div>
      <button className="link" onClick={trySamplePhoto}>
        {t("tryPhotoSample")}
      </button>

      <input ref={photoRef} type="file" accept="image/*" capture="environment" hidden onChange={onFile} />
      <input ref={uploadRef} type="file" accept="image/*" hidden onChange={onFile} />

      <footer className="foot">
        <a href="/lender">{t("lenderLink")}</a>
      </footer>
      </div>
      <aside className="welcome-paper">
        <HeroPaper t={t} />
      </aside>
    </section>
  );
}
