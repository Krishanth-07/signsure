import { useEffect } from "react";
import type { Ctx } from "../App";
import { Icon } from "../components";

export default function Family({ ctx }: { ctx: Ctx }) {
  const { t, cards, doc, lang, go } = ctx;

  useEffect(() => {
    ctx.say("familySpoken");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const lines = cards
    .filter((c) => !c.missing && /[0-9]/.test(c.display_value))
    .filter((c) => ["principal", "emi", "tenure_months", "total_repaid", "extra_cost", "late_penalty", "collateral"].includes(c.key))
    .map((c) => {
      const v = c.display_value.replace(/\s+\(~(\d+)% \/ yr\)/, (_m, n) => `, ${t("perYear", { n })}`);
      return `• ${c.title}: ${v}`;
    });
  const warnings = (doc?.red_flags ?? []).map((f) => `⚠️ ${f.messages[lang].title}`);
  const summary = [
    `*${t("summaryHeader")}*`,
    ...lines,
    ...(warnings.length ? ["", `*${t("summaryWarnings")}*`, ...warnings] : []),
  ].join("\n");
  const href = `https://wa.me/?text=${encodeURIComponent(summary)}`;

  return (
    <section className="screen">
      <h1 className="title">{t("familyTitle")}</h1>
      <p className="body">{t("familySpoken")}</p>
      <div className="message-preview">
        <pre>{summary}</pre>
      </div>
      <div className="actions">
        <a className="btn whatsapp xl" href={href} target="_blank" rel="noopener noreferrer">
          <Icon name="chat" size={26} />
          {t("sendFamily")}
        </a>
        <button className="btn primary" onClick={() => go(7)}>
          {t("toConsent")}
        </button>
      </div>
    </section>
  );
}
