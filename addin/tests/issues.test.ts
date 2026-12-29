import assert from "node:assert/strict";
import { test } from "node:test";
import { excerpt, groupFindings, shortSection } from "../src/issues.ts";
import { asChanged, findParagraph, findWords } from "../src/jump.ts";
import type { Finding } from "../src/service.ts";

function finding(changes: Partial<Finding>): Finding {
  return { type: "t", section: "1", sentence: "", found: "", message: "m", paragraph: null, fix: null, sources: [], term: "", ...changes };
}
const outside = (text: string) => ({ text, inTable: false });
const inTable = (text: string) => ({ text, inTable: true });

test("the same problem in two places is one issue", () => {
  const issues = groupFindings([finding({ section: "4.3" }), finding({ message: "other" }), finding({ section: "6.3" })]);
  assert.deepEqual(issues.map((issue) => issue.places.map((place) => place.section)), [["4.3", "6.3"], ["1"]]);
});

test("a note about what was not compared is not an issue", () => {
  assert.deepEqual(groupFindings([finding({ type: "not_compared" })]), []);
});

test("uses the service's position, which leaves out table text", () => {
  const paragraphs = [outside("Intro"), inTable("It pays."), outside("It pays."), outside("It pays.")];
  assert.equal(findParagraph(paragraphs, finding({ sentence: "It pays.", paragraph: 2 })), 3);
});

test("follows a paragraph that has moved, but never guesses", () => {
  const target = finding({ sentence: "It pays.", paragraph: 0 });
  assert.equal(findParagraph([outside("New"), outside("It pays.")], target), 1);
  assert.equal(findParagraph([outside("New"), outside("It pays."), outside("It pays.")], target), -1);
  assert.equal(findParagraph([outside("It paid.")], target), -1);
});

test("treats Word's special spaces as ordinary ones", () => {
  assert.equal(findParagraph([outside("It\u00a0pays\u000bnow.")], finding({ sentence: "It pays\nnow.", paragraph: 0 })), 0);
});

test("picks the words in the right sentence", () => {
  const text = "The Investor pays. The Investor signs.";
  assert.deepEqual(findWords(text, finding({ sentence: "The Investor signs.", found: "Investor" })), { which: 1, count: 2, onlyMatch: true });
});

test("notices when the words appear twice in the sentence", () => {
  const sentence = "The Investor signs the Investor Rights Agreement.";
  assert.deepEqual(findWords(sentence, finding({ sentence, found: "Investor" })), { which: 0, count: 2, onlyMatch: false });
});

test("does not match part of a longer amount", () => {
  const sentence = "It pays $1.25, then $1.2 per share.";
  assert.deepEqual(findWords(sentence, finding({ sentence, found: "$1.2" })), { which: 1, count: 2, onlyMatch: true });
  assert.equal(findWords("Two directors.", finding({ sentence: "Two directors.", found: "2" })), null);
});

test("section names fit the narrow column", () => {
  assert.deepEqual(["2.3", "Introduction", "Schedule of Purchasers", ""].map(shortSection), ["2.3", "Intro", "Sched.", "–"]);
  assert.equal(shortSection("1.3(jj)"), "1.3\u200b(jj)");
});

test("shortens long quotes around the words that matter", () => {
  const quote = excerpt(`${"word ".repeat(30)}before April 30, 2027 ${"after ".repeat(20)}`, "April 30, 2027");
  assert.ok(quote.before.startsWith("… ") && quote.before.endsWith("before ") && quote.before.length < 90);
  assert.ok(quote.after.endsWith(" …") && quote.after.length < 40);
  assert.deepEqual(excerpt("Price: $1.20", "$1.20"), { before: "Price: ", words: "$1.20", after: "" });
});

test("knows how a sentence reads once its fix is made", () => {
  const changed = asChanged(finding({ sentence: "It pays $1.25, not $1.2.", found: "$1.2", fix: "$1.30" }));
  assert.equal(changed.sentence, "It pays $1.25, not $1.30.");
  assert.equal(changed.found, "$1.30");
});
