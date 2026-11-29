import type { Lang } from "./i18n";

export interface Field<V = unknown> {
  value: V | null;
  confidence: number;
  source_text: string | null;
}

export interface RedFlag {
  code: "high_interest" | "high_penalty" | "high_fee" | "missing";
  field?: string;
  value?: number;
  threshold?: number;
  amount?: number;
  messages: Record<Lang, { title: string; spoken_text: string }>;
}

export interface DocumentResult {
  document_id: string;
  source: string;
  fields: Record<string, Field<any>>;
  derived: Record<string, number | null>;
  red_flags: RedFlag[];
  ocr_text_preview: string;
  text?: string;
  warnings: string[];
  ai_mode: "offline" | "llm";
}

export interface Card {
  key: string;
  title: string;
  spoken_text: string;
  spoken_text_en: string;
  display_value: string;
  icon: string;
  missing: boolean;
}

export interface CheckResult {
  correct: boolean;
  parsed_value: number | null;
  expected_value: number | null;
  feedback_spoken: string;
  feedback_spoken_en: string;
  confirm_spoken: string | null;
  confirm_spoken_en: string | null;
  choices: { label: string; transcript: string }[];
}

export interface AskResult {
  answer: string;
  answer_en: string;
  grounded_fields: string[];
  mode: string;
}

export interface Config {
  ai_mode: "offline" | "llm";
  model: string | null;
  thresholds: Record<string, number>;
}

export interface ConsentRow {
  reference: string;
  created_at: string;
  document_id: string;
  language: string;
  transcript: string;
  attempts: number[];
  passed: boolean;
  red_flags: string[];
  has_audio: boolean;
}

async function j<T>(res: Response): Promise<T> {
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json() as Promise<T>;
}

const post = (url: string, body: unknown) =>
  fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  config: () => fetch("/api/config").then((r) => j<Config>(r)),
  sample: (kind: "microfinance" | "gold") => post("/api/documents/sample", { kind }).then((r) => j<DocumentResult>(r)),
  upload: (file: Blob, name = "photo.jpg") => {
    const fd = new FormData();
    fd.append("file", file, name);
    return fetch("/api/documents", { method: "POST", body: fd }).then((r) => j<DocumentResult>(r));
  },
  explain: (id: string, language: Lang) => post(`/api/documents/${id}/explain`, { language }).then((r) => j<Card[]>(r)),
  ask: (id: string, language: Lang, question: string) =>
    post(`/api/documents/${id}/ask`, { language, question }).then((r) => j<AskResult>(r)),
  check: (id: string, question_index: number, transcript: string, language: Lang) =>
    post(`/api/documents/${id}/check`, { question_index, transcript, language }).then((r) => j<CheckResult>(r)),
  choices: (id: string, qi: number, language: Lang) =>
    fetch(`/api/documents/${id}/choices/${qi}?language=${language}`).then((r) =>
      j<{ label: string; transcript: string }[]>(r),
    ),
  consent: (p: {
    document_id: string;
    language: Lang;
    transcript: string;
    attempts: number[];
    passed: boolean;
    audio: Blob | null;
  }) => {
    const fd = new FormData();
    fd.append("document_id", p.document_id);
    fd.append("language", p.language);
    fd.append("transcript", p.transcript);
    fd.append("attempts", JSON.stringify(p.attempts));
    fd.append("passed", String(p.passed));
    if (p.audio) fd.append("audio", p.audio, "consent.webm");
    return fetch("/api/consents", { method: "POST", body: fd }).then((r) => j<{ reference: string }>(r));
  },
  consents: () => fetch("/api/consents").then((r) => j<ConsentRow[]>(r)),
};
