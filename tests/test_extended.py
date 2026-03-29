"""Extended tests for parameter validation, semantic rules, and edge cases."""

import pytest
from rfc5545_validator import validate_ical


def has_error(r, text):
    return any(text.lower() in str(i).lower() for i in r.errors)


def has_warning(r, text):
    return any(text.lower() in str(i).lower() for i in r.warnings)


def wrap_vevent(props: str, extra_cal: str = "") -> str:
    return (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        f"{extra_cal}"
        "BEGIN:VEVENT\r\n"
        "UID:test@example.com\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        f"{props}"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )


# ===================================================================
# §3.2 Parameter Validation
# ===================================================================

def test_encoding_base64_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "ATTACH;ENCODING=BASE64;VALUE=BINARY:SGVsbG8=\r\n"
    ))
    assert len(r.errors) == 0


def test_encoding_invalid_value():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "ATTACH;ENCODING=QUOTED-PRINTABLE:test\r\n"
    ))
    assert has_error(r, "ENCODING")


def test_rsvp_true_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "ATTENDEE;RSVP=TRUE:mailto:a@b.com\r\n"
    ))
    assert not has_error(r, "RSVP")


def test_rsvp_maybe_invalid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "ATTENDEE;RSVP=MAYBE:mailto:a@b.com\r\n"
    ))
    assert has_error(r, "RSVP")


def test_related_end_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "BEGIN:VALARM\r\nACTION:DISPLAY\r\nDESCRIPTION:Test\r\n"
        "TRIGGER;RELATED=END:-PT5M\r\n"
        "END:VALARM\r\n"
    ))
    assert not has_error(r, "RELATED")


def test_related_middle_invalid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "BEGIN:VALARM\r\nACTION:DISPLAY\r\nDESCRIPTION:Test\r\n"
        "TRIGGER;RELATED=MIDDLE:-PT5M\r\n"
        "END:VALARM\r\n"
    ))
    assert has_error(r, "RELATED")


def test_range_thisandfuture_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "RECURRENCE-ID;RANGE=THISANDFUTURE:20240101T090000Z\r\n"
    ))
    assert not has_error(r, "RANGE")


def test_range_thisandprior_invalid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "RECURRENCE-ID;RANGE=THISANDPRIOR:20240101T090000Z\r\n"
    ))
    assert has_error(r, "RANGE")


def test_value_date_on_dtstart_valid():
    r = validate_ical(wrap_vevent("DTSTART;VALUE=DATE:20240101\r\n"))
    assert not has_error(r, "VALUE")


def test_value_integer_on_dtstart_invalid():
    r = validate_ical(wrap_vevent("DTSTART;VALUE=INTEGER:20240101\r\n"))
    assert has_error(r, "VALUE")


def test_partstat_accepted_valid_for_vevent():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "ATTENDEE;PARTSTAT=ACCEPTED:mailto:a@b.com\r\n"
    ))
    assert not has_warning(r, "PARTSTAT")


def test_partstat_completed_invalid_for_vevent():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "ATTENDEE;PARTSTAT=COMPLETED:mailto:a@b.com\r\n"
    ))
    assert has_warning(r, "PARTSTAT")


def test_role_chair_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "ATTENDEE;ROLE=CHAIR:mailto:a@b.com\r\n"
    ))
    assert not has_warning(r, "ROLE")


def test_fmttype_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "ATTACH;FMTTYPE=application/pdf:https://example.com/doc.pdf\r\n"
    ))
    assert not has_warning(r, "FMTTYPE")


def test_fmttype_invalid_no_subtype():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "ATTACH;FMTTYPE=invalid:https://example.com/doc.pdf\r\n"
    ))
    assert has_warning(r, "FMTTYPE")


def test_language_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "SUMMARY;LANGUAGE=de-DE:Testtermin\r\n"
    ))
    assert not has_warning(r, "LANGUAGE")


# ===================================================================
# Chronological Ordering
# ===================================================================

def test_dtstart_before_dtend_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240115T090000Z\r\n"
        "DTEND:20240115T100000Z\r\n"
    ))
    assert len(r.errors) == 0


def test_dtstart_after_dtend_error():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240115T100000Z\r\n"
        "DTEND:20240115T090000Z\r\n"
    ))
    assert has_error(r, "later than")


def test_dtstart_equals_dtend_error():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240115T090000Z\r\n"
        "DTEND:20240115T090000Z\r\n"
    ))
    assert has_error(r, "later than")


def test_date_dtstart_after_dtend_error():
    r = validate_ical(wrap_vevent(
        "DTSTART;VALUE=DATE:20240120\r\n"
        "DTEND;VALUE=DATE:20240115\r\n"
    ))
    assert has_error(r, "later than")


def test_vtodo_due_before_dtstart_error():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VTODO\r\n"
        "UID:todo@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240115T090000Z\r\n"
        "DUE:20240110T090000Z\r\n"
        "END:VTODO\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "DUE")


# ===================================================================
# §3.8.8.3 REQUEST-STATUS
# ===================================================================

def test_request_status_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "REQUEST-STATUS:2.0;Success\r\n"
    ))
    assert not has_error(r, "REQUEST-STATUS")


def test_request_status_with_extdata_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "REQUEST-STATUS:3.1;Invalid property name;DTSTART\r\n"
    ))
    assert not has_error(r, "REQUEST-STATUS")


def test_request_status_bad_format_error():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "REQUEST-STATUS:Invalid format\r\n"
    ))
    assert has_error(r, "REQUEST-STATUS")


# ===================================================================
# §3.8.4.4 RECURRENCE-ID
# ===================================================================

def test_recurrence_id_matching_type_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240115T090000Z\r\n"
        "RECURRENCE-ID:20240108T090000Z\r\n"
    ))
    assert not has_error(r, "RECURRENCE-ID")


def test_recurrence_id_type_mismatch_error():
    r = validate_ical(wrap_vevent(
        "DTSTART;VALUE=DATE:20240115\r\n"
        "RECURRENCE-ID:20240108T090000Z\r\n"
    ))
    assert has_error(r, "RECURRENCE-ID")


# ===================================================================
# EXDATE/RDATE Consistency
# ===================================================================

def test_exdate_date_matches_dtstart_date_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART;VALUE=DATE:20240101\r\n"
        "EXDATE;VALUE=DATE:20240108\r\n"
        "RRULE:FREQ=WEEKLY\r\n"
    ))
    assert not has_error(r, "EXDATE")


def test_exdate_datetime_mismatch_with_dtstart_date_error():
    r = validate_ical(wrap_vevent(
        "DTSTART;VALUE=DATE:20240101\r\n"
        "EXDATE:20240108T090000Z\r\n"
        "RRULE:FREQ=WEEKLY\r\n"
    ))
    assert has_error(r, "EXDATE")


def test_rdate_period_not_allowed_with_dtstart_date_error():
    r = validate_ical(wrap_vevent(
        "DTSTART;VALUE=DATE:20240101\r\n"
        "RDATE;VALUE=PERIOD:20240108T090000Z/P1D\r\n"
        "RRULE:FREQ=WEEKLY\r\n"
    ))
    assert has_error(r, "RDATE")


# ===================================================================
# §3.8.7.4 SEQUENCE
# ===================================================================

def test_sequence_zero_valid():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "SEQUENCE:0\r\n"
    ))
    assert not has_error(r, "SEQUENCE")


def test_sequence_negative_error():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "SEQUENCE:-1\r\n"
    ))
    assert has_error(r, "SEQUENCE")


# ===================================================================
# §3.8.5.3 Multiple RRULE
# ===================================================================

def test_multiple_rrule_warning():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "RRULE:FREQ=DAILY\r\n"
        "RRULE:FREQ=WEEKLY\r\n"
    ))
    assert has_warning(r, "RRULE") and has_warning(r, "more than once")


# ===================================================================
# CREATED / LAST-MODIFIED ordering
# ===================================================================

def test_created_after_last_modified_warning():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "CREATED:20240201T000000Z\r\n"
        "LAST-MODIFIED:20240101T000000Z\r\n"
    ))
    assert has_warning(r, "CREATED")


def test_created_before_last_modified_ok():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "CREATED:20240101T000000Z\r\n"
        "LAST-MODIFIED:20240201T000000Z\r\n"
    ))
    assert not has_warning(r, "CREATED")


# ===================================================================
# TZID on UTC DATE-TIME (§3.2.19)
# ===================================================================

def test_tzid_on_utc_datetime_error():
    r = validate_ical(wrap_vevent(
        "DTSTART;TZID=Europe/Berlin:20240101T090000Z\r\n",
        extra_cal=(
            "BEGIN:VTIMEZONE\r\nTZID:Europe/Berlin\r\n"
            "BEGIN:STANDARD\r\nDTSTART:19701025T030000\r\n"
            "TZOFFSETFROM:+0200\r\nTZOFFSETTO:+0100\r\n"
            "END:STANDARD\r\nEND:VTIMEZONE\r\n"
        )
    ))
    assert has_error(r, "TZID") and has_error(r, "UTC")


# ===================================================================
# Edge Cases
# ===================================================================

def test_empty_input_error():
    r = validate_ical("")
    assert has_error(r, "empty")


def test_whitespace_only_input_error():
    r = validate_ical("   \n\n\t  ")
    assert has_error(r, "empty")


def test_not_starting_with_vcalendar_error():
    r = validate_ical("BEGIN:VEVENT\r\nEND:VEVENT\r\n")
    assert has_error(r, "VCALENDAR")


def test_mismatched_begin_end_error():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "END:VTODO\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "Mismatched")


def test_unclosed_vevent_error():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:a@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240101T090000Z\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "never closed") or has_error(r, "Mismatched")


def test_x_properties_allowed():
    r = validate_ical(wrap_vevent(
        "DTSTART:20240101T090000Z\r\n"
        "X-CUSTOM-PROP:Some custom value\r\n"
        "X-WR-CALNAME:My Calendar\r\n"
    ))
    assert len(r.errors) == 0


def test_property_outside_component_error():
    r = validate_ical(
        "SUMMARY:Outside\r\n"
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:a@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240101T090000Z\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "outside")


def test_vtodo_nested_in_vevent_error():
    r = validate_ical(
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Test//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:a@b\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "DTSTART:20240101T090000Z\r\n"
        "BEGIN:VTODO\r\n"
        "UID:b@c\r\n"
        "DTSTAMP:20240101T000000Z\r\n"
        "END:VTODO\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    assert has_error(r, "not a valid sub-component")


# ===================================================================
# Real-World examples
# ===================================================================

GOOGLE_STYLE = (
    "BEGIN:VCALENDAR\r\n"
    "PRODID:-//Google Inc//Google Calendar 70.9054//EN\r\n"
    "VERSION:2.0\r\n"
    "CALSCALE:GREGORIAN\r\n"
    "METHOD:PUBLISH\r\n"
    "X-WR-CALNAME:Work\r\n"
    "X-WR-TIMEZONE:Europe/Berlin\r\n"
    "BEGIN:VTIMEZONE\r\n"
    "TZID:Europe/Berlin\r\n"
    "X-LIC-LOCATION:Europe/Berlin\r\n"
    "BEGIN:DAYLIGHT\r\n"
    "TZOFFSETFROM:+0100\r\n"
    "TZOFFSETTO:+0200\r\n"
    "TZNAME:CEST\r\n"
    "DTSTART:19700329T020000\r\n"
    "RRULE:FREQ=YEARLY;BYDAY=-1SU;BYMONTH=3\r\n"
    "END:DAYLIGHT\r\n"
    "BEGIN:STANDARD\r\n"
    "TZOFFSETFROM:+0200\r\n"
    "TZOFFSETTO:+0100\r\n"
    "TZNAME:CET\r\n"
    "DTSTART:19701025T030000\r\n"
    "RRULE:FREQ=YEARLY;BYDAY=-1SU;BYMONTH=10\r\n"
    "END:STANDARD\r\n"
    "END:VTIMEZONE\r\n"
    "BEGIN:VEVENT\r\n"
    "DTSTART;TZID=Europe/Berlin:20240315T100000\r\n"
    "DTEND;TZID=Europe/Berlin:20240315T113000\r\n"
    "DTSTAMP:20240310T142533Z\r\n"
    "UID:abc123@google.com\r\n"
    "CREATED:20240305T091200Z\r\n"
    "LAST-MODIFIED:20240310T142533Z\r\n"
    "SUMMARY:Sprint Planning\r\n"
    "DESCRIPTION:Bi-weekly sprint planning session.\\nPrepare backlog items.\r\n"
    "LOCATION:Meeting Room A\r\n"
    "ORGANIZER;CN=Sven:mailto:sven@wapplersystems.de\r\n"
    "ATTENDEE;CUTYPE=INDIVIDUAL;ROLE=REQ-PARTICIPANT;PARTSTAT=ACCEPTED;"
    "CN=Dev1:mailto:dev1@wapplersystems.de\r\n"
    "ATTENDEE;CUTYPE=INDIVIDUAL;ROLE=OPT-PARTICIPANT;PARTSTAT=NEEDS-ACTION;"
    "CN=Dev2:mailto:dev2@wapplersystems.de\r\n"
    "SEQUENCE:0\r\n"
    "STATUS:CONFIRMED\r\n"
    "TRANSP:OPAQUE\r\n"
    "BEGIN:VALARM\r\n"
    "ACTION:DISPLAY\r\n"
    "DESCRIPTION:Sprint Planning in 10 minutes\r\n"
    "TRIGGER:-PT10M\r\n"
    "END:VALARM\r\n"
    "BEGIN:VALARM\r\n"
    "ACTION:EMAIL\r\n"
    "DESCRIPTION:Sprint Planning reminder\r\n"
    "SUMMARY:Sprint Planning Tomorrow\r\n"
    "ATTENDEE:mailto:sven@wapplersystems.de\r\n"
    "TRIGGER:-P1D\r\n"
    "END:VALARM\r\n"
    "END:VEVENT\r\n"
    "BEGIN:VEVENT\r\n"
    "DTSTART;VALUE=DATE:20240401\r\n"
    "DTEND;VALUE=DATE:20240402\r\n"
    "DTSTAMP:20240310T142533Z\r\n"
    "UID:holiday-2024@google.com\r\n"
    "SUMMARY:Easter Monday\r\n"
    "TRANSP:TRANSPARENT\r\n"
    "CLASS:PUBLIC\r\n"
    "END:VEVENT\r\n"
    "END:VCALENDAR\r\n"
)


def test_google_calendar_style_no_errors():
    r = validate_ical(GOOGLE_STYLE)
    assert len(r.errors) == 0


RECURRING_TODO = (
    "BEGIN:VCALENDAR\r\n"
    "VERSION:2.0\r\n"
    "PRODID:-//Test//EN\r\n"
    "BEGIN:VTODO\r\n"
    "UID:weekly-report@example.com\r\n"
    "DTSTAMP:20240101T000000Z\r\n"
    "DTSTART:20240108T090000Z\r\n"
    "DUE:20240108T170000Z\r\n"
    "RRULE:FREQ=WEEKLY;BYDAY=MO;COUNT=52\r\n"
    "SUMMARY:Write Weekly Report\r\n"
    "DESCRIPTION:Compile team metrics and submit weekly report.\r\n"
    "PRIORITY:3\r\n"
    "STATUS:NEEDS-ACTION\r\n"
    "CATEGORIES:Reports,Admin\r\n"
    "BEGIN:VALARM\r\n"
    "ACTION:DISPLAY\r\n"
    "DESCRIPTION:Weekly report due today\r\n"
    "TRIGGER;VALUE=DATE-TIME:20240108T080000Z\r\n"
    "END:VALARM\r\n"
    "END:VTODO\r\n"
    "END:VCALENDAR\r\n"
)


def test_recurring_vtodo_with_alarm_no_errors():
    r = validate_ical(RECURRING_TODO)
    assert len(r.errors) == 0
