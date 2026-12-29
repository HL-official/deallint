/** The same shape as Finding in deallint/findings.py. */
export interface Finding {
  type: string;
  section: string;
  sentence: string;
  found: string;
  message: string;
  paragraph: number | null;
  fix: string | null;
  sources: { label: string; sentence: string; words: string }[];
  term: string;
}

/** The same shape as TermResult in deallint/comparison.py. */
export interface DealTerm {
  name: string;
  status: "match" | "differs" | "check" | "not_given";
  term_sheet: string | null;
  agreement: string | null;
}

/** What one check found. Only the term sheet check returns terms. */
export interface Result {
  findings: Finding[];
  terms?: DealTerm[];
}

/** Ask for the issues that code finds in the agreement alone. */
export function checkRules(agreement: Blob, signal: AbortSignal) {
  return post("/check/rules", { agreement }, signal);
}

/** Ask for the places where the agreement differs from the term sheet, and how each term compares. */
export function checkTerms(agreement: Blob, termSheet: Blob, signal: AbortSignal) {
  return post("/check/terms", { agreement, term_sheet: termSheet }, signal);
}

async function post(path: string, files: Record<string, Blob>, signal: AbortSignal): Promise<Result> {
  const form = new FormData();
  for (const [name, file] of Object.entries(files)) form.append(name, file, `${name}.docx`);

  const response = await fetch(path, { method: "POST", body: form, signal });
  const reply = await response.json().catch(() => null);
  if (response.ok && reply) return reply;
  // The service explains its own errors. Anything else means it did not answer.
  throw new Error(
    typeof reply?.detail === "string" ? reply.detail : "DealLint’s local service did not answer. Check that it is running.",
  );
}
