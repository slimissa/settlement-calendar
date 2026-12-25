"""The errors of the registry. A wrong type is a TypeError, and a wrong value a ValueError."""


class SettlementCalendarError(Exception):
    """The base of every error below."""


class UnknownCalendar(SettlementCalendarError):
    """The registry has no calendar with this id."""


class OutOfRange(SettlementCalendarError):
    """The date is outside the range of one of the calendars. Nothing is extrapolated."""


class Unpublished(SettlementCalendarError):
    """The authority of one of the calendars has published nothing for this date."""


class NoCutoffData(SettlementCalendarError):
    """The calendar has no cut-off for this moment."""


class UnsupportedFormat(SettlementCalendarError):
    """The file has a major version of the format that this package does not know."""


class InvalidData(SettlementCalendarError):
    """The file does not follow its format."""
