"""
RFC 5545 iCalendar Validator
=============================
A comprehensive validator for iCalendar data against the RFC 5545 specification.

Usage:
    from rfc5545_validator import validate_ical
    results = validate_ical(ical_string)
    for issue in results:
        print(issue)
"""

from .models import ValidationIssue, Severity, ValidationResult
from .validator import validate_ical, validate_ical_file, validate_ical_url

__all__ = [
    "validate_ical",
    "validate_ical_file",
    "validate_ical_url",
    "ValidationIssue",
    "Severity",
    "ValidationResult",
]
__version__ = "1.0.0"
