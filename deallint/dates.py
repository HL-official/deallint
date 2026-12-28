"""Read dates that are written with the name of the month."""
import re
from datetime import datetime

MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
DATE = re.compile(  # "March 31, 2027", "31 March 2027" or "the 31st day of March, 2027"
    rf"\b(?:(?P<month>{MONTH})\s+(?P<day>\d{{1,2}})(?:st|nd|rd|th)?,?"
    rf"|(?P<day_first>\d{{1,2}})(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?(?P<month_second>{MONTH}),?)\s+(?P<year>\d{{4}})\b"
)


def read_dates(text):
    dates = []
    for match in DATE.finditer(text):
        month, day = match["month"] or match["month_second"], match["day"] or match["day_first"]
        try:
            dates.append(datetime.strptime(f"{month} {day} {match['year']}", "%B %d %Y").date())
        except ValueError:  # there is no February 30
            continue
    return dates
