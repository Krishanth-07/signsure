import { useEffect, useMemo, useRef } from "react";
import { Icon } from "./components";
import type { T } from "./i18n";

/** Find `snippet` inside `text`, ignoring differences in spaces and line breaks. */
function findRange(text: string, snippet?: string | null): [number, number] | null {
  if (!snippet || snippet === "built-in sample") return null;
  const words = snippet.trim().split(/\s+/).filter(Boolean);
  if (!words.length) return null;
  const esc = (w: string) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const m = new RegExp(words.map(esc).join("\\s+")).exec(text);
  return m ? [m.index, m.index + m[0].length] : null;
}

/** The borrower's own agreement, with the clause being explained marked in highlighter. */
export function PaperView({ text, highlight, label }: { text: string; highlight?: string | null; label: string }) {
  const range = useMemo(() => findRange(text, highlight), [text, highlight]);
  const markRef = useRef<HTMLElement>(null);

  useEffect(() => {
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    markRef.current?.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
  }, [range?.[0]]);

  return (
    <figure className="paper" aria-label={label}>
      <figcaption>{label}</figcaption>
      <div className="paper-text">
        {range ? (
          <>
            {text.slice(0, range[0])}
            <mark ref={markRef}>{text.slice(range[0], range[1])}</mark>
            {text.slice(range[1])}
          </>
        ) : (
          text
        )}
      </div>
    </figure>
  );
}

/** Start screen illustration: an agreement excerpt, marked up and explained in plain words. */
export function HeroPaper({ t }: { t: T }) {
  return (
    <figure className="paper hero-paper" aria-label={t("heroAlt")}>
      <div className="paper-doc-title">Loan Agreement</div>
      <div className="clause">
        <p>
          2. Repayment: The loan shall be repaid in 12 (twelve) equal monthly instalments (EMI) of{" "}
          <mark>Rs. 4,950 each</mark>, starting one month after disbursement.
        </p>
        <p className="annot">
          <Icon name="speaker" size={18} />
          {t("heroNote1")}
        </p>
      </div>
      <div className="clause">
        <p>
          3. Processing Fee: A non-refundable <mark>processing fee of Rs. 1,500</mark> will be deducted from the loan
          amount at disbursement.
        </p>
        <p className="annot">
          <Icon name="speaker" size={18} />
          {t("heroNote2")}
        </p>
      </div>
      <div className="clause">
        <p>
          4. Late Payment: A <mark className="red">late payment penalty of Rs. 500</mark> will be charged for each
          missed or delayed instalment.
        </p>
        <p className="annot red">
          <Icon name="alert" size={18} />
          {t("heroNote3")}
        </p>
      </div>
    </figure>
  );
}
