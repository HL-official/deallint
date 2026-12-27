"""Check that numbers written in words match the figures in brackets after them."""
import re
from decimal import Decimal

from deallint.findings import Finding
from deallint.text import paragraphs_with_sections, sentence_at

ONES = {word: value for value, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split()
)}
TENS = {word: value * 10 for value, word in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2
)}
SCALES = {"thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000}

_word = "|".join(sorted([*ONES, *TENS, *SCALES, "hundred"], key=len, reverse=True))
_unit = r"percent|per\s+cent|dollars|days|months|years|shares"
_number = rf"(?:{_word})(?:[\s-]+(?:and\s+)?(?:{_word}))*"
NUMBER_WORDS = re.compile(rf"\b{_number}\b", re.IGNORECASE)  # "thirty", "twenty-five", "one hundred and twenty"
WORDS_AND_FIGURES = re.compile(
    # The words: "thirty percent", "twelve million and 50/100 dollars"
    rf"(?<!point )\b(?P<words>{_number})"
    rf"(?:\s+and\s+(?P<cents>\d\d)/100)?(?:\s+(?:{_unit}))?"
    # The figures: "(30)", "(25%)", "($12,000,000)", "(45 days)"
    rf"\s*\(\$?(?P<figures>\d[\d,]*(?:\.\d+)?)\s*(?:%|{_unit})?\)",
    re.IGNORECASE,
)


def check_number_words(document):
    """Return a Finding for each number whose words and figures disagree."""
    findings = []
    for index, section, text in paragraphs_with_sections(document):
        for found, message, position in find_mismatches(text):
            findings.append(Finding(
                type="number_words_mismatch",
                section=section,
                sentence=sentence_at(text, position),
                found=found,
                message=message,
                paragraph=index,
            ))
    return findings


def find_mismatches(text):
    """Return (words found, message, position) for each pair that disagrees."""
    mismatches = []
    for match in WORDS_AND_FIGURES.finditer(text):
        number = words_to_number(match.group("words"))
        if number is None:
            continue
        number += Decimal(match.group("cents") or 0) / 100
        figures = match.group("figures")
        if number != Decimal(figures.replace(",", "")):
            message = (
                f"The words say \u201c{match.group('words')}\u201d but the figures say {figures}. "
                "Check which one is right."
            )
            mismatches.append((match.group(), message, match.start()))
    return mismatches


def words_to_number(words):
    """Turn "one hundred twenty" into 120. Return None if it is not one proper number."""
    total = 0            # finished groups, such as the thousands
    group = 0            # the group being built, up to 999
    last_scale = None    # scales must get smaller: million, then thousand
    can_add = 1_000      # the next word must be smaller than this
    for word in re.split(r"[\s-]+", words.lower()):
        if word == "and":
            if group % 100 or not (group or total):  # "and" follows hundred, thousand or million
                return None
        elif word in ONES or word in TENS:
            value = ONES.get(word, TENS.get(word))
            if value >= can_add:
                return None
            group += value
            can_add = 10 if word in TENS else 0
        elif word == "hundred":
            if group >= 100:
                return None
            group = (group or 1) * 100
            can_add = 100
        else:
            scale = SCALES[word]
            if last_scale and scale >= last_scale:
                return None
            total += (group or 1) * scale
            group, last_scale, can_add = 0, scale, 1_000
    return total + group
