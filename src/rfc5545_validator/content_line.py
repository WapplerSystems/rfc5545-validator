"""
RFC 5545 §3.1 - Content Line parsing and validation.

Content lines are the fundamental building blocks of iCalendar data.
Format: name *(";" param) ":" value CRLF
"""

import re
from dataclasses import dataclass, field
from typing import Optional

from .models import ValidationResult, Severity


@dataclass
class ContentLine:
    """Parsed iCalendar content line."""
    name: str
    params: dict[str, list[str]] = field(default_factory=dict)
    value: str = ""
    line_number: int = 0
    raw: str = ""


# RFC 5545 §3.1: iana-token / x-name
NAME_RE = re.compile(r'^[A-Za-z0-9-]+$')

# RFC 5545 §3.2: param-name
PARAM_NAME_RE = re.compile(r'^[A-Za-z0-9-]+$')

# Quoted string value
QUOTED_STRING_RE = re.compile(r'^"[^"]*"$')

# SAFE-CHAR / QSAFE-CHAR checks
SAFE_CHAR_RE = re.compile(r'^[\x20\x09\x21\x23-\x2B\x2D-\x39\x3C-\x7E]*$')
QSAFE_CHAR_RE = re.compile(r'^[\x20\x09\x21\x23-\x7E]*$')


def unfold_lines(text: str) -> list[tuple[int, str]]:
    """
    Unfold content lines per RFC 5545 §3.1.
    Returns list of (original_line_number, unfolded_content_line).
    """
    # Normalize line endings to \n for processing
    text = text.replace('\r\n', '\n').replace('\r', '\n')

    raw_lines = text.split('\n')
    result: list[tuple[int, str]] = []
    current_line = ""
    current_line_num = 1

    for i, line in enumerate(raw_lines, start=1):
        if not line and i == len(raw_lines):
            # trailing empty line
            continue
        # Folded continuation: line starts with SPACE or HTAB
        if line and line[0] in (' ', '\t') and current_line:
            current_line += line[1:]  # strip the leading whitespace
        else:
            if current_line:
                result.append((current_line_num, current_line))
            current_line = line
            current_line_num = i

    if current_line:
        result.append((current_line_num, current_line))

    return result


def parse_content_line(raw: str, line_number: int = 0) -> Optional[ContentLine]:
    """Parse a single unfolded content line into name, params, and value."""
    if not raw:
        return None

    # Find the first unquoted colon to split name+params from value
    in_quotes = False
    colon_pos = -1
    for i, ch in enumerate(raw):
        if ch == '"':
            in_quotes = not in_quotes
        elif ch == ':' and not in_quotes:
            colon_pos = i
            break

    if colon_pos == -1:
        return None

    name_params = raw[:colon_pos]
    value = raw[colon_pos + 1:]

    # Split name from params at first semicolon (outside quotes)
    in_quotes = False
    semicolon_pos = -1
    for i, ch in enumerate(name_params):
        if ch == '"':
            in_quotes = not in_quotes
        elif ch == ';' and not in_quotes:
            semicolon_pos = i
            break

    if semicolon_pos == -1:
        name = name_params
        params_str = ""
    else:
        name = name_params[:semicolon_pos]
        params_str = name_params[semicolon_pos + 1:]

    # Parse parameters
    params: dict[str, list[str]] = {}
    if params_str:
        params = _parse_params(params_str)

    return ContentLine(
        name=name.upper(),
        params=params,
        value=value,
        line_number=line_number,
        raw=raw,
    )


def _parse_params(params_str: str) -> dict[str, list[str]]:
    """Parse parameter string into dict of name -> [values]."""
    params: dict[str, list[str]] = {}
    # Split on semicolons not inside quotes
    parts = _split_outside_quotes(params_str, ';')

    for part in parts:
        if '=' not in part:
            continue
        eq_pos = part.index('=')
        pname = part[:eq_pos].upper()
        pvalue_str = part[eq_pos + 1:]
        # Parameter values can be comma-separated
        pvalues = _split_outside_quotes(pvalue_str, ',')
        # Strip quotes from quoted values
        pvalues = [v.strip('"') if v.startswith('"') else v for v in pvalues]
        params[pname] = pvalues

    return params


def _split_outside_quotes(text: str, delimiter: str) -> list[str]:
    """Split text on delimiter, respecting double-quoted strings."""
    parts = []
    current = []
    in_quotes = False
    for ch in text:
        if ch == '"':
            in_quotes = not in_quotes
            current.append(ch)
        elif ch == delimiter and not in_quotes:
            parts.append(''.join(current))
            current = []
        else:
            current.append(ch)
    parts.append(''.join(current))
    return parts


def validate_content_lines(text: str, result: ValidationResult) -> list[ContentLine]:
    """
    Validate and parse all content lines from raw iCalendar text.
    RFC 5545 §3.1
    """
    # Check line endings (RFC 5545 requires CRLF)
    if '\r\n' not in text and '\n' in text:
        result.warning(
            "Content lines SHOULD be delimited by CRLF (\\r\\n), found bare LF.",
            rfc_section="3.1"
        )

    # Check raw line lengths before unfolding (RFC 5545 §3.1: SHOULD <= 75 octets)
    raw_text = text.replace('\r\n', '\n').replace('\r', '\n')
    for i, raw_line in enumerate(raw_text.split('\n'), start=1):
        octets = len(raw_line.encode('utf-8'))
        if octets > 75:
            result.warning(
                f"Content line exceeds 75 octets ({octets} octets). "
                "Lines SHOULD be folded to 75 octets or less.",
                line=i,
                rfc_section="3.1"
            )

    # Unfold and parse
    unfolded = unfold_lines(text)
    content_lines: list[ContentLine] = []

    for line_num, raw in unfolded:
        if not raw.strip():
            continue

        cl = parse_content_line(raw, line_num)
        if cl is None:
            result.error(
                f"Malformed content line: missing colon separator.",
                line=line_num,
                rfc_section="3.1"
            )
            continue

        # Validate property name
        if not NAME_RE.match(cl.name):
            result.error(
                f"Invalid property name '{cl.name}'. "
                "Must be iana-token or x-name (alphanumeric and hyphen).",
                line=line_num,
                property_name=cl.name,
                rfc_section="3.1"
            )

        # Validate parameter names
        for pname in cl.params:
            if not PARAM_NAME_RE.match(pname):
                result.error(
                    f"Invalid parameter name '{pname}'.",
                    line=line_num,
                    property_name=cl.name,
                    rfc_section="3.2"
                )

        content_lines.append(cl)

    return content_lines
