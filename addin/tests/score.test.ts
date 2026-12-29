import assert from "node:assert/strict";
import { test } from "node:test";
import type { Issue } from "../src/issues.ts";
import { differentDealReason, isDifferentDeal, scoreTitle, withChanges } from "../src/score.ts";
import type { DealTerm } from "../src/service.ts";

const NAMES = ["company", "investor", "price_per_share", "number_of_shares", "closing_date", "board_seats"];
/** One letter per term: m = match, d = differs, c = check, n = not given. */
function terms(letters: string): DealTerm[] {
  const statuses = { m: "match", d: "differs", c: "check", n: "not_given" } as const;
  return [...letters].map((letter, i) => ({ name: NAMES[i], status: statuses[letter as "m"], term_sheet: "a", agreement: "b" }));
}
const issue = (id: string, term: string) => ({ id, places: [{ term }] }) as Issue;

test("counts only confirmed matches, out of the terms the term sheet gives", () => {
  assert.equal(scoreTitle(terms("mmdmcm")), "4 of 6 deal terms match");
  assert.equal(scoreTitle(terms("mmmmmn")), "All 5 deal terms match");
  assert.equal(scoreTitle(terms("mnnnnn")), "1 of 1 deal term matches");
  assert.equal(scoreTitle(terms("nnnnnn")), "No deal terms found in the term sheet");
});

test("a term matches once all its issues are changed, and not before", () => {
  const issues = [issue("a", "price_per_share"), issue("b", "price_per_share"), issue("c", "")];
  const after = (...changed: string[]) => scoreTitle(withChanges(terms("mmdmmm"), issues, ({ id }) => changed.includes(id)));
  assert.equal(after("a"), "5 of 6 deal terms match");
  assert.equal(after("a", "b"), "All 6 deal terms match");
  assert.equal(after(), "5 of 6 deal terms match"); // after Undo
});

test("warns about another deal, but not about a misspelled company", () => {
  assert.equal(isDifferentDeal(terms("dddddd")), true);
  assert.equal(isDifferentDeal(terms("ddddmm")), true);
  assert.equal(isDifferentDeal(terms("dddmmm")), false); // half still match
  assert.equal(isDifferentDeal(terms("dmmmmm")), false);
  assert.equal(isDifferentDeal(terms("mddddd")), false); // the same company
  assert.equal(isDifferentDeal(terms("cccccc")), false); // a template with blanks
  assert.equal(isDifferentDeal([]), false);
});

test("the warning says how many terms match", () => {
  assert.equal(differentDealReason(terms("dddddn")), "The company names are different, and no deal terms match.");
  assert.equal(differentDealReason(terms("dddddm")), "The company names are different, and only 1 of 6 deal terms matches.");
});
