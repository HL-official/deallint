import type { Finding } from "./service";

/** The parts of Word's TrackedChange that we compare. */
interface Tracked {
  type: string; // "Added", "Deleted" or "Formatted"
  text: string;
}

/**
 * Return the positions of DealLint's own changes in a paragraph: `count` deletions of the
 * wrong words and `count` additions of the fix. Returns null if it is not clear which they are.
 */
export function ownChanges(tracked: Tracked[], found: string, fix: string, count: number): number[] | null {
  const positions = (type: string, text: string) =>
    tracked.flatMap((change, index) => (change.type === type && change.text === text ? [index] : []));
  const deleted = positions("Deleted", found);
  const added = positions("Added", fix);
  return deleted.length === count && added.length === count ? [...deleted, ...added].sort((a, b) => a - b) : null;
}

/** True if the original sentences are back and no trace of DealLint's change is left. */
export function alreadyBack(tracked: Tracked[], text: string, findings: Finding[]): boolean {
  return findings.every(
    ({ sentence, found, fix }) =>
      text.includes(sentence) &&
      !tracked.some(
        (change) => (change.type === "Deleted" && change.text === found) || (change.type === "Added" && change.text === fix),
      ),
  );
}
