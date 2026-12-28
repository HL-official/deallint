"""Find contract terms that are used but never defined."""
import re

from deallint.findings import Finding
from deallint.text import paragraphs_with_sections, sentence_at
from deallint.words import ALWAYS_CAPITALIZED, OPENING_WORDS, ROLES

QUOTED = re.compile(r"[\u201c\"]([A-Z][^\u201c\u201d\"]*?)[,.]?[\u201d\"]")  # definitions put the term in quotes

WORD = r"[A-Z][A-Za-z]*(?:-[A-Za-z]+)*"
PHRASE = rf"{WORD}(?:\s+(?:of\s+)?{WORD})+"  # two or more capitalized words
# "a Material Adverse Effect" is a term. Names such as "Lantern Robotics" have no such word before them.
# A capital "A" counts only at the start of a sentence, so the "A" in "Series A Preferred Stock" does not.
TERM = re.compile(
    rf"(?:\b(?:a|[Aa]n|[Aa]ny|[Tt]he|[Tt]his|[Tt]hat|[Ss]uch|[Nn]o|[Ee]ach|[Ee]very|[Aa]ll|[Oo]ther)|(?:^|[.?!]\s+)A)"
    rf"\s+({PHRASE})"
)
# One capitalized word is weaker evidence than two, so the clues are stricter: "any Lien", but not "the State",
# and not when another capital or a number follows, as in "a Form D" or "any Rule 501".
SINGLE_TERM = re.compile(r"\b(?:an?|any|no|each|every|such|all)\s+([A-Z][a-z]+)\b(?!-|\s+(?:of\s+)?[A-Z\d])")
NOT_TERMS = ALWAYS_CAPITALIZED.union(*ROLES)  # party words have their own check

# Names that do follow "the" but need no definition.
KNOWN_NAMES = re.compile(
    r"United States|States? of [A-Z]\w+(?: [A-Z]\w+)?|Secretary of State|Internal Revenue (?:Code|Service)|Series [A-Z]|Form [A-Z]"
)


def check_undefined_terms(document):
    """Return a Finding for each sentence that uses a term with no definition."""
    paragraphs = list(paragraphs_with_sections(document))
    defined = find_definitions(text for _, _, text in paragraphs)
    if not defined:
        raise ValueError("No definitions found, so defined terms cannot be checked.")

    title = next((text for _, _, text in paragraphs if text.strip()), "")
    undefined = {}  # singular form -> the words as first written
    for _, _, text in paragraphs:
        for match in TERM.finditer(text):
            phrase = match.group(1)
            is_name = KNOWN_NAMES.fullmatch(phrase) or phrase.lower() == title.strip().lower()
            if not is_name and not _is_defined(phrase, defined):
                undefined.setdefault(_singular(phrase), phrase)
        for match in SINGLE_TERM.finditer(text):
            word = match.group(1)
            if not {word, _singular(word)} & NOT_TERMS and not _is_defined(word, defined):
                undefined.setdefault(_singular(word), word)

    findings = []
    for term, phrase in undefined.items():
        for index, section, text in paragraphs:
            for sentence in _sentences_using(term, text, defined):
                findings.append(Finding(
                    type="undefined_term",
                    section=section,
                    sentence=sentence,
                    found=phrase,
                    message=f"\u201c{phrase}\u201d is used here but never defined.",
                    paragraph=index,
                ))
    return findings


def find_definitions(texts):
    """Return the singular form of every term that appears in quotes."""
    return {_singular(match.group(1)) for text in texts for match in QUOTED.finditer(text)}


def _sentences_using(term, text, defined):
    """Return each sentence that uses the term, even without "a" or "the" in front."""
    sentences = {}  # a dict keeps the order and drops repeats
    single = " " not in term
    for match in re.finditer(rf"{PHRASE}|{WORD}" if single else PHRASE, text):
        words = _singular(match.group())  # may start with another capital, as in "If Key Employee"
        if single and " ".join(w for w in words.split() if w not in OPENING_WORDS) != term:
            continue  # part of a longer name, such as "Tax Lien"
        if f" {words}".endswith(f" {term}") and not _is_defined(words, defined):
            sentences[sentence_at(text, match.start())] = True
    return list(sentences)


def _is_defined(phrase, defined):
    """True if the phrase is made only of defined terms, such as "Company Common Stock"."""
    rest = _singular(phrase)
    for term in sorted(defined, key=len, reverse=True):  # longest first
        rest = re.sub(rf"\b{re.escape(term)}\b", " ", rest)
    return not re.sub(r"\bof\b", "", rest).strip()


def _singular(phrase):
    """Make "Business Days" and "Business Day" compare as equal."""
    words = []
    for word in phrase.split():
        if word.endswith("ies"):
            word = word[:-3] + "y"
        elif word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        words.append(word)
    return " ".join(words)
