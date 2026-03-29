#!/usr/bin/env python3
"""
RFC 5545 iCalendar Validator - Command Line Interface.

Usage:
    python -m rfc5545_validator <file_or_url> [--format text|json|zabbix] [--severity error|warning|info]

Exit codes (especially useful for Zabbix):
    0 = valid
    1 = validation errors found
    2 = input error (file not found, network error, etc.)
"""

import argparse
import json
import sys
from pathlib import Path

from .models import Severity
from .validator import validate_ical, validate_ical_file, validate_ical_url


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="rfc5545-validator",
        description="Validate iCalendar data against RFC 5545.",
    )
    parser.add_argument(
        "input",
        nargs="?",
        help="Path to .ics file, URL (http/https), or '-' for stdin.",
    )
    parser.add_argument(
        "--format", "-f",
        choices=["text", "json", "zabbix"],
        default="text",
        help="Output format. 'zabbix' outputs a single integer for monitoring.",
    )
    parser.add_argument(
        "--severity", "-s",
        choices=["error", "warning", "info"],
        default="info",
        help="Minimum severity level to report (default: info).",
    )
    parser.add_argument(
        "--version", "-v",
        action="version",
        version="rfc5545-validator 1.0.0",
    )

    args = parser.parse_args()

    if not args.input:
        parser.print_help()
        return 2

    # Determine input source and validate
    try:
        if args.input == "-":
            text = sys.stdin.read()
            result = validate_ical(text)
        elif args.input.startswith("http://") or args.input.startswith("https://"):
            result = validate_ical_url(args.input)
        else:
            result = validate_ical_file(args.input)
    except Exception as e:
        if args.format == "zabbix":
            print("2")
        elif args.format == "json":
            print(json.dumps({"valid": False, "error": str(e)}))
        else:
            print(f"Error: {e}", file=sys.stderr)
        return 2

    # Filter by severity
    min_severity = {
        "error": Severity.ERROR,
        "warning": Severity.WARNING,
        "info": Severity.INFO,
    }[args.severity]

    severity_order = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}
    filtered_issues = [
        i for i in result.issues
        if severity_order[i.severity] <= severity_order[min_severity]
    ]

    # Output
    if args.format == "zabbix":
        # Zabbix mode: single integer
        # 0 = OK, 1 = has errors, 2 = input error (handled above)
        if result.errors:
            print("1")
        else:
            print("0")
        # Details to stderr for debugging
        for issue in filtered_issues:
            print(str(issue), file=sys.stderr)

    elif args.format == "json":
        output = {
            "valid": result.is_valid,
            "summary": result.summary(),
            "issues": [
                {
                    "severity": i.severity.value,
                    "message": i.message,
                    "line": i.line,
                    "component": i.component,
                    "property": i.property_name,
                    "rfc_section": i.rfc_section,
                }
                for i in filtered_issues
            ],
        }
        print(json.dumps(output, indent=2, ensure_ascii=False))

    else:  # text
        if not filtered_issues:
            print("✓ Validation passed: no issues found.")
        else:
            valid_str = "PASSED" if result.is_valid else "FAILED"
            print(f"Validation {valid_str}: "
                  f"{len(result.errors)} error(s), "
                  f"{len(result.warnings)} warning(s), "
                  f"{len(result.infos)} info(s)\n")
            for issue in filtered_issues:
                print(f"  {issue}")

    return 0 if result.is_valid else 1


if __name__ == "__main__":
    sys.exit(main())
