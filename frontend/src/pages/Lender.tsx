import { useEffect, useState } from "react";
import { api, type ConsentRow } from "../api";
import { makeT } from "../i18n";

const t = makeT("en"); // lender staff view is in English
const LANG_NAME: Record<string, string> = { ta: "Tamil", hi: "Hindi", en: "English" };
const FLAG_NAME: Record<string, string> = {
  high_interest: "High interest",
  high_penalty: "High late fine",
  high_fee: "High fee",
  "missing:principal": "Loan amount not written",
  "missing:emi": "Monthly payment not written",
  "missing:tenure_months": "Months not written",
  "missing:late_penalty": "Late fine not written",
  "missing:default_consequence": "Default terms not written",
  "missing:prepayment": "Early payment not written",
};

export default function Lender() {
  const [rows, setRows] = useState<ConsentRow[] | null>(null);
  const [error, setError] = useState(false);

  const load = () =>
    api
      .consents()
      .then((r) => {
        setRows(r);
        setError(false);
      })
      .catch(() => setError(true));

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="app lender">
      <header className="top">
        <div className="top-row">
          <a className="brand" href="/">
            Sign<span>Sure</span>
          </a>
          <button className="btn-small" onClick={load}>
            {t("refresh")}
          </button>
        </div>
      </header>
      <main>
        <h1 className="title">{t("lenderTitle")}</h1>
        <p className="fine-print">{t("lenderNote")}</p>
        {error && <p className="notice warn">{t("error")}</p>}
        {rows && rows.length === 0 && <p className="body">{t("empty")}</p>}
        {rows && rows.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{t("colDate")}</th>
                  <th>{t("colRef")}</th>
                  <th>{t("colLang")}</th>
                  <th>{t("colResult")}</th>
                  <th>{t("colAttempts")}</th>
                  <th>{t("colFlags")}</th>
                  <th>{t("colTranscript")}</th>
                  <th>{t("colAudio")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.reference}>
                    <td>{new Date(r.created_at).toLocaleString()}</td>
                    <td>
                      <strong>{r.reference}</strong>
                    </td>
                    <td>{LANG_NAME[r.language] ?? r.language}</td>
                    <td>
                      <span className={`pill ${r.passed ? "ok" : "bad"}`}>{r.passed ? t("pass") : t("fail")}</span>
                    </td>
                    <td>{r.attempts.join(" / ")}</td>
                    <td>
                      {r.red_flags.length ? r.red_flags.map((f) => <div key={f}>{FLAG_NAME[f] ?? f}</div>) : "None"}
                    </td>
                    <td className="tx">{r.transcript || "—"}</td>
                    <td>
                      {r.has_audio ? (
                        <audio controls preload="none" src={`/api/consents/${r.reference}/audio`} />
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </div>
  );
}
