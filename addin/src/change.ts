import { locate } from "./jump";
import type { Finding } from "./service";

/** "unsure" and "untracked" mean that nothing was changed. */
export type ChangeResult = "changed" | "unsure" | "untracked";

/** Replace the wrong words with the fix, as tracked changes, but only if every place is certain. */
export async function makeChange(findings: Finding[]): Promise<ChangeResult> {
  return Word.run(async (context) => {
    // Find every place before touching any of them.
    const places = await locate(context, findings);
    const ranges: Word.Range[] = [];
    for (const place of places) {
      // Words that appear twice in the sentence may be part of a name, such as "Investor Rights Agreement".
      if (!place?.words || !place.onlyMatch) return "unsure";
      ranges.push(place.words);
    }
    if (findings.some((finding) => !finding.fix)) return "unsure";

    const { document } = context;
    document.load("changeTrackingMode");
    await context.sync();
    const before = document.changeTrackingMode;
    try {
      if (before === "Off") {
        document.changeTrackingMode = "TrackAll";
        document.load("changeTrackingMode");
        await context.sync();
        // For example, a protected document. Never edit without a tracked change.
        if ((document.changeTrackingMode as string) === "Off") return "untracked";
      }
      ranges.forEach((range, index) => range.insertText(findings[index].fix!, "Replace"));
      await context.sync();
      return "changed";
    } finally {
      if (before === "Off") {
        document.changeTrackingMode = before; // leave Word's setting as we found it
        await context.sync();
      }
    }
  });
}
