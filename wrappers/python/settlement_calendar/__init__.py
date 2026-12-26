"""Ask settlement-calendar whether money and securities can move on a day, and how well it is known.

    import settlement_calendar

    registry = settlement_calendar.load()
    answer = registry.is_business_day(["EUTA", "NYFD"], "2027-03-26")
    if answer:
        print("both are open")
    print(answer.evidence, answer.doubtful)

load() reads the copy of the data in this package. There is no global state, no network and no
clock. What each answer means is in docs/query_semantics.md of the registry:
https://github.com/slimissa/settlement-calendar
"""

from ._answers import Answer, Calendar, Cause, DayCount, MemberAnswer, Source, Verification
from ._errors import (
    InvalidData,
    NoCutoffData,
    OutOfRange,
    SettlementCalendarError,
    UnknownCalendar,
    Unpublished,
    UnsupportedFormat,
)
from ._registry import Registry, load

__all__ = [
    "Answer",
    "Calendar",
    "Cause",
    "DayCount",
    "InvalidData",
    "MemberAnswer",
    "NoCutoffData",
    "OutOfRange",
    "Registry",
    "SettlementCalendarError",
    "Source",
    "UnknownCalendar",
    "Unpublished",
    "UnsupportedFormat",
    "Verification",
    "load",
]

# Errors and answers are shown under the name that a program imports, not under that of a private file.
for _name in __all__:
    globals()[_name].__module__ = __name__
del _name
