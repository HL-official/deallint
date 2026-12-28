import { locate } from "./jump";
import type { Finding } from "./service";
import { alreadyBack, ownChanges } from "./tracked";

/**
 * Reject the tracked changes that DealLint made for these findings, and no others.
 * Returns false, without rejecting anything, if it is not clear which changes those are.
 */
export async function undoChange(findings: Finding[]): Promise<boolean> {
  return Word.run(async (context) => {
    const places = await locate(context, findings);
    const { found, fix } = findings[0]; // the same for every place of one issue

    // One paragraph can hold two of the places, so look at each paragraph once.
    const paragraphs = new Map<number, { paragraph: Word.Paragraph; findings: Finding[] }>();
    for (const [position, place] of places.entries()) {
      if (!place || !fix) return false;
      const entry = paragraphs.get(place.index) ?? { paragraph: place.paragraph, findings: [] };
      entry.findings.push(findings[position]);
      paragraphs.set(place.index, entry);
    }

    const lists = [...paragraphs.values()].map((entry) => {
      const changes = entry.paragraph.getTrackedChanges();
      changes.load("items/type,items/text");
      return { ...entry, changes };
    });
    await context.sync();

    // Find every change before rejecting any of them.
    const own: Word.TrackedChange[] = [];
    for (const { changes, paragraph, findings } of lists) {
      if (alreadyBack(changes.items, paragraph.text, findings)) continue; // rejected in Word itself
      const positions = ownChanges(changes.items, found, fix!, findings.length);
      if (!positions) return false;
      own.push(...positions.map((position) => changes.items[position]));
    }
    own.reverse().forEach((change) => change.reject()); // last first, so the others keep their place
    await context.sync();
    return true;
  });
}
