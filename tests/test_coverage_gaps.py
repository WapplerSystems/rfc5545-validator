"""Targeted tests to close coverage gaps in cli, validator, parameters, components, semantics."""

import json
import sys
import pytest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from rfc5545_validator import validate_ical, validate_ical_file
from rfc5545_validator.models import ValidationResult, Severity, ValidationIssue
from rfc5545_validator.cli import main as cli_main


# ===================================================================
# CLI in-process tests (covers cli.py lines not reached by subprocess)
# ===================================================================
class TestCliInProcess:
    """Call the CLI main() in-process so coverage tracks it."""

    def _run(self, args: list[str], stdin_text: str = None):
        with patch("sys.argv", ["rfc5545-validator"] + args):
            if stdin_text:
                with patch("sys.stdin", StringIO(stdin_text)):
                    return cli_main()
            return cli_main()

    def test_text_format_valid(self, capsys):
        ical = (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T090000Z\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        code = self._run(["-"], stdin_text=ical)
        assert code == 0
        out = capsys.readouterr().out
        assert "passed" in out.lower() or "✓" in out

    def test_text_format_invalid(self, capsys):
        ical = (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "END:VCALENDAR\r\n"
        )
        code = self._run(["-"], stdin_text=ical)
        assert code == 1
        out = capsys.readouterr().out
        assert "FAILED" in out

    def test_json_format(self, capsys):
        ical = (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T090000Z\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        code = self._run(["-", "--format", "json"], stdin_text=ical)
        out = capsys.readouterr().out
        data = json.loads(out)
        assert "valid" in data
        assert "issues" in data

    def test_zabbix_format_ok(self, capsys):
        ical = (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T090000Z\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        code = self._run(["-", "--format", "zabbix"], stdin_text=ical)
        out = capsys.readouterr().out
        assert out.strip() == "0"

    def test_zabbix_format_error(self, capsys):
        ical = "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\nEND:VCALENDAR\r\n"
        code = self._run(["-", "--format", "zabbix"], stdin_text=ical)
        out = capsys.readouterr().out
        assert out.strip() == "1"

    def test_severity_filter_error_only(self, capsys):
        # Bare LF generates warning but not error if valid structure
        ical = (
            "BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//T//EN\n"
            "BEGIN:VEVENT\nUID:a@b\nDTSTAMP:20240101T000000Z\n"
            "DTSTART:20240101T090000Z\nEND:VEVENT\nEND:VCALENDAR\n"
        )
        code = self._run(["-", "--severity", "error"], stdin_text=ical)
        assert code == 0

    def test_file_input(self, valid_minimal_ics, capsys):
        code = self._run([str(valid_minimal_ics)])
        assert code == 0

    def test_no_args(self, capsys):
        code = self._run([])
        assert code == 2


# ===================================================================
# validator.py: file and URL edge cases
# ===================================================================
class TestValidatorFileEdgeCases:

    def test_ioerror(self, tmp_path):
        """Simulate a file that exists but cannot be read."""
        f = tmp_path / "unreadable.ics"
        f.write_text("BEGIN:VCALENDAR\nEND:VCALENDAR\n")
        f.chmod(0o000)
        r = validate_ical_file(str(f))
        assert len(r.errors) > 0
        f.chmod(0o644)  # restore for cleanup

    def test_latin1_fallback(self, tmp_path):
        """File with latin-1 encoding (not UTF-8)."""
        f = tmp_path / "latin1.ics"
        content = (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T090000Z\r\n"
            "SUMMARY:Stra\xdfe\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        f.write_bytes(content.encode("latin-1"))
        r = validate_ical_file(str(f))
        assert any("UTF-8" in str(w) for w in r.warnings)


# ===================================================================
# parameters.py: uncovered parameter types
# ===================================================================
class TestParametersCoverageGaps:

    def test_cutype_standard(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "ATTENDEE;CUTYPE=ROOM:mailto:room@b.com\r\n"
        ))
        assert not check.has_warning(r, "CUTYPE")

    def test_cutype_nonstandard(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "ATTENDEE;CUTYPE=VEHICLE:mailto:a@b.com\r\n"
        ))
        assert check.has_warning(r, "CUTYPE")

    def test_cutype_x_value(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "ATTENDEE;CUTYPE=X-CUSTOM:mailto:a@b.com\r\n"
        ))
        assert not check.has_warning(r, "CUTYPE")

    def test_delegated_from_valid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            'ATTENDEE;DELEGATED-FROM="mailto:boss@b.com":mailto:a@b.com\r\n'
        ))
        assert not check.has_warning(r, "DELEGATED-FROM")

    def test_delegated_from_invalid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "ATTENDEE;DELEGATED-FROM=nouri:mailto:a@b.com\r\n"
        ))
        assert check.has_warning(r, "DELEGATED-FROM")

    def test_delegated_to_invalid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "ATTENDEE;DELEGATED-TO=nouri:mailto:a@b.com\r\n"
        ))
        assert check.has_warning(r, "DELEGATED-TO")

    def test_dir_valid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            'ORGANIZER;DIR="ldap://example.com/cn=Boss":mailto:boss@b.com\r\n'
        ))
        assert not check.has_warning(r, "DIR")

    def test_dir_invalid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            'ORGANIZER;DIR="noscheme":mailto:boss@b.com\r\n'
        ))
        assert check.has_warning(r, "DIR")

    def test_fbtype_standard(self, wrap_vfreebusy, check):
        r = validate_ical(wrap_vfreebusy(
            "DTSTART:20240101T000000Z\r\n"
            "DTEND:20240102T000000Z\r\n"
            "FREEBUSY;FBTYPE=BUSY:20240101T090000Z/PT1H\r\n"
        ))
        assert not check.has_warning(r, "FBTYPE")

    def test_fbtype_nonstandard(self, wrap_vfreebusy, check):
        r = validate_ical(wrap_vfreebusy(
            "DTSTART:20240101T000000Z\r\n"
            "DTEND:20240102T000000Z\r\n"
            "FREEBUSY;FBTYPE=MAYBE:20240101T090000Z/PT1H\r\n"
        ))
        assert check.has_warning(r, "FBTYPE")

    def test_member_valid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            'ATTENDEE;MEMBER="mailto:group@b.com":mailto:a@b.com\r\n'
        ))
        assert not check.has_warning(r, "MEMBER")

    def test_member_invalid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "ATTENDEE;MEMBER=nouri:mailto:a@b.com\r\n"
        ))
        assert check.has_warning(r, "MEMBER")

    def test_reltype_standard(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "RELATED-TO;RELTYPE=PARENT:parent-uid@example.com\r\n"
        ))
        assert not check.has_warning(r, "RELTYPE")

    def test_reltype_nonstandard(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "RELATED-TO;RELTYPE=COUSIN:other-uid@example.com\r\n"
        ))
        assert check.has_warning(r, "RELTYPE")

    def test_role_nonstandard(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "ATTENDEE;ROLE=SPECTATOR:mailto:a@b.com\r\n"
        ))
        assert check.has_warning(r, "ROLE")

    def test_sentby_valid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            'ORGANIZER;SENT-BY="mailto:assistant@b.com":mailto:boss@b.com\r\n'
        ))
        assert not check.has_warning(r, "SENT-BY")

    def test_sentby_invalid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "ORGANIZER;SENT-BY=nouri:mailto:boss@b.com\r\n"
        ))
        assert check.has_warning(r, "SENT-BY")

    def test_altrep_valid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            'DESCRIPTION;ALTREP="https://example.com/desc.html":Plain text\r\n'
        ))
        assert not check.has_warning(r, "ALTREP")

    def test_altrep_invalid(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            'DESCRIPTION;ALTREP="noscheme":Plain text\r\n'
        ))
        assert check.has_warning(r, "ALTREP")

    def test_x_parameter_allowed(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "SUMMARY;X-CUSTOM-PARAM=foo:Test\r\n"
        ))
        assert check.has_no_errors(r)


# ===================================================================
# components.py: uncovered component paths
# ===================================================================
class TestComponentsCoverageGaps:

    def test_vjournal_valid(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VJOURNAL\r\n"
            "UID:j@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T000000Z\r\n"
            "SUMMARY:Journal Entry\r\n"
            "DESCRIPTION:Today I learned about RFC 5545.\r\n"
            "STATUS:FINAL\r\n"
            "END:VJOURNAL\r\n"
            "END:VCALENDAR\r\n"
        )
        assert check.has_no_errors(r)

    def test_vjournal_invalid_status(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VJOURNAL\r\n"
            "UID:j@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "STATUS:CONFIRMED\r\n"
            "END:VJOURNAL\r\n"
            "END:VCALENDAR\r\n"
        )
        assert check.has_error(r, "STATUS")

    def test_valarm_audio_max_one_attach(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "BEGIN:VALARM\r\nACTION:AUDIO\r\nTRIGGER:-PT10M\r\n"
            "ATTACH:https://example.com/sound1.wav\r\n"
            "ATTACH:https://example.com/sound2.wav\r\n"
            "END:VALARM\r\n"
        ))
        assert check.has_error(r, "AUDIO")

    def test_valarm_invalid_action(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "BEGIN:VALARM\r\nACTION:SMS\r\nTRIGGER:-PT10M\r\n"
            "END:VALARM\r\n"
        ))
        assert check.has_error(r, "ACTION")

    def test_vfreebusy_dtend_not_utc_warns(self, wrap_vfreebusy, check):
        r = validate_ical(wrap_vfreebusy(
            "DTSTART:20240101T000000Z\r\n"
            "DTEND:20240102T000000\r\n"  # no Z
        ))
        assert check.has_warning(r, "UTC")

    def test_tz_observance_negative_zero_offset(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VTIMEZONE\r\nTZID:Test/Zone\r\n"
            "BEGIN:STANDARD\r\n"
            "DTSTART:19701025T030000\r\n"
            "TZOFFSETFROM:-0000\r\nTZOFFSETTO:+0100\r\n"
            "END:STANDARD\r\n"
            "END:VTIMEZONE\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T000000Z\r\nEND:VEVENT\r\n"
            "END:VCALENDAR\r\n"
        )
        assert check.has_warning(r, "-0000")

    def test_tz_observance_dtstart_with_tzid(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VTIMEZONE\r\nTZID:Test/Zone\r\n"
            "BEGIN:STANDARD\r\n"
            "DTSTART;TZID=Test/Zone:19701025T030000\r\n"
            "TZOFFSETFROM:+0200\r\nTZOFFSETTO:+0100\r\n"
            "END:STANDARD\r\n"
            "END:VTIMEZONE\r\n"
            "BEGIN:VEVENT\r\nUID:a@b\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T000000Z\r\nEND:VEVENT\r\n"
            "END:VCALENDAR\r\n"
        )
        assert check.has_error(r, "TZID")

    def test_uid_uniqueness_warning(self, check):
        r = validate_ical(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//T//EN\r\n"
            "BEGIN:VEVENT\r\nUID:same@uid\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240101T090000Z\r\nEND:VEVENT\r\n"
            "BEGIN:VEVENT\r\nUID:same@uid\r\nDTSTAMP:20240101T000000Z\r\n"
            "DTSTART:20240102T090000Z\r\nEND:VEVENT\r\n"
            "END:VCALENDAR\r\n"
        )
        assert check.has_warning(r, "Duplicate UID")

    def test_class_nonstandard(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\nCLASS:TOP-SECRET\r\n"
        ))
        assert check.has_warning(r, "CLASS")

    def test_class_x_value_allowed(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\nCLASS:X-CUSTOM\r\n"
        ))
        assert not check.has_warning(r, "CLASS")

    def test_freebusy_multi_valued(self, wrap_vfreebusy, check):
        r = validate_ical(wrap_vfreebusy(
            "DTSTART:20240101T000000Z\r\nDTEND:20240102T000000Z\r\n"
            "FREEBUSY:20240101T090000Z/PT1H,20240101T140000Z/PT2H\r\n"
        ))
        assert check.has_no_errors(r)


# ===================================================================
# semantics.py: uncovered paths
# ===================================================================
class TestSemanticsCoverageGaps:

    def test_freebusy_unsorted_periods(self, wrap_vfreebusy, check):
        r = validate_ical(wrap_vfreebusy(
            "DTSTART:20240101T000000Z\r\nDTEND:20240102T000000Z\r\n"
            "FREEBUSY:20240101T140000Z/PT1H,20240101T090000Z/PT1H\r\n"
        ))
        assert check.has_warning(r, "sorted")

    def test_freebusy_sorted_periods(self, wrap_vfreebusy, check):
        r = validate_ical(wrap_vfreebusy(
            "DTSTART:20240101T000000Z\r\nDTEND:20240102T000000Z\r\n"
            "FREEBUSY:20240101T090000Z/PT1H,20240101T140000Z/PT1H\r\n"
        ))
        assert not check.has_warning(r, "sorted")

    def test_request_status_high_major_code(self, wrap_vevent, check):
        r = validate_ical(wrap_vevent(
            "DTSTART:20240101T090000Z\r\n"
            "REQUEST-STATUS:5.0;Unknown error\r\n"
        ))
        assert check.has_warning(r, "non-standard")


# ===================================================================
# rrule.py: uncovered paths
# ===================================================================
class TestRruleCoverageGaps:

    def test_empty_rrule(self):
        from rfc5545_validator.rrule import validate_rrule
        errors = validate_rrule("")
        assert any("empty" in e.lower() for e in errors)

    def test_duplicate_part(self):
        from rfc5545_validator.rrule import validate_rrule
        errors = validate_rrule("FREQ=DAILY;FREQ=WEEKLY")
        assert any("Duplicate" in e for e in errors)

    def test_invalid_count_value(self):
        from rfc5545_validator.rrule import validate_rrule
        errors = validate_rrule("FREQ=DAILY;COUNT=abc")
        assert any("COUNT" in e for e in errors)

    def test_invalid_interval_value(self):
        from rfc5545_validator.rrule import validate_rrule
        errors = validate_rrule("FREQ=DAILY;INTERVAL=abc")
        assert any("INTERVAL" in e for e in errors)

    def test_byday_ordinal_out_of_range(self):
        from rfc5545_validator.rrule import validate_rrule
        errors = validate_rrule("FREQ=MONTHLY;BYDAY=+55MO")
        assert any("range" in e.lower() for e in errors)

    def test_unknown_part_x_allowed(self):
        from rfc5545_validator.rrule import validate_rrule
        errors = validate_rrule("FREQ=DAILY;X-CUSTOM=foo")
        assert not any("Unknown" in e for e in errors)

    def test_unknown_part_error(self):
        from rfc5545_validator.rrule import validate_rrule
        errors = validate_rrule("FREQ=DAILY;BADPART=1")
        assert any("Unknown" in e for e in errors)

    def test_invalid_int_in_bymonth(self):
        from rfc5545_validator.rrule import validate_rrule
        errors = validate_rrule("FREQ=YEARLY;BYMONTH=abc")
        assert any("integer" in e.lower() for e in errors)


# ===================================================================
# models.py: uncovered lines
# ===================================================================
class TestModelsCoverageGaps:

    def test_validation_issue_str_minimal(self):
        issue = ValidationIssue(severity=Severity.ERROR, message="Test error")
        s = str(issue)
        assert "[ERROR]" in s
        assert "Test error" in s

    def test_validation_issue_str_full(self):
        issue = ValidationIssue(
            severity=Severity.WARNING,
            message="Something",
            line=42,
            component="VEVENT",
            property_name="DTSTART",
            rfc_section="3.6.1",
        )
        s = str(issue)
        assert "Line 42" in s
        assert "[VEVENT]" in s
        assert "(DTSTART)" in s
        assert "§3.6.1" in s

    def test_result_no_issues_str(self):
        r = ValidationResult()
        assert "No issues" in str(r)

    def test_result_info_method(self):
        r = ValidationResult()
        r.info("Just info")
        assert len(r.infos) == 1
        assert r.is_valid is True


# ===================================================================
# content_line.py: remaining edge cases
# ===================================================================
class TestContentLineCoverageGaps:

    def test_parse_empty_returns_none(self):
        from rfc5545_validator.content_line import parse_content_line
        assert parse_content_line("", 1) is None

    def test_param_without_equals(self):
        from rfc5545_validator.content_line import parse_content_line
        # Semicolon but no = in param section
        cl = parse_content_line("SUMMARY;BADPARAM:value", 1)
        assert cl is not None
        assert cl.name == "SUMMARY"
        # BADPARAM is not a valid key=value, so params should be empty
        assert "BADPARAM" not in cl.params
