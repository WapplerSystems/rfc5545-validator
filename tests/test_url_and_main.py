"""Tests for URL validation (mocked) and __main__ entry point."""

import pytest
from unittest.mock import patch, MagicMock
from io import BytesIO
import urllib.request
import urllib.error

from rfc5545_validator import validate_ical_url
from rfc5545_validator.models import ValidationResult


class TestValidateIcalUrl:

    VALID_ICAL = (
        b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
        b"BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
        b"DTSTART:20240101T090000Z\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
    )

    def _mock_response(self, data: bytes, content_type: str = "text/calendar"):
        """Create a mock urllib response."""
        resp = MagicMock()
        resp.read.return_value = data
        resp.headers = {"Content-Type": content_type}
        resp.__enter__ = lambda s: s
        resp.__exit__ = MagicMock(return_value=False)
        return resp

    @patch("urllib.request.urlopen")
    def test_valid_url(self, mock_urlopen, check):
        mock_urlopen.return_value = self._mock_response(self.VALID_ICAL)
        r = validate_ical_url("https://example.com/cal.ics")
        assert check.has_no_errors(r)

    @patch("urllib.request.urlopen")
    def test_wrong_content_type(self, mock_urlopen, check):
        mock_urlopen.return_value = self._mock_response(
            self.VALID_ICAL, content_type="text/html"
        )
        r = validate_ical_url("https://example.com/cal.ics")
        assert check.has_warning(r, "text/calendar")

    @patch("urllib.request.urlopen")
    def test_url_error(self, mock_urlopen, check):
        mock_urlopen.side_effect = urllib.error.URLError("Connection refused")
        r = validate_ical_url("https://example.com/cal.ics")
        assert check.has_error(r, "fetch")

    @patch("urllib.request.urlopen")
    def test_generic_exception(self, mock_urlopen, check):
        mock_urlopen.side_effect = Exception("Timeout")
        r = validate_ical_url("https://example.com/cal.ics")
        assert check.has_error(r, "error")

    @patch("urllib.request.urlopen")
    def test_latin1_url_response(self, mock_urlopen, check):
        content = (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T090000Z\r\nSUMMARY:Stra\xdfe\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n"
        ).encode("latin-1")
        mock_urlopen.return_value = self._mock_response(content)
        r = validate_ical_url("https://example.com/cal.ics")
        assert isinstance(r, ValidationResult)

    @patch("urllib.request.urlopen")
    def test_latin1_wrong_content_type(self, mock_urlopen, check):
        content = (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T090000Z\r\nSUMMARY:Stra\xdfe\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n"
        ).encode("latin-1")
        mock_urlopen.return_value = self._mock_response(content, "text/html")
        r = validate_ical_url("https://example.com/cal.ics")
        assert check.has_warning(r, "text/calendar")


class TestMainModule:
    """Test __main__.py entry point."""

    def test_main_module_callable(self):
        """Verify the cli main function is importable from __main__ context."""
        from rfc5545_validator.cli import main
        assert callable(main)


class TestCliUrlInput:
    """Test CLI with URL input (mocked)."""

    @patch("urllib.request.urlopen")
    def test_cli_url_input(self, mock_urlopen, capsys):
        from rfc5545_validator.cli import main as cli_main

        valid_ical = (
            b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            b"BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            b"DTSTART:20240101T090000Z\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        resp = MagicMock()
        resp.read.return_value = valid_ical
        resp.headers = {"Content-Type": "text/calendar"}
        resp.__enter__ = lambda s: s
        resp.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = resp

        with patch("sys.argv", ["rfc5545-validator", "https://example.com/cal.ics"]):
            code = cli_main()
        assert code == 0
