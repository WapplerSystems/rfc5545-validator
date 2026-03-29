"""Comprehensive tests for the RFC 5545 validator."""

import pytest
from rfc5545_validator import validate_ical, ValidationResult
from rfc5545_validator.models import Severity
from rfc5545_validator.value_types import (
    validate_date, validate_datetime, validate_duration,
    validate_boolean, validate_integer, validate_float,
    validate_utc_offset, validate_period, validate_geo, validate_text,
    validate_uri, validate_recur,
)
from rfc5545_validator.rrule import validate_rrule
from rfc5545_validator.content_line import unfold_lines, parse_content_line


def has_error(result: ValidationResult, text: str) -> bool:
    return any(text.lower() in str(i).lower() for i in result.errors)


def has_warning(result: ValidationResult, text: str) -> bool:
    return any(text.lower() in str(i).lower() for i in result.warnings)


# ===================================================================
# §3.3 Value Type Validation
# ===================================================================

def test_date_valid():
    assert validate_date("20240115") is None
    assert validate_date("20240229") is None  # leap year


def test_date_invalid():
    assert validate_date("20230229") is not None  # not a leap year
    assert validate_date("20241301") is not None  # month 13
    assert validate_date("2024011") is not None   # too short
    assert validate_date("not-a-date") is not None


def test_datetime_valid():
    assert validate_datetime("20240115T120000") is None
    assert validate_datetime("20240115T120000Z") is None


def test_datetime_invalid():
    assert validate_datetime("20240115T250000") is not None  # hour 25
    assert validate_datetime("20240115120000") is not None   # missing T


def test_duration_valid():
    assert validate_duration("P1D") is None
    assert validate_duration("PT1H30M") is None
    assert validate_duration("P2W") is None
    assert validate_duration("-P1DT2H") is None


def test_duration_invalid():
    assert validate_duration("P") is not None
    assert validate_duration("PT") is not None
    assert validate_duration("1D") is not None


def test_boolean():
    assert validate_boolean("TRUE") is None
    assert validate_boolean("FALSE") is None
    assert validate_boolean("true") is not None


def test_integer():
    assert validate_integer("42") is None
    assert validate_integer("-7") is None
    assert validate_integer("3.14") is not None


def test_float():
    assert validate_float("3.14") is None
    assert validate_float("-1.0") is None
    assert validate_float("abc") is not None


def test_utc_offset():
    assert validate_utc_offset("+0100") is None
    assert validate_utc_offset("-0530") is None
    assert validate_utc_offset("0100") is not None


def test_period():
    assert validate_period("20240101T000000Z/20240102T000000Z") is None
    assert validate_period("20240101T000000Z/P1D") is None
    assert validate_period("20240101T000000Z") is not None


def test_geo():
    assert validate_geo("48.85;2.35") is None
    assert validate_geo("48.85") is not None


def test_text_escaping():
    assert validate_text("Hello\\nWorld\\, test\\;end") is None
    assert validate_text("bad\\x") is not None


def test_uri():
    assert validate_uri("mailto:test@example.com") is None
    assert validate_uri("https://example.com") is None
    assert validate_uri("example.com") is not None


def test_recur():
    assert validate_recur("FREQ=DAILY;COUNT=10") is None
    assert validate_recur("COUNT=10") is not None


# ===================================================================
# §3.3.10 RRULE Validation
# ===================================================================

def test_rrule_valid():
    assert len(validate_rrule("FREQ=DAILY;COUNT=10")) == 0
    assert len(validate_rrule("FREQ=WEEKLY;BYDAY=MO,WE,FR")) == 0
    assert len(validate_rrule("FREQ=MONTHLY;BYDAY=+2TU")) == 0
    assert len(validate_rrule("FREQ=YEARLY;BYMONTH=1;BYDAY=MO")) == 0


def test_rrule_count_until_mutual_exclusion():
    assert len(validate_rrule("FREQ=DAILY;COUNT=5;UNTIL=20240101")) > 0


def test_rrule_invalid_freq():
    assert len(validate_rrule("FREQ=BIWEEKLY")) > 0


def test_rrule_byday_ordinal_in_daily():
    assert len(validate_rrule("FREQ=DAILY;BYDAY=+1MO")) > 0


def test_rrule_byweekno_not_yearly():
    assert len(validate_rrule("FREQ=MONTHLY;BYWEEKNO=1")) > 0


def test_rrule_bysetpos_needs_byrule():
    assert len(validate_rrule("FREQ=DAILY;BYSETPOS=1")) > 0


def test_rrule_bysecond_range():
    assert len(validate_rrule("FREQ=DAILY;BYSECOND=61")) > 0


def test_rrule_bymonthday_zero():
    assert len(validate_rrule("FREQ=MONTHLY;BYMONTHDAY=0")) > 0


def test_rrule_until_utc_required():
    assert len(validate_rrule("FREQ=DAILY;UNTIL=20240101T120000", dtstart_is_date=False)) > 0


# ===================================================================
# §3.1 Content Line Parsing
# ===================================================================

def test_unfolding():
    lines = unfold_lines("DESCRIPTION:This is a\r\n  long description\r\n  that is folded\r\n")
    assert len(lines) == 1
    assert "long description" in lines[0][1]
    assert "that is folded" in lines[0][1]


def test_parse_content_line():
    cl = parse_content_line("DTSTART;VALUE=DATE:20240115", 1)
    assert cl.name == "DTSTART"
    assert cl.params.get("VALUE") == ["DATE"]
    assert cl.value == "20240115"


def test_parse_quoted_param():
    cl = parse_content_line('ATTENDEE;CN="John Doe";ROLE=REQ-PARTICIPANT:mailto:john@example.com', 2)
    assert cl.params.get("CN") == ["John Doe"]
    assert cl.value == "mailto:john@example.com"


# ===================================================================
# §3.4-3.6 Full iCalendar Validation
# ===================================================================

VALID_MINIMAL = (
    "BEGIN:VCALENDAR\r\n"
    "VERSION:2.0\r\n"
    "PRODID:-//Test//Test//EN\r\n"
    "BEGIN:VEVENT\r\n"
    "UID:test-1@example.com\r\n"
    "DTSTAMP:20240115T120000Z\r\n"
    "DTSTART:20240120T090000Z\r\n"
    "SUMMARY:Test Event\r\n"
    "END:VEVENT\r\n"
    "END:VCALENDAR\r\n"
)


def test_valid_minimal_calendar():
    r = validate_ical(VALID_MINIMAL)
    assert len(r.errors) == 0


def test_missing_version_error():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "PRODID:-//Test//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:test-1@example.com\r\n"
        "DTSTAMP:20240115T120000Z\r\n"
        "DTSTART:20240120T090000Z\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "VERSION")


def test_missing_prodid_error():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:test-1@example.com\r\n"
        "DTSTAMP:20240115T120000Z\r\n"
        "DTSTART:20240120T090000Z\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "PRODID")


def test_wrong_version_error():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:1.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:a@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240101T000000Z\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "2.0")


def test_no_components_error():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "at least one")


def test_dtend_and_duration_mutual_exclusion():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:a@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240101T090000Z\r\n"
        "DTEND:20240101T100000Z\r\n"
        "DURATION:PT1H\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "DTEND") and has_error(r, "DURATION")


def test_dtstart_dtend_type_mismatch():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:a@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART;VALUE=DATE:20240101\r\n"
        "DTEND:20240102T090000Z\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "same value type")


def test_invalid_status_for_vevent():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:a@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240101T090000Z\r\n"
        "STATUS:COMPLETED\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "STATUS")


# ===================================================================
# §3.6.2 VTODO Validation
# ===================================================================

def test_vtodo_due_duration_mutual_exclusion():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VTODO\r\n"
        "UID:todo1@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DUE:20240201T000000Z\r\n"
        "DURATION:P1D\r\n"
        "END:VTODO\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "DUE") and has_error(r, "DURATION")


def test_vtodo_duration_without_dtstart():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VTODO\r\n"
        "UID:todo2@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DURATION:P1D\r\n"
        "END:VTODO\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "DTSTART")


# ===================================================================
# §3.6.5 VTIMEZONE Validation
# ===================================================================

VTIMEZONE_VALID = (
    "BEGIN:VCALENDAR\r\n"
    "VERSION:2.0\r\n"
    "PRODID:-//Test//EN\r\n"
    "BEGIN:VTIMEZONE\r\n"
    "TZID:Europe/Berlin\r\n"
    "BEGIN:STANDARD\r\n"
    "DTSTART:19701025T030000\r\n"
    "TZOFFSETFROM:+0200\r\n"
    "TZOFFSETTO:+0100\r\n"
    "END:STANDARD\r\n"
    "BEGIN:DAYLIGHT\r\n"
    "DTSTART:19700329T020000\r\n"
    "TZOFFSETFROM:+0100\r\n"
    "TZOFFSETTO:+0200\r\n"
    "END:DAYLIGHT\r\n"
    "END:VTIMEZONE\r\n"
    "BEGIN:VEVENT\r\n"
    "UID:tz-test@b\r\n"
    "DTSTAMP:20240101T000000Z\r\n"
    "DTSTART;TZID=Europe/Berlin:20240601T100000\r\n"
    "END:VEVENT\r\n"
    "END:VCALENDAR\r\n"
)


def test_vtimezone_valid():
    r = validate_ical(VTIMEZONE_VALID)
    assert len(r.errors) == 0


def test_vtimezone_without_standard_or_daylight():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VTIMEZONE\r\n"
        "TZID:Test/Zone\r\n"
        "END:VTIMEZONE\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:a@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240101T000000Z\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "STANDARD or DAYLIGHT")


def test_tzid_reference_to_undefined_zone():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:a@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART;TZID=Undefined/Zone:20240601T100000\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_warning(r, "VTIMEZONE")


# ===================================================================
# §3.6.6 VALARM Validation
# ===================================================================

def test_valarm_display_valid():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:alarm@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240101T090000Z\r\n"
        "BEGIN:VALARM\r\n"
        "ACTION:DISPLAY\r\n"
        "DESCRIPTION:Reminder\r\n"
        "TRIGGER:-PT15M\r\n"
        "END:VALARM\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert len(r.errors) == 0


def test_valarm_display_without_description():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:alarm2@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240101T090000Z\r\n"
        "BEGIN:VALARM\r\n"
        "ACTION:DISPLAY\r\n"
        "TRIGGER:-PT15M\r\n"
        "END:VALARM\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "DESCRIPTION")


def test_valarm_email_missing_fields():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:alarm3@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240101T090000Z\r\n"
        "BEGIN:VALARM\r\n"
        "ACTION:EMAIL\r\n"
        "TRIGGER:-PT15M\r\n"
        "END:VALARM\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "DESCRIPTION")
    assert has_error(r, "SUMMARY")
    assert has_error(r, "ATTENDEE")


def test_valarm_duration_without_repeat():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:alarm4@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240101T090000Z\r\n"
        "BEGIN:VALARM\r\n"
        "ACTION:AUDIO\r\n"
        "TRIGGER:-PT10M\r\n"
        "DURATION:PT5M\r\n"
        "END:VALARM\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "DURATION and REPEAT")


# ===================================================================
# §3.6.4 VFREEBUSY Validation
# ===================================================================

def test_vfreebusy_dtstart_must_be_datetime():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VFREEBUSY\r\n"
        "UID:fb@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART;VALUE=DATE:20240101\r\n"
        "DTEND:20240102T000000Z\r\n"
        "END:VFREEBUSY\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "DATE-TIME")


# ===================================================================
# Property Cardinality
# ===================================================================

def test_duplicate_uid_property():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:a@b\r\n"
        "UID:c@d\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240101T090000Z\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "UID") and has_error(r, "maximum")


# ===================================================================
# Real-world complex calendar
# ===================================================================

COMPLEX_CAL = (
    "BEGIN:VCALENDAR\r\n"
    "VERSION:2.0\r\n"
    "PRODID:-//WapplerSystems//TYPO3//DE\r\n"
    "CALSCALE:GREGORIAN\r\n"
    "METHOD:PUBLISH\r\n"
    "BEGIN:VTIMEZONE\r\n"
    "TZID:Europe/Berlin\r\n"
    "BEGIN:STANDARD\r\n"
    "DTSTART:19701025T030000\r\n"
    "RRULE:FREQ=YEARLY;BYDAY=-1SU;BYMONTH=10\r\n"
    "TZOFFSETFROM:+0200\r\n"
    "TZOFFSETTO:+0100\r\n"
    "TZNAME:CET\r\n"
    "END:STANDARD\r\n"
    "BEGIN:DAYLIGHT\r\n"
    "DTSTART:19700329T020000\r\n"
    "RRULE:FREQ=YEARLY;BYDAY=-1SU;BYMONTH=3\r\n"
    "TZOFFSETFROM:+0100\r\n"
    "TZOFFSETTO:+0200\r\n"
    "TZNAME:CEST\r\n"
    "END:DAYLIGHT\r\n"
    "END:VTIMEZONE\r\n"
    "BEGIN:VEVENT\r\n"
    "UID:meeting-2024-q1@wapplersystems.de\r\n"
    "DTSTAMP:20240110T083000Z\r\n"
    "DTSTART;TZID=Europe/Berlin:20240115T100000\r\n"
    "DTEND;TZID=Europe/Berlin:20240115T113000\r\n"
    "SUMMARY:Q1 Planning Meeting\r\n"
    "DESCRIPTION:Quarterly planning for TYPO3 projects.\\nPlease prepare your reports.\r\n"
    "LOCATION:Cologne Office\r\n"
    "ORGANIZER:mailto:sven@wapplersystems.de\r\n"
    "ATTENDEE;ROLE=REQ-PARTICIPANT;CN=Team Lead:mailto:lead@wapplersystems.de\r\n"
    "STATUS:CONFIRMED\r\n"
    "CLASS:PRIVATE\r\n"
    "PRIORITY:1\r\n"
    "CATEGORIES:Meeting,Planning\r\n"
    "BEGIN:VALARM\r\n"
    "ACTION:DISPLAY\r\n"
    "DESCRIPTION:Meeting in 15 minutes\r\n"
    "TRIGGER:-PT15M\r\n"
    "END:VALARM\r\n"
    "END:VEVENT\r\n"
    "BEGIN:VEVENT\r\n"
    "UID:recurring-standup@wapplersystems.de\r\n"
    "DTSTAMP:20240110T083000Z\r\n"
    "DTSTART;TZID=Europe/Berlin:20240115T093000\r\n"
    "DTEND;TZID=Europe/Berlin:20240115T094500\r\n"
    "RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;COUNT=52\r\n"
    "SUMMARY:Daily Standup\r\n"
    "STATUS:CONFIRMED\r\n"
    "END:VEVENT\r\n"
    "END:VCALENDAR\r\n"
)


def test_complex_real_world_calendar():
    r = validate_ical(COMPLEX_CAL)
    assert len(r.errors) == 0


# ===================================================================
# ValidationResult.summary()
# ===================================================================

def test_summary_format():
    r = validate_ical(VALID_MINIMAL)
    s = r.summary()
    assert isinstance(s, str)
    assert "error" in s
    assert "warning" in s
    assert r.is_valid


def test_summary_reflects_issues():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "END:VCALENDAR\r\n"
    )
    assert not r.is_valid
    assert len(r.errors) > 0
    assert "error" in r.summary()
