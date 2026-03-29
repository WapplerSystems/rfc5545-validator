"""
RFC 5545 §3.3 - Property Value Data Types.

Validators for all iCalendar value types: BINARY, BOOLEAN, CAL-ADDRESS,
DATE, DATE-TIME, DURATION, FLOAT, INTEGER, PERIOD, RECUR, TEXT, TIME, URI, UTC-OFFSET.
"""

import re
from typing import Optional

# --------------------------------------------------------------------------
# §3.3.1 BINARY - base64 encoded
# --------------------------------------------------------------------------
BINARY_RE = re.compile(r'^[A-Za-z0-9+/\s]+=*\s*$')


def validate_binary(value: str) -> Optional[str]:
    if not BINARY_RE.match(value):
        return "Invalid BINARY value: must be valid base64."
    return None


# --------------------------------------------------------------------------
# §3.3.2 BOOLEAN
# --------------------------------------------------------------------------
def validate_boolean(value: str) -> Optional[str]:
    if value not in ("TRUE", "FALSE"):
        return f"Invalid BOOLEAN value '{value}': must be 'TRUE' or 'FALSE'."
    return None


# --------------------------------------------------------------------------
# §3.3.3 CAL-ADDRESS (URI)
# --------------------------------------------------------------------------
def validate_cal_address(value: str) -> Optional[str]:
    if not value:
        return "CAL-ADDRESS must not be empty."
    # Typically mailto: URI, but any URI is allowed
    if ':' not in value:
        return f"Invalid CAL-ADDRESS '{value}': must be a valid URI."
    return None


# --------------------------------------------------------------------------
# §3.3.4 DATE  -  YYYYMMDD
# --------------------------------------------------------------------------
DATE_RE = re.compile(r'^(\d{4})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])$')


def validate_date(value: str) -> Optional[str]:
    if not DATE_RE.match(value):
        return f"Invalid DATE '{value}': must be YYYYMMDD format."
    return _validate_date_values(value)


def _validate_date_values(value: str) -> Optional[str]:
    """Check that date values are calendar-valid."""
    year, month, day = int(value[:4]), int(value[4:6]), int(value[6:8])
    import calendar
    max_day = calendar.monthrange(year, month)[1]
    if day > max_day:
        return f"Invalid DATE '{value}': day {day} exceeds maximum {max_day} for month {month}."
    return None


# --------------------------------------------------------------------------
# §3.3.5 DATE-TIME  -  YYYYMMDDTHHMMSS[Z] (may have TZID param)
# --------------------------------------------------------------------------
DATETIME_RE = re.compile(
    r'^(\d{4})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])'
    r'T([01]\d|2[0-3])([0-5]\d)([0-5]\d)(Z)?$'
)


def validate_datetime(value: str) -> Optional[str]:
    m = DATETIME_RE.match(value)
    if not m:
        return f"Invalid DATE-TIME '{value}': must be YYYYMMDDTHHMMSS[Z] format."
    date_part = value[:8]
    err = _validate_date_values(date_part)
    if err:
        return err
    return None


def is_utc_datetime(value: str) -> bool:
    """Check if a DATE-TIME value is in UTC (ends with Z)."""
    return value.upper().endswith('Z')


def is_date_only(value: str) -> bool:
    """Check if a value is DATE (no time component) vs DATE-TIME."""
    return 'T' not in value and DATE_RE.match(value) is not None


# --------------------------------------------------------------------------
# §3.3.6 DURATION  -  [+/-]P[W] | [+/-]P[D][T[H][M][S]]
# --------------------------------------------------------------------------
DURATION_RE = re.compile(
    r'^[+-]?P'
    r'(?:'
    r'(\d+)W'                              # weeks
    r'|'
    r'(?:(\d+)D)?'                          # days
    r'(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?'  # time part
    r')$'
)


def validate_duration(value: str) -> Optional[str]:
    if not DURATION_RE.match(value):
        return f"Invalid DURATION '{value}': must match [+/-]P[W] or [+/-]P[D][T[H][M][S]]."
    # Ensure at least one component after P
    after_p = value.lstrip('+-')[1:]  # strip sign and P
    if after_p == '' or after_p == 'T':
        return f"Invalid DURATION '{value}': must have at least one duration component."
    return None


# --------------------------------------------------------------------------
# §3.3.7 FLOAT
# --------------------------------------------------------------------------
FLOAT_RE = re.compile(r'^[+-]?\d+(\.\d+)?$')


def validate_float(value: str) -> Optional[str]:
    if not FLOAT_RE.match(value):
        return f"Invalid FLOAT value '{value}'."
    return None


# --------------------------------------------------------------------------
# §3.3.8 INTEGER
# --------------------------------------------------------------------------
INTEGER_RE = re.compile(r'^[+-]?\d+$')


def validate_integer(value: str) -> Optional[str]:
    if not INTEGER_RE.match(value):
        return f"Invalid INTEGER value '{value}'."
    return None


# --------------------------------------------------------------------------
# §3.3.9 PERIOD  -  date-time "/" date-time  or  date-time "/" duration
# --------------------------------------------------------------------------
def validate_period(value: str) -> Optional[str]:
    if '/' not in value:
        return f"Invalid PERIOD '{value}': must contain '/' separator."
    parts = value.split('/', 1)
    err = validate_datetime(parts[0])
    if err:
        return f"Invalid PERIOD start: {err}"
    # Second part is either date-time or duration
    err_dt = validate_datetime(parts[1])
    err_dur = validate_duration(parts[1])
    if err_dt and err_dur:
        return f"Invalid PERIOD end/duration '{parts[1]}': must be DATE-TIME or DURATION."
    return None


# --------------------------------------------------------------------------
# §3.3.10 RECUR (RRULE value) - validated in rrule.py
# --------------------------------------------------------------------------
def validate_recur(value: str) -> Optional[str]:
    """Basic recurrence rule syntax check. Deep validation in rrule.py."""
    if not value:
        return "RECUR value must not be empty."
    parts = value.split(';')
    has_freq = False
    for part in parts:
        if '=' not in part:
            return f"Invalid RECUR component '{part}': must be NAME=VALUE."
        name = part.split('=', 1)[0].upper()
        if name == 'FREQ':
            has_freq = True
    if not has_freq:
        return "RECUR value must contain FREQ."
    return None


# --------------------------------------------------------------------------
# §3.3.11 TEXT
# --------------------------------------------------------------------------
def validate_text(value: str) -> Optional[str]:
    """TEXT values allow escaped characters: \\, \\; \\, \\n \\N"""
    # Check for invalid escape sequences
    i = 0
    while i < len(value):
        if value[i] == '\\' and i + 1 < len(value):
            next_ch = value[i + 1]
            if next_ch not in ('\\', ';', ',', 'n', 'N'):
                return f"Invalid TEXT escape sequence '\\{next_ch}'. Allowed: \\\\, \\;, \\,, \\n, \\N."
            i += 2
        elif value[i] == '\\' and i + 1 >= len(value):
            return "TEXT value ends with unescaped backslash."
        else:
            i += 1
    return None


# --------------------------------------------------------------------------
# §3.3.12 TIME  -  HHMMSS[Z]
# --------------------------------------------------------------------------
TIME_RE = re.compile(r'^([01]\d|2[0-3])([0-5]\d)([0-5]\d)(Z)?$')


def validate_time(value: str) -> Optional[str]:
    if not TIME_RE.match(value):
        return f"Invalid TIME '{value}': must be HHMMSS[Z] format."
    return None


# --------------------------------------------------------------------------
# §3.3.13 URI
# --------------------------------------------------------------------------
def validate_uri(value: str) -> Optional[str]:
    if not value:
        return "URI must not be empty."
    # Minimal check: must have a scheme
    if ':' not in value or not re.match(r'^[A-Za-z][A-Za-z0-9+\-.]*:', value):
        return f"Invalid URI '{value}': must have a valid scheme."
    return None


# --------------------------------------------------------------------------
# §3.3.14 UTC-OFFSET  -  (+/-)HHMM[SS]
# --------------------------------------------------------------------------
UTCOFFSET_RE = re.compile(r'^[+-]([01]\d|2[0-3])([0-5]\d)([0-5]\d)?$')


def validate_utc_offset(value: str) -> Optional[str]:
    if not UTCOFFSET_RE.match(value):
        return f"Invalid UTC-OFFSET '{value}': must be (+/-)HHMM[SS]."
    # §3.3.14: UTC-OFFSET MUST NOT be +0000 or -0000 for TZOFFSETFROM/TO
    # (that check is done at the property level)
    return None


# --------------------------------------------------------------------------
# §3.3.5 GEO - two FLOAT values separated by semicolon
# --------------------------------------------------------------------------
def validate_geo(value: str) -> Optional[str]:
    parts = value.split(';')
    if len(parts) != 2:
        return f"Invalid GEO value: must be two semicolon-separated FLOAT values (lat;lon)."
    for i, part in enumerate(parts):
        err = validate_float(part)
        if err:
            label = "latitude" if i == 0 else "longitude"
            return f"Invalid GEO {label}: {err}"
    return None


# --------------------------------------------------------------------------
# Dispatcher: validate a value against its declared VALUE type
# --------------------------------------------------------------------------
VALUE_VALIDATORS = {
    "BINARY": validate_binary,
    "BOOLEAN": validate_boolean,
    "CAL-ADDRESS": validate_cal_address,
    "DATE": validate_date,
    "DATE-TIME": validate_datetime,
    "DURATION": validate_duration,
    "FLOAT": validate_float,
    "INTEGER": validate_integer,
    "PERIOD": validate_period,
    "RECUR": validate_recur,
    "TEXT": validate_text,
    "TIME": validate_time,
    "URI": validate_uri,
    "UTC-OFFSET": validate_utc_offset,
}


def validate_value_type(value: str, value_type: str) -> Optional[str]:
    """Validate a property value against the given VALUE type."""
    validator = VALUE_VALIDATORS.get(value_type.upper())
    if validator:
        return validator(value)
    return None
