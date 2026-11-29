import en from "./en.json";
import ta from "./ta.json";
import hi from "./hi.json";

export type Lang = "ta" | "hi" | "en";
export type Strings = typeof en;
export type StrKey = keyof Strings;

const ALL: Record<Lang, Strings> = { en, ta, hi };

export const BCP47: Record<Lang, string> = { ta: "ta-IN", hi: "hi-IN", en: "en-IN" };

/** t("unclearSpoken", { parts: "..." }) */
export function makeT(lang: Lang) {
  return (key: StrKey, vars?: Record<string, string | number>): string => {
    let s: string = ALL[lang][key] ?? en[key] ?? String(key);
    if (vars) for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(String(v));
    return s;
  };
}
export type T = ReturnType<typeof makeT>;

/** English version of the same string (for when the device has no Tamil/Hindi voice). */
export function tEn(key: StrKey, vars?: Record<string, string | number>) {
  return makeT("en")(key, vars);
}

export function langName(lang: Lang) {
  return ALL[lang].langName;
}
