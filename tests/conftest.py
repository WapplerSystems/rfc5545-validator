"""
Shared pytest fixtures and helpers for RFC 5545 validator tests.
"""

import pytest
from pathlib import Path

from rfc5545_validator import validate_ical, validate_ical_file, ValidationResult
from rfc5545_validator.models import Severity


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

FIXTURES_DIR = Path(__file__).parent / "fixtures"


# ---------------------------------------------------------------------------
# Fixtures: iCal builders
# ---------------------------------------------------------------------------

@pytest.fixture
def wrap_vevent():
    """Returns a function that wraps property lines in a minimal VCALENDAR/VEVENT."""
    def _wrap(props: str, extra_cal: str = "") -> str:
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
    return _wrap


@pytest.fixture
def wrap_vtodo():
    """Returns a function that wraps property lines in a minimal VCALENDAR/VTODO."""
    def _wrap(props: str) -> str:
        return (
            "BEGIN:VCALENDAR\r\n"
            "VERSION:2.0\r\n"
            "PRODID:-//Test//EN\r\n"
            "BEGIN:VTODO\r\n"
            "UID:todo@example.com\r\n"
            "DTSTAMP:20240101T000000Z\r\n"
            f"{props}"
            "END:VTODO\r\n"
            "END:VCALENDAR\r\n"
        )
    return _wrap


@pytest.fixture
def wrap_vfreebusy():
    """Returns a function that wraps property lines in a minimal VCALENDAR/VFREEBUSY."""
    def _wrap(props: str) -> str:
        return (
            "BEGIN:VCALENDAR\r\n"
            "VERSION:2.0\r\n"
            "PRODID:-//Test//EN\r\n"
            "BEGIN:VFREEBUSY\r\n"
            "UID:fb@example.com\r\n"
            "DTSTAMP:20240101T000000Z\r\n"
            f"{props}"
            "END:VFREEBUSY\r\n"
            "END:VCALENDAR\r\n"
        )
    return _wrap


@pytest.fixture
def berlin_vtimezone():
    """Returns a VTIMEZONE block for Europe/Berlin."""
    return (
        "BEGIN:VTIMEZONE\r\n"
        "TZID:Europe/Berlin\r\n"
        "BEGIN:STANDARD\r\n"
        "DTSTART:19701025T030000\r\n"
        "TZOFFSETFROM:+0200\r\n"
        "TZOFFSETTO:+0100\r\n"
        "TZNAME:CET\r\n"
        "END:STANDARD\r\n"
        "BEGIN:DAYLIGHT\r\n"
        "DTSTART:19700329T020000\r\n"
        "TZOFFSETFROM:+0100\r\n"
        "TZOFFSETTO:+0200\r\n"
        "TZNAME:CEST\r\n"
        "END:DAYLIGHT\r\n"
        "END:VTIMEZONE\r\n"
    )


# ---------------------------------------------------------------------------
# Fixtures: file-based
# ---------------------------------------------------------------------------

@pytest.fixture
def valid_minimal_ics() -> Path:
    return FIXTURES_DIR / "valid_minimal.ics"


@pytest.fixture
def google_export_ics() -> Path:
    return FIXTURES_DIR / "google_export.ics"


@pytest.fixture
def recurring_todo_ics() -> Path:
    return FIXTURES_DIR / "recurring_todo.ics"


@pytest.fixture
def apple_calendar_ics() -> Path:
    return FIXTURES_DIR / "apple_calendar.ics"


@pytest.fixture
def outlook_export_ics() -> Path:
    return FIXTURES_DIR / "outlook_export.ics"


@pytest.fixture
def all_day_events_ics() -> Path:
    return FIXTURES_DIR / "all_day_events.ics"


@pytest.fixture
def multi_timezone_ics() -> Path:
    return FIXTURES_DIR / "multi_timezone.ics"


@pytest.fixture
def vfreebusy_ics() -> Path:
    return FIXTURES_DIR / "vfreebusy.ics"


@pytest.fixture
def vjournal_ics() -> Path:
    return FIXTURES_DIR / "vjournal.ics"


@pytest.fixture
def invalid_errors_ics() -> Path:
    return FIXTURES_DIR / "invalid_errors.ics"


@pytest.fixture
def invalid_warnings_only_ics() -> Path:
    return FIXTURES_DIR / "invalid_warnings_only.ics"


@pytest.fixture
def full_alarm_types_ics() -> Path:
    return FIXTURES_DIR / "full_alarm_types.ics"


@pytest.fixture
def recurrence_variants_ics() -> Path:
    return FIXTURES_DIR / "recurrence_variants.ics"


# ---------------------------------------------------------------------------
# Assertion helpers (available as fixtures or importable)
# ---------------------------------------------------------------------------

class ResultAssertions:
    """Helper methods for asserting validation results."""

    @staticmethod
    def has_error(result: ValidationResult, text: str) -> bool:
        return any(text.lower() in str(i).lower() for i in result.errors)

    @staticmethod
    def has_warning(result: ValidationResult, text: str) -> bool:
        return any(text.lower() in str(i).lower() for i in result.warnings)

    @staticmethod
    def has_no_errors(result: ValidationResult) -> bool:
        return len(result.errors) == 0

    @staticmethod
    def error_count(result: ValidationResult) -> int:
        return len(result.errors)

    @staticmethod
    def warning_count(result: ValidationResult) -> int:
        return len(result.warnings)


@pytest.fixture
def check():
    """Provides assertion helpers for validation results."""
    return ResultAssertions()
