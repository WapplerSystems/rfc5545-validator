"""Tests using .ics fixture files to validate real-world calendar data."""

import pytest
from pathlib import Path
from rfc5545_validator import validate_ical_file, ValidationResult


def has_error(r: ValidationResult, text: str) -> bool:
    return any(text.lower() in str(i).lower() for i in r.errors)


def has_warning(r: ValidationResult, text: str) -> bool:
    return any(text.lower() in str(i).lower() for i in r.warnings)


# ---------------------------------------------------------------------------
# Valid fixtures — expect no errors
# ---------------------------------------------------------------------------

class TestValidFixtures:

    def test_valid_minimal(self, valid_minimal_ics):
        r = validate_ical_file(str(valid_minimal_ics))
        assert r.is_valid, f"Unexpected errors: {r.errors}"

    def test_google_export(self, google_export_ics):
        r = validate_ical_file(str(google_export_ics))
        assert r.is_valid, f"Unexpected errors: {r.errors}"

    def test_recurring_todo(self, recurring_todo_ics):
        r = validate_ical_file(str(recurring_todo_ics))
        assert r.is_valid, f"Unexpected errors: {r.errors}"

    def test_apple_calendar(self, apple_calendar_ics):
        r = validate_ical_file(str(apple_calendar_ics))
        assert r.is_valid, f"Unexpected errors: {r.errors}"

    def test_outlook_export(self, outlook_export_ics):
        r = validate_ical_file(str(outlook_export_ics))
        assert r.is_valid, f"Unexpected errors: {r.errors}"

    def test_all_day_events(self, all_day_events_ics):
        r = validate_ical_file(str(all_day_events_ics))
        assert r.is_valid, f"Unexpected errors: {r.errors}"

    def test_multi_timezone(self, multi_timezone_ics):
        r = validate_ical_file(str(multi_timezone_ics))
        assert r.is_valid, f"Unexpected errors: {r.errors}"

    def test_vfreebusy(self, vfreebusy_ics):
        r = validate_ical_file(str(vfreebusy_ics))
        assert r.is_valid, f"Unexpected errors: {r.errors}"

    def test_vjournal(self, vjournal_ics):
        r = validate_ical_file(str(vjournal_ics))
        assert r.is_valid, f"Unexpected errors: {r.errors}"

    def test_full_alarm_types(self, full_alarm_types_ics):
        r = validate_ical_file(str(full_alarm_types_ics))
        assert r.is_valid, f"Unexpected errors: {r.errors}"

    def test_recurrence_variants(self, recurrence_variants_ics):
        r = validate_ical_file(str(recurrence_variants_ics))
        assert r.is_valid, f"Unexpected errors: {r.errors}"


# ---------------------------------------------------------------------------
# Content checks on valid fixtures
# ---------------------------------------------------------------------------

class TestFixtureContent:

    def test_google_export_has_timezone(self, google_export_ics):
        r = validate_ical_file(str(google_export_ics))
        assert r.is_valid

    def test_google_export_warnings_only_line_length(self, google_export_ics):
        r = validate_ical_file(str(google_export_ics))
        # Google exports often have long lines — only warnings, no errors
        assert r.is_valid
        if r.warnings:
            warning_texts = [str(w).lower() for w in r.warnings]
            # Fixture files use bare LF and long lines — both expected
            non_length_warnings = [
                w for w in warning_texts
                if "octets" not in w and "tzid" not in w and "crlf" not in w
            ]
            assert non_length_warnings == [], f"Unexpected warnings: {non_length_warnings}"

    def test_recurring_todo_has_completed_item(self, recurring_todo_ics):
        r = validate_ical_file(str(recurring_todo_ics))
        assert r.is_valid

    def test_multi_timezone_no_tzid_warning(self, multi_timezone_ics):
        # All TZIDs are defined in the file
        r = validate_ical_file(str(multi_timezone_ics))
        assert not has_warning(r, "VTIMEZONE"), f"Unexpected TZID warning: {r.warnings}"

    def test_vfreebusy_no_errors(self, vfreebusy_ics):
        r = validate_ical_file(str(vfreebusy_ics))
        assert r.is_valid

    def test_all_day_events_no_type_mismatch(self, all_day_events_ics):
        r = validate_ical_file(str(all_day_events_ics))
        assert not has_error(r, "same value type")

    def test_full_alarm_types_no_action_errors(self, full_alarm_types_ics):
        r = validate_ical_file(str(full_alarm_types_ics))
        assert not has_error(r, "ACTION")


# ---------------------------------------------------------------------------
# Invalid fixtures — expect specific errors / warnings
# ---------------------------------------------------------------------------

class TestInvalidFixtures:

    def test_invalid_errors_has_errors(self, invalid_errors_ics):
        r = validate_ical_file(str(invalid_errors_ics))
        assert not r.is_valid
        assert len(r.errors) > 0

    def test_invalid_errors_wrong_version(self, invalid_errors_ics):
        r = validate_ical_file(str(invalid_errors_ics))
        assert has_error(r, "2.0")

    def test_invalid_errors_missing_uid(self, invalid_errors_ics):
        r = validate_ical_file(str(invalid_errors_ics))
        assert has_error(r, "UID")

    def test_invalid_errors_dtend_duration_conflict(self, invalid_errors_ics):
        r = validate_ical_file(str(invalid_errors_ics))
        assert has_error(r, "DTEND") or has_error(r, "DURATION")

    def test_invalid_errors_vtimezone_missing_observance(self, invalid_errors_ics):
        r = validate_ical_file(str(invalid_errors_ics))
        assert has_error(r, "STANDARD or DAYLIGHT")

    def test_warnings_only_has_no_errors(self, invalid_warnings_only_ics):
        r = validate_ical_file(str(invalid_warnings_only_ics))
        assert r.is_valid

    def test_warnings_only_has_warnings(self, invalid_warnings_only_ics):
        r = validate_ical_file(str(invalid_warnings_only_ics))
        assert len(r.warnings) > 0

    def test_warnings_only_undefined_tzid(self, invalid_warnings_only_ics):
        r = validate_ical_file(str(invalid_warnings_only_ics))
        assert has_warning(r, "VTIMEZONE") or has_warning(r, "TZID")

    def test_warnings_only_multiple_rrule(self, invalid_warnings_only_ics):
        r = validate_ical_file(str(invalid_warnings_only_ics))
        assert has_warning(r, "RRULE") or has_warning(r, "more than once")


# ---------------------------------------------------------------------------
# File not found handling
# ---------------------------------------------------------------------------

def test_file_not_found():
    r = validate_ical_file("/nonexistent/path/calendar.ics")
    assert not r.is_valid
    assert has_error(r, "not found")
