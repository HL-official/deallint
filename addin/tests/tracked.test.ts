import assert from "node:assert/strict";
import { test } from "node:test";
import type { Finding } from "../src/service.ts";
import { alreadyBack, ownChanges } from "../src/tracked.ts";

const deleted = (text: string) => ({ type: "Deleted", text });
const added = (text: string) => ({ type: "Added", text });

test("finds DealLint's change among other people's", () => {
  const tracked = [added("promptly"), deleted("$1.25"), added("$1.20"), deleted("cash"), { type: "Formatted", text: "$1.20" }];
  assert.deepEqual(ownChanges(tracked, "$1.25", "$1.20", 1), [1, 2]);
});

test("finds two changes in one paragraph", () => {
  const pair = [deleted("Investor"), added("Purchaser")];
  assert.deepEqual(ownChanges([...pair, ...pair], "Investor", "Purchaser", 2), [0, 1, 2, 3]);
});

test("does not guess when a change is missing, edited or repeated", () => {
  assert.equal(ownChanges([], "$1.25", "$1.20", 1), null);
  assert.equal(ownChanges([deleted("$1.25")], "$1.25", "$1.20", 1), null);
  assert.equal(ownChanges([deleted("$1.25"), added("$1.205")], "$1.25", "$1.20", 1), null);
  assert.equal(ownChanges([deleted("$1.25"), added("$1.20"), added("$1.20")], "$1.25", "$1.20", 1), null);
});

test("knows when the change was already rejected in Word", () => {
  const findings = [{ sentence: "It is $1.25.", found: "$1.25", fix: "$1.20" } as Finding];
  assert.equal(alreadyBack([deleted("cash")], "It is $1.25. Pay it.", findings), true);
  assert.equal(alreadyBack([deleted("$1.25"), added("$1.20")], "It is $1.25.", findings), false);
  assert.equal(alreadyBack([], "It is $1.20.", findings), false); // the change was accepted
});
