"""
RFC 5545 iCalendar Validator - Main entry point.
"""

from typing import Optional
from .models import ValidationResult
from .content_line import validate_content_lines
from .components import build_component_tree, validate_component
from .semantics import validate_semantics


def validate_ical(text: str) -> ValidationResult:
    """
    Validate iCalendar data against RFC 5545.

    Args:
        text: Raw iCalendar text data.

    Returns:
        ValidationResult with all findings.
    """
    result = ValidationResult()

    if not text or not text.strip():
        result.error("Empty iCalendar data.", rfc_section="3.4")
        return result

    # §3.1: Content line validation and parsing
    content_lines = validate_content_lines(text, result)

    if not content_lines:
        result.error("No valid content lines found.", rfc_section="3.1")
        return result

    # Basic structural checks
    first_line = content_lines[0]
    if first_line.name != "BEGIN" or first_line.value.upper() != "VCALENDAR":
        result.error(
            "iCalendar data must start with BEGIN:VCALENDAR.",
            line=first_line.line_number,
            rfc_section="3.4"
        )

    last_line = content_lines[-1]
    if last_line.name != "END" or last_line.value.upper() != "VCALENDAR":
        result.error(
            "iCalendar data must end with END:VCALENDAR.",
            line=last_line.line_number,
            rfc_section="3.4"
        )

    # §3.6: Build component tree and validate
    root = build_component_tree(content_lines, result)

    if root:
        validate_component(root, result)

        # Semantic cross-property checks
        validate_semantics(root, result)

        # Additional cross-component checks
        _validate_uid_uniqueness(root, result)
        _validate_timezone_references(root, result)

    return result


def validate_ical_file(path: str) -> ValidationResult:
    """Validate an iCalendar file."""
    try:
        with open(path, 'rb') as f:
            raw = f.read()
        # Try UTF-8 first, fallback to latin-1
        try:
            text = raw.decode('utf-8')
        except UnicodeDecodeError:
            text = raw.decode('latin-1')
            result = validate_ical(text)
            result.warning(
                "File is not valid UTF-8. RFC 5545 §3.1.4 requires UTF-8 encoding.",
                rfc_section="3.1.4"
            )
            return result
        return validate_ical(text)
    except FileNotFoundError:
        result = ValidationResult()
        result.error(f"File not found: {path}")
        return result
    except IOError as e:
        result = ValidationResult()
        result.error(f"Error reading file: {e}")
        return result


def validate_ical_url(url: str, timeout: int = 10) -> ValidationResult:
    """Validate iCalendar data from a URL."""
    import urllib.request
    import urllib.error

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "RFC5545-Validator/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read()
            content_type = response.headers.get('Content-Type', '')

            # Check Content-Type (§8.1)
            if 'text/calendar' not in content_type:
                result = ValidationResult()
                result.warning(
                    f"Content-Type should be 'text/calendar', got '{content_type}'.",
                    rfc_section="8.1"
                )
                try:
                    text = raw.decode('utf-8')
                except UnicodeDecodeError:
                    text = raw.decode('latin-1')
                more = validate_ical(text)
                result.issues.extend(more.issues)
                return result

            try:
                text = raw.decode('utf-8')
            except UnicodeDecodeError:
                text = raw.decode('latin-1')
            return validate_ical(text)

    except urllib.error.URLError as e:
        result = ValidationResult()
        result.error(f"Failed to fetch URL: {e}")
        return result
    except Exception as e:
        result = ValidationResult()
        result.error(f"Error fetching URL: {e}")
        return result


# -----------------------------------------------------------------------
# Cross-component validations
# -----------------------------------------------------------------------

def _validate_uid_uniqueness(root, result: ValidationResult) -> None:
    """Check for duplicate UIDs within the same component type (warning)."""
    uid_map: dict[str, list[tuple[str, int]]] = {}  # uid -> [(comp_name, line)]
    for sub in root.subcomponents:
        for p in sub.properties:
            if p.name == "UID":
                key = f"{sub.name}:{p.value}"
                if key not in uid_map:
                    uid_map[key] = []
                uid_map[key].append((sub.name, sub.start_line))

    for key, occurrences in uid_map.items():
        if len(occurrences) > 1:
            comp_name = occurrences[0][0]
            lines = [str(o[1]) for o in occurrences]
            result.warning(
                f"Duplicate UID in {comp_name} components (lines: {', '.join(lines)}). "
                "UIDs should be globally unique unless using RECURRENCE-ID.",
                component=comp_name,
                property_name="UID",
                rfc_section="3.8.4.7"
            )


def _validate_timezone_references(root, result: ValidationResult) -> None:
    """Check that TZID references in properties point to defined VTIMEZONEs."""
    # Collect defined timezone IDs
    defined_tzids: set[str] = set()
    for sub in root.subcomponents:
        if sub.name == "VTIMEZONE":
            for p in sub.properties:
                if p.name == "TZID":
                    defined_tzids.add(p.value)

    # Check all TZID parameter references
    def _check_comp(comp):
        for p in comp.properties:
            if "TZID" in p.params:
                tzid = p.params["TZID"][0]
                # Strip leading "/" for globally unique TZIDs
                check_tzid = tzid.lstrip("/")
                if check_tzid not in defined_tzids and tzid not in defined_tzids:
                    result.warning(
                        f"TZID '{tzid}' referenced but no matching VTIMEZONE defined.",
                        component=comp.name,
                        property_name=p.name,
                        line=p.line_number,
                        rfc_section="3.8.3.1"
                    )
        for sub in comp.subcomponents:
            _check_comp(sub)

    for sub in root.subcomponents:
        _check_comp(sub)
