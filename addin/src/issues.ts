import type { Finding } from "./service";

/** One row in the list. The same problem in several places is one issue. */
export interface Issue {
  id: string;
  places: Finding[];
}

/** A note tells the reader what was not compared. It is not an issue to review. */
export const isNote = (finding: Finding) => finding.type === "not_compared";

export function groupFindings(findings: Finding[]): Issue[] {
  const issues = new Map<string, Issue>();
  for (const finding of findings) {
    if (isNote(finding)) continue;
    const id = `${finding.type}: ${finding.message}`;
    const issue = issues.get(id);
    if (issue) issue.places.push(finding);
    else issues.set(id, { id, places: [finding] });
  }
  return [...issues.values()];
}

/** Shorten a section name for the narrow column. A long number may break before a bracket: "1.3", "(jj)". */
export function shortSection(section: string): string {
  if (section === "Introduction") return "Intro";
  if (section === "Schedule of Purchasers") return "Sched.";
  return section.replace(/\(/g, "\u200b(") || "–";
}

/** Cut a long quote down to the words that matter and a little text around them. */
export function excerpt(sentence: string, words: string): { before: string; words: string; after: string } {
  const at = words ? sentence.indexOf(words) : -1;
  if (at === -1) return { before: sentence, words: "", after: "" };
  let before = sentence.slice(0, at);
  let after = sentence.slice(at + words.length);
  if (before.length > 90) before = `… ${before.slice(-80).replace(/^\S*\s+/, "")}`;
  if (after.length > 40) after = `${after.slice(0, 30).replace(/\s+\S*$/, "")} …`;
  return { before, words, after };
}
