export type Kind = "report" | "symptoms";
export type Page =
  | "Dashboard"
  | "Report analysis"
  | "Symptom review"
  | "History"
  | "Compare"
  | "Review queue"
  | "Reference library"
  | "Saved"
  | "Settings"
  | "Help";
export type Source = { source: string; text: string; url: string };
export type Note = { source_id: number; quote: string; explanation: string };
export type Answer = {
  indexVersion?: string;
  model?: string;
  linked?: boolean;
  sources: Source[];
  status: string;
  notes: Note[];
};
export type Member = {
  id: number;
  name: string;
  role: "owner" | "reviewer" | "staff";
  organization: string;
};
export type Lab = {
  name: string;
  value: string;
  unit: string;
  range: string;
  line: number;
  evidence: string;
};
export type Entry = Answer & {
  collected?: string;
  labs?: Lab[];
  id?: number;
  creator?: number;
  subject?: string;
  state?: string;
  version?: number;
  events?: { name: string; created: number; action: string; comment: string }[];
  title: string;
  kind: Kind;
  date: number;
  sample: boolean;
};
export type Library = { sources: Source[]; cloud: boolean; model: string };
export const titleOf = (s: Source) =>
  s.url ? s.source.split(" | ")[1] : s.text.split(" – ")[0];
export const url = (name: string) =>
  (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : "") +
  "/api/" +
  name;
let identity = "guest";
export function setIdentity(user: Member | null) {
  identity = user ? String(user.id) : "guest";
}
export async function request<T>(
  name: string,
  body?: FormData | object,
): Promise<T> {
  const headers = new Headers();
  if (!["me", "library", "examples"].includes(name)) headers.set("X-Workspace", identity);
  const json = body && !(body instanceof FormData);
  if (json) headers.set("Content-Type", "application/json");
  const response = await fetch(url(name), {
    headers,
    credentials: "include",
    method: body ? "POST" : "GET",
    body: json ? JSON.stringify(body) : (body as FormData | undefined),
    cache: "no-store",
    signal: AbortSignal.timeout(120000),
  });
  if (!response.ok) {
    const message = (await response.json()).detail;
    if (message === "Account changed. Refresh the workspace.")
      location.reload();
    throw new Error(message || "Service unavailable");
  }
  return response.json();
}
export function samples(base: Entry[]): Entry[] {
  // Fictional workload. Each example contains actual local retrieval results.
  const reports = [2, 1, 3, 2, 4, 2, 3, 1, 2, 4, 3, 5, 3, 5],
    symptoms = [1, 2, 1, 3, 2, 1, 2, 3, 1, 2, 3, 2, 4, 3];
  const now = Date.now(),
    day = 86400000;
  const result: Entry[] = [];
  for (let i = 13; i >= 0; i--) {
    const queue = [0, 1, 2, 3, 4, 6, 5, 8, 7];
    if (i !== 13) queue.push(...queue.splice(0, i % 8));
    let r = reports[i],
      s = symptoms[i],
      n = 0;
    for (const index of queue) {
      const item = base[index];
      if (!item || (item.kind === "report" ? r-- : s--) <= 0) continue;
      result.push({
        ...item,
        sample: true,
        date: now - (13 - i) * day - (12 + 47 * n++) * 60000,
      });
    }
  }
  return result;
}
export function when(time: number) {
  const min = Math.floor((Date.now() - time) / 60000);
  if (min < 1) return "Just now";
  if (min < 60) return min + " min ago";
  if (min < 1440) return Math.floor(min / 60) + " hr ago";
  return new Date(time).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });
}
