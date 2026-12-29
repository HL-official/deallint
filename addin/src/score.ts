import type { Issue } from "./issues";
import type { DealTerm } from "./service";

const LABELS: Record<string, string> = {
  company: "Company",
  investor: "Investor",
  price_per_share: "Price per share",
  number_of_shares: "Shares",
  closing_date: "Closing date",
  board_seats: "Board seats",
};
export const termLabel = (term: DealTerm) => LABELS[term.name] ?? term.name;

/** The terms as they stand now: one counts as a match once all its issues have been changed. */
export function withChanges(terms: DealTerm[], issues: Issue[], isChanged: (issue: Issue) => boolean): DealTerm[] {
  return terms.map((term) => {
    const about = issues.filter((issue) => issue.places[0].term === term.name);
    return about.length > 0 && about.every(isChanged) ? { ...term, status: "match" } : term;
  });
}

/** Only terms that the term sheet gives are counted. */
export const counted = (terms: DealTerm[]) => terms.filter((term) => term.status !== "not_given");

const matching = (terms: DealTerm[]) => terms.filter((term) => term.status === "match").length;

export function scoreTitle(terms: DealTerm[]): string {
  const total = counted(terms).length;
  if (total === 0) return "No deal terms found in the term sheet";
  const matches = matching(terms);
  if (matches === total && total > 1) return `All ${total} deal terms match`;
  return `${matches} of ${total} deal ${total === 1 ? "term matches" : "terms match"}`;
}

/** The term sheet is probably for another deal. A misspelled company name alone is not enough. */
export function isDifferentDeal(terms: DealTerm[]): boolean {
  const company = terms.find((term) => term.name === "company");
  return company?.status === "differs" && matching(terms) * 2 < counted(terms).length;
}

export function differentDealReason(terms: DealTerm[]): string {
  const matches = matching(terms);
  const rest = matches === 0 ? "no deal terms match" : `only ${matches} of ${counted(terms).length} deal terms ${matches === 1 ? "matches" : "match"}`;
  return `The company names are different, and ${rest}.`;
}
