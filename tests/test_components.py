"""Tests for RFC 5545 §3.4-§3.6 - Component structure and property constraints."""

import pytest

from rfc5545_validator import validate_ical


# -----------------------------------------------------------------------
# §3.4 VCALENDAR structure
# -----------------------------------------------------------------------
class TestVcalendarStructure:

    def test_valid_minimal(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\n"
            "VERSION:2.0\r\n"
            "PRODID:-//Test//EN\r\n"
            "BEGIN:VEVENT\r\n"
            "UID:a@b\r\nDTSTAMP:20240101T000000Z\r\nDTSTART:20240101T090000Z\r\n"
            "END:VEVENT\r\n"
            "END:VCALENDAR\r\n"
        )
        assert check.has_no_errors(r)

    def test_missing_version(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\n"
            "PRODID:-//Test//EN\r\n"
            "BEGIN:VEVENT\r\n"
            "UID:a@b\r\nDTSTAMP:20240101T000000Z\r\nDTSTART:20240101T090000Z\r\n"
            "END:VEVENT\r\n"
            "END:VCALENDAR\r\n"
        )
        assert check.has_error(r, "VERSION")

    def test_missing_prodid(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\n"
            "VERSION:2.0\r\n"
            "BEGIN:VEVENT\r\n"
            "UID:a@b\r\nDTSTAMP:20240101T000000Z\r\nDTSTART:20240101T090000Z\r\n"
            "END:VEVENT\r\n"
            "END:VCALENDAR\r\n"
        )
        assert check.has_error(r, "PRODID")

    def test_wrong_version(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\n"
            "VERSION:1.0\r\n"
            "PRODID:-//Test//EN\r\n"
            "BEGIN:VEVENT\r\n"
            "UID:a@b\r\nDTSTAMP:20240101T000000Z\r\nDTSTART:20240101T090000Z\r\n"
            "END:VEVENT\r\n"
            "END:VCALENDAR\r\n"
        )
        assert check.has_error(r, "2.0")

    def test_no_components(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\n"
            "VERSION:2.0\r\n"
            "PRODID:-//Test//EN\r\n"
            "END:VCALENDAR\r\n"
        )
        assert check.has_error(r, "at least one")

    def test_not_starting_with_vcalendar(self, check):
        r = validate_ical("BEGIN:VEVENT\r\nEND:VEVENT\r\n")
        assert check.has_error(r, "VCALENDAR")

    def test_mismatched_begin_end(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VEVENT\r\nEND:VTODO\r\nEND:VCALENDAR\r\n"
        )
        assert check.has_error(r, "Mismatched")

    def test_unclosed_component(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T090000Z\r\n"
            "END:VCALENDAR\r\n"
        )
        assert len(r.errors) > 0

    def test_property_outside_component(self, check):
        r = validate_ical(
            "SUMMARY:Outside\r\n"
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T090000Z\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        assert check.has_error(r, "outside")


# -----------------------------------------------------------------------
# §3.6.1 VEVENT
# -----------------------------------------------------------------------
class TestVevent:

    def test_dtend_and_duration_mutual_exclusion(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "DTEND:20240101T100000Z\r\n"
            "DURATION:PT1H\r\n"
        ))
        assert check.has_error(r, "DTEND") and check.has_error(r, "DURATION")

    def test_dtstart_required_without_method(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "SUMMARY:No start\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        assert check.has_error(r, "DTSTART")

    def test_dtstart_optional_with_method(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "METHOD:PUBLISH\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "SUMMARY:No start but METHOD present\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        assert not check.has_error(r, "DTSTART")

    def test_date_type_mismatch(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART;VALUE=DATE:20240101\r\n"
            "DTEND:20240102T090000Z\r\n"
        ))
        assert check.has_error(r, "same value type")

    def test_invalid_status(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "STATUS:COMPLETED\r\n"
        ))
        assert check.has_error(r, "STATUS")

    @pytest.mark.parametrize("status", ["TENTATIVE", "CONFIRMED", "CANCELLED"])
    def test_valid_statuses(self, wrap_vevent, check, status):
        r = validate_ical(wrap_vevent(
            f"DTSTART:20240101T090000Z\r\nSTATUS:{status}\r\n"
        ))
        assert not check.has_error(r, "STATUS")

    def test_invalid_transp(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\nTRANSP:MAYBE\r\n"
        ))
        assert check.has_error(r, "TRANSP")

    def test_priority_out_of_range(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\nPRIORITY:10\r\n"
        ))
        assert check.has_error(r, "PRIORITY")

    def test_duplicate_uid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\nUID:duplicate@b\r\n"
        ))
        # UID appears twice (one from fixture, one explicit)
        assert check.has_error(r, "maximum")

    def test_x_properties_allowed(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "X-CUSTOM-PROP:value\r\n"
            "X-WR-CALNAME:My Calendar\r\n"
        ))
        assert check.has_no_errors(r)


# -----------------------------------------------------------------------
# §3.6.2 VTODO
# -----------------------------------------------------------------------
class TestVtodo:

    def test_due_and_duration_mutual_exclusion(self, wrap_vtodo, check):
        r = validate_ical(wrap_vtodo(
            "DUE:20240201T000000Z\r\nDURATION:P1D\r\n"
        ))
        assert check.has_error(r, "DUE") and check.has_error(r, "DURATION")

    def test_duration_requires_dtstart(self, wrap_vtodo, check):
        r = validate_ical(wrap_vtodo("DURATION:P1D\r\n"))
        assert check.has_error(r, "DTSTART")

    def test_completed_must_be_utc(self, wrap_vtodo, check):
        r = validate_ical(wrap_vtodo(
            "DTSTART:20240101T090000Z\r\n"
            "COMPLETED:20240115T170000\r\n"  # no Z
        ))
        assert check.has_error(r, "COMPLETED")

    def test_percent_complete_range(self, wrap_vtodo, check):
        r = validate_ical(wrap_vtodo(
            "DTSTART:20240101T090000Z\r\n"
            "PERCENT-COMPLETE:101\r\n"
        ))
        assert check.has_error(r, "PERCENT-COMPLETE")


# -----------------------------------------------------------------------
# §3.6.4 VFREEBUSY
# -----------------------------------------------------------------------
class TestVfreebusy:

    def test_dtstart_must_be_datetime(self, wrap_vfreebusy, check):
        r = validate_ical(wrap_vfreebusy(
            "DTSTART;VALUE=DATE:20240101\r\n"
            "DTEND:20240102T000000Z\r\n"
        ))
        assert check.has_error(r, "DATE-TIME")


# -----------------------------------------------------------------------
# §3.6.5 VTIMEZONE
# -----------------------------------------------------------------------
class TestVtimezone:

    def test_requires_observance(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VTIMEZONE\r\nTZID:Test/Zone\r\nEND:VTIMEZONE\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T000000Z\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        assert check.has_error(r, "STANDARD or DAYLIGHT")

    def test_dtstart_must_be_local(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VTIMEZONE\r\nTZID:Test/Zone\r\n"
            "BEGIN:STANDARD\r\n"
            "DTSTART:19701025T030000Z\r\n"  # Z not allowed
            "TZOFFSETFROM:+0200\r\nTZOFFSETTO:+0100\r\n"
            "END:STANDARD\r\nEND:VTIMEZONE\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T000000Z\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        assert check.has_error(r, "local time")

    def test_tzid_reference_warning(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART;TZID=Undefined/Zone:20240601T100000\r\n"
        ))
        assert check.has_warning(r, "VTIMEZONE")


# -----------------------------------------------------------------------
# §3.6.6 VALARM
# -----------------------------------------------------------------------
class TestValarm:

    def test_display_valid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "BEGIN:VALARM\r\nACTION:DISPLAY\r\n"
            "DESCRIPTION:Reminder\r\nTRIGGER:-PT15M\r\n"
            "END:VALARM\r\n"
        ))
        assert check.has_no_errors(r)

    def test_display_needs_description(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "BEGIN:VALARM\r\nACTION:DISPLAY\r\n"
            "TRIGGER:-PT15M\r\n"
            "END:VALARM\r\n"
        ))
        assert check.has_error(r, "DESCRIPTION")

    def test_email_needs_all_fields(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "BEGIN:VALARM\r\nACTION:EMAIL\r\n"
            "TRIGGER:-PT15M\r\n"
            "END:VALARM\r\n"
        ))
        assert check.has_error(r, "DESCRIPTION")
        assert check.has_error(r, "SUMMARY")
        assert check.has_error(r, "ATTENDEE")

    def test_duration_repeat_coupling(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "BEGIN:VALARM\r\nACTION:AUDIO\r\n"
            "TRIGGER:-PT10M\r\nDURATION:PT5M\r\n"
            "END:VALARM\r\n"
        ))
        assert check.has_error(r, "DURATION and REPEAT")

    def test_invalid_nesting(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T090000Z\r\n"
            "BEGIN:VTODO\r\nUID:b@c\r\nDTSTAMP:20240101T000000Z\r\n"
            "END:VTODO\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        assert check.has_error(r, "not a valid sub-component")
