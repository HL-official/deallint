"""Score DealLint's findings against an answer key."""
from dataclasses import dataclass


@dataclass
class Score:
    found: list         # planted errors that were found in every place
    missed: list        # planted errors that were not
    false_alarms: list  # findings that match no planted error


def score(findings, errors):
    """Compare the findings for one agreement with the errors planted in it."""
    reported = {(f.type, f.section, f.sentence) for f in findings}
    found, missed, planted = [], [], set()
    for error in errors:
        places = {(error["type"], place["section"], place["sentence"]) for place in error["locations"]}
        planted |= places
        # One mistake counts once, and only if every place is found.
        (found if places <= reported else missed).append(error)
    false_alarms = [f for f in findings if (f.type, f.section, f.sentence) not in planted]
    return Score(found, missed, false_alarms)
