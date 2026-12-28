import type { Finding } from "./service";

export interface Paragraph {
  text: string;
  inTable: boolean;
}

/** Select the words a finding is about. Returns false if they are no longer in the agreement. */
export async function jumpTo(finding: Finding): Promise<boolean> {
  return Word.run(async (context) => {
    const [place] = await locate(context, [finding]);
    if (!place) return false;
    (place.words ?? place.paragraph).select(); // the whole paragraph if there are no exact words to point at
    await context.sync();
    return true;
  });
}

export interface Place {
  index: number; // the paragraph's position in the document
  paragraph: Word.Paragraph;
  words: Word.Range | null; // the exact words, if they can be found
  onlyMatch: boolean; // true if the words appear once in the finding's sentence
}

/** Find where each finding is in the open agreement. A finding that cannot be placed gives null. */
export async function locate(context: Word.RequestContext, findings: Finding[]): Promise<(Place | null)[]> {
  const { paragraphs } = context.document.body;
  paragraphs.load("items/text,items/tableNestingLevel");
  await context.sync(); // Word only fills in what we asked for when we sync
  const inTable = paragraphs.items.map((item) => item.tableNestingLevel > 0);
  let texts = paragraphs.items.map((item) => item.text);
  const find = (finding: Finding) => findParagraph(texts.map((text, i) => ({ text, inTable: inTable[i] })), finding);

  if (findings.some((finding) => find(finding) === -1)) {
    // A tracked change alters the text, so also look at each paragraph as it was before.
    const originals = paragraphs.items.map((item) => item.getReviewedText("Original"));
    await context.sync();
    const changed = findings.filter((finding) => find(finding) === -1);
    texts = texts.map((text, i) =>
      changed.some((finding) => plain(originals[i].value).includes(plain(finding.sentence))) ? originals[i].value : text,
    );
  }

  const places = findings.map((finding) => {
    const index = find(finding);
    if (index === -1) return null;
    const paragraph = paragraphs.items[index];
    const spot = findWords(texts[index], finding);
    // ^ is a code in Word's search, so it has to be doubled.
    const matches = spot && paragraph.search(finding.found.replaceAll("^", "^^"), { matchCase: true });
    matches?.load("items/text");
    return { index, paragraph, spot, matches };
  });
  await context.sync();

  return places.map((place) => {
    if (!place) return null;
    const { index, paragraph, spot, matches } = place;
    const words = spot && matches?.items.length === spot.count ? matches.items[spot.which] : null;
    return { index, paragraph, words, onlyMatch: spot?.onlyMatch ?? false };
  });
}

/** Return the position of the finding's paragraph, or -1 if we cannot be sure which one it is. */
export function findParagraph(paragraphs: Paragraph[], finding: Finding): number {
  const sentence = plain(finding.sentence);
  if (!sentence) return -1;
  const matches = paragraphs.flatMap(({ text }, index) => (plain(text).includes(sentence) ? [index] : []));

  // The service does not count paragraphs inside tables, but Word does.
  if (finding.paragraph !== null) {
    const outsideTables = paragraphs.flatMap(({ inTable }, index) => (inTable ? [] : [index]));
    const expected = outsideTables[finding.paragraph];
    if (matches.includes(expected)) return expected;
  }
  // Paragraphs were added or removed since the check. Only one place can be right.
  return matches.length === 1 ? matches[0] : -1;
}

interface Spot {
  which: number; // the position of the right match among all matches in the paragraph
  count: number;
  onlyMatch: boolean;
}

/** Return which of the matches in this paragraph is the one in the finding's sentence. */
export function findWords(text: string, finding: Finding): Spot | null {
  if (!finding.found) return null;
  const words = plain(finding.found);
  // The same rule as find_exact in findings.py: "$1.2" must not match inside "$1.25".
  const exact = new RegExp(`(?<![\\w.,])${words.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?!\\w|[.,]\\d)`, "g");
  const inSentence = [...plain(finding.sentence).matchAll(exact)].map((match) => match.index);
  const sentenceStart = plain(text).indexOf(plain(finding.sentence));
  if (inSentence.length === 0 || sentenceStart === -1) return null;

  const starts: number[] = [];
  for (let at = plain(text).indexOf(words); at !== -1; at = plain(text).indexOf(words, at + words.length)) starts.push(at);
  const which = starts.indexOf(sentenceStart + inSentence[0]);
  return which === -1 ? null : { which, count: starts.length, onlyMatch: inSentence.length === 1 };
}

/** Treat every kind of space the same, without changing any positions. */
function plain(text: string) {
  return text.replace(/\s/g, " ");
}
