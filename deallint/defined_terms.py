"""Find contract terms that are used but never defined."""
import re

from deallint.findings import Finding
from deallint.revisions import accepted_text
from deallint.text import paragraphs_with_sections, sentence_at
from deallint.words import ALWAYS_CAPITALIZED, OPENING_WORDS, ROLES

QUOTED = re.compile(r"[\u201c\"]\s*([A-Z][^\u201c\u201d\"]*?)[,.]?\s*[\u201d\"]")  # definitions put the term in quotes

WORD = r"[A-Z][A-Za-z]*(?:-[A-Za-z0-9]+)*(?:(?<=s)['\u2019](?=\s+[A-Z]))?"  # also "Investors'" in "Investors' Rights Agreement"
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
    r"(?:United States|States? of [A-Z]|District of [A-Z]|City of [A-Z]|European Union|United Kingdom|United Nations|(?:Northern|Southern|Eastern|Western) District|Secretary of State|Internal Revenue (?:Code|Service)).*"
    r"|(?:Commonwealth|State Bar) of [A-Z].*|[A-Z]\w+ Secretary of State|.*\bAmended"  # "Second Amended and Restated Articles"
    r"|Series [A-Z](?:-\d+)?|Form [A-Z](?:-\w+)?|Article \w+|British Columbia|Board of Directors|(?:Chief|Vice|Executive|General|Assistant)(?: [A-Z]\w+)* (?:Officer|President|Counsel|Secretary)"
)
# Laws and public bodies need no definition: "Resource Conservation and Recovery Act".
PUBLIC_NAME = re.compile(
    r"\b(?:Act|Code|Law|Regulations?|Commission|Administration|Agency|Bureau|Court|Department|Treasury|"
    r"Association|Standards Board|Exchange|Nasdaq|NYSE|Initiative|Convention|Treaty|Office of|List of|Rules of|"
    r"Public License|Bulletin Board|Board of Governors|Trademark Office|Accounting Principles)\b"
)
# A name that goes on after "and", "in" or a comma. "and the" starts a new name, so it stops there.
LONG_NAME = re.compile(rf"{WORD}(?:(?:,?\s+(?:and|of|in|for|on)|,)?\s+{WORD})*")
# What follows shows that the name is explained: "Voting Agreement attached as Exhibit C", "Lease (the "Lease")", "Report on Form 8-K",
# "Deemed Liquidation Event (as defined in the Certificate)".
EXPLAINED = re.compile(
    r"(?:\s+of\s+\d{4})?(?:,?\s+as\s+amended)?,?\s*\((?:(?:the|this|each|an?)\s+)?[\u201c\"]"
    r"|,?\s+(?:(?:is|are)\s+)?(?:attached|in\s+(?:substantially\s+)?the\s+form)\b"
    r"|,?\s+(?:Inc|LLC|L\.L\.C|L\.?P|Ltd|Corp)\b"  # a company's name
    r"|,?\s+(?:dated|on\s+(?:[A-Z]+\s+)?Form)\b"
    r"|,?\s*\(?\s*as\s+(?:such\s+terms?\s+(?:is|are)\s+)?defined\s+(?:in|by|under|therein)\b"
)
# "Founder (as defined therein)" or "Competitor or FOIA Party (as such terms are defined in the Investors' Rights Agreement)"
DEFINED_ELSEWHERE = re.compile(
    rf"(?:\s+(?:or|and)\s+{WORD}(?:\s+{WORD})*)?,?\s*\(\s*as\s+(?:such\s+terms?\s+(?:is|are)\s+)?defined\s+(?:in|by|under|therein)\b"
)
# "Exhibit A - Schedule of Purchasers". The name can also be on the next line.
ATTACHED = re.compile(r"\s*(?:EXHIBIT|SCHEDULE|ANNEX|APPENDIX)\s+[A-Z\d][\w-]{0,3}\b[\s:.\u2013\u2014-]*(.{0,100})$", re.IGNORECASE)
FORM_OF = re.compile(r"(?:the\s+)?form\s+of\s+(?:the\s+)?", re.IGNORECASE)
COMPANY = re.compile(r",?\s+(?:Inc|LLC|L\.L\.C|L\.?P|Ltd|Corp)\b")
# The name of the agreement itself: "This Stock Purchase Agreement (this "Agreement")".
OWN_NAME = re.compile(r"(.{0,200})\((?:this|the)\s+[\u201c\"]\s*Agreement", re.IGNORECASE | re.DOTALL)
# "3.6 No Public Market." is a heading: every main word has a capital.
HEADING = re.compile(rf"\s*(?:(?:Section\s+)?[\d.]*\d\.?|\([a-z]+\))?\s*{WORD}(?:[,;]?\s+(?:{WORD}|and|or|of|the|for|to|in|on|at|from|with|by|as|a|an))*\s*(?:[.:]|$)")


def check_undefined_terms(document):
    """Return a Finding for each sentence that uses a term with no definition."""
    paragraphs = list(paragraphs_with_sections(document))
    defined = find_definitions(text for _, _, text in paragraphs)
    if not defined:
        raise ValueError("No definitions found, so defined terms cannot be checked.")

    titles = [next((text for _, _, text in paragraphs if text.strip()), "")]
    titles += [match.group(1) for _, _, text in paragraphs for match in OWN_NAME.finditer(text)]
    titles = [" ".join(title.split()) for title in titles]  # Word can put a non-breaking space in a name
    explained = _explained_names(paragraphs) | _attached_names(document)
    undefined = {}  # singular form -> the words as first written
    for _, _, text in paragraphs:
        body = _after_heading(text)
        for match in TERM.finditer(text, body):
            phrase = match.group(1)
            if _is_name(text, match.start(1), phrase, titles, defined) or _singular(phrase).lower() in explained:
                continue
            if not _is_defined(phrase, defined):
                undefined.setdefault(_singular(phrase), phrase)
        for match in SINGLE_TERM.finditer(text, body):
            word = match.group(1)
            if _singular(word).lower() in explained:
                continue
            if not {word, _singular(word)} & NOT_TERMS and not _is_defined(word, defined):
                undefined.setdefault(_singular(word), word)

    findings = []
    for term, phrase in undefined.items():
        for index, section, text in paragraphs:
            for sentence in _sentences_using(term, text, defined, titles):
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


def _after_heading(text):
    """Return where the text starts after a heading, or 0 if it has none."""
    match = HEADING.match(text[:120])
    # Without a full stop, a long line may only be cut off.
    return match.end() if match and (len(text) <= 120 or match.group().rstrip()[-1] in ".:") else 0


def _is_name(text, start, phrase, titles, defined):
    """True for laws, public bodies, job titles, related documents that are defined, and the agreement's own name."""
    phrase = " ".join(phrase.split())
    if KNOWN_NAMES.fullmatch(phrase) or phrase.isupper():
        return True
    if phrase.endswith("Agreement") and any(phrase.lower() in title.lower() for title in titles):
        return True
    whole = LONG_NAME.match(text, start).group()
    if len(whole) > len(phrase) and _is_cut_off(text, start, whole):
        return True
    return bool(PUBLIC_NAME.search(whole)) or _is_defined(whole, defined)


def _is_cut_off(text, start, whole):
    """True for "Judicial Arbitration" in "Judicial Arbitration and Mediation Services, Inc.",
    and for part of the name of a usual document: "a Proprietary Information and Inventions Agreement"."""
    if COMPANY.search(whole) or COMPANY.match(text, start + len(whole)):
        return True
    return whole.endswith("Agreement") and bool(re.search(r"\ban?\s+$", text[:start]))


def _explained_names(paragraphs):
    """Return the names that the agreement explains where it uses them, without the usual definition."""
    return {
        _singular(match.group()).lower()
        for _, _, text in paragraphs
        for match in re.finditer(rf"{PHRASE}|{WORD}", text)
        if (EXPLAINED if len(match.group().split()) > 1 else DEFINED_ELSEWHERE).match(text, match.end())
    }


def _attached_names(document):
    """Return the names of the exhibits. A document that is attached needs no definition."""
    lines = [text for paragraph in document.paragraphs if (text := accepted_text(paragraph).strip())]
    names = set()
    for line, following in zip(lines, [*lines[1:], ""]):
        match = ATTACHED.match(line)
        if match:
            name = match.group(1) or following
            if len(name.split()) > 1:
                names.add(_singular(FORM_OF.sub("", name).lower()))
    return names


def _sentences_using(term, text, defined, titles):
    """Return each sentence that uses the term, even without "a" or "the" in front."""
    sentences = {}  # a dict keeps the order and drops repeats
    single = " " not in term
    body = _after_heading(text)
    for match in re.compile(rf"{PHRASE}|{WORD}" if single else PHRASE).finditer(text, body):
        if not single and _is_name(text, match.start(), match.group(), titles, defined):
            continue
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
    return not re.sub(r"\b(?:of|and)\b|,", "", rest).strip()


def _singular(phrase):
    """Make "Business Days" and "Business Day" compare as equal."""
    words = []
    for word in re.sub(r"['\u2019](?=\s|$)", "", phrase).split():
        if word.endswith("ies"):
            word = word[:-3] + "y"
        elif word.endswith(("sses", "xes", "ches", "shes")):
            word = word[:-2]
        elif word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        words.append(word)
    return " ".join(words)
