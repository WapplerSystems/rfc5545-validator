"""
RFC 5545 §3.3.10 / §3.8.5.3 - Recurrence Rule (RRULE) deep validation.
"""

from typing import Optional

VALID_FREQ = {"SECONDLY", "MINUTELY", "HOURLY", "DAILY", "WEEKLY", "MONTHLY", "YEARLY"}
VALID_WEEKDAYS = {"SU", "MO", "TU", "WE", "TH", "FR", "SA"}

# Parts allowed in RRULE
VALID_PARTS = {
    "FREQ", "UNTIL", "COUNT", "INTERVAL", "BYSECOND", "BYMINUTE",
    "BYHOUR", "BYDAY", "BYMONTHDAY", "BYYEARDAY", "BYWEEKNO",
    "BYMONTH", "BYSETPOS", "WKST",
}


def validate_rrule(value: str, dtstart_is_date: bool = False) -> list[str]:
    """
    Deeply validate an RRULE value.
    Returns list of error messages (empty = valid).
    """
    errors: list[str] = []
    if not value:
        errors.append("RRULE value must not be empty.")
        return errors

    parts_dict: dict[str, str] = {}
    for part in value.split(';'):
        if '=' not in part:
            errors.append(f"Invalid RRULE component '{part}': must be NAME=VALUE.")
            continue
        name, val = part.split('=', 1)
        name = name.upper()
        if name in parts_dict:
            errors.append(f"Duplicate RRULE part '{name}'.")
        if name not in VALID_PARTS:
            if not name.startswith('X-'):
                errors.append(f"Unknown RRULE part '{name}'.")
        parts_dict[name] = val

    # FREQ is required
    if "FREQ" not in parts_dict:
        errors.append("RRULE must contain FREQ.")
        return errors

    freq = parts_dict["FREQ"].upper()
    if freq not in VALID_FREQ:
        errors.append(f"Invalid FREQ value '{freq}'. Must be one of: {', '.join(sorted(VALID_FREQ))}.")

    # UNTIL and COUNT are mutually exclusive (§3.3.10)
    if "UNTIL" in parts_dict and "COUNT" in parts_dict:
        errors.append("RRULE must not contain both UNTIL and COUNT.")

    # INTERVAL must be positive integer
    if "INTERVAL" in parts_dict:
        try:
            interval = int(parts_dict["INTERVAL"])
            if interval < 1:
                errors.append("RRULE INTERVAL must be a positive integer.")
        except ValueError:
            errors.append(f"Invalid RRULE INTERVAL value '{parts_dict['INTERVAL']}'.")

    # COUNT must be positive integer
    if "COUNT" in parts_dict:
        try:
            count = int(parts_dict["COUNT"])
            if count < 1:
                errors.append("RRULE COUNT must be a positive integer.")
        except ValueError:
            errors.append(f"Invalid RRULE COUNT value '{parts_dict['COUNT']}'.")

    # UNTIL type should match DTSTART type
    if "UNTIL" in parts_dict:
        until_val = parts_dict["UNTIL"]
        has_time = 'T' in until_val
        if dtstart_is_date and has_time:
            errors.append("RRULE UNTIL must be DATE when DTSTART is DATE.")
        elif not dtstart_is_date and not has_time:
            errors.append("RRULE UNTIL must be DATE-TIME when DTSTART is DATE-TIME.")
        # If DATE-TIME, UNTIL must be UTC
        if has_time and not until_val.endswith('Z'):
            errors.append("RRULE UNTIL as DATE-TIME must be specified in UTC (ending with 'Z').")

    # BYSECOND: 0-60
    if "BYSECOND" in parts_dict:
        errors.extend(_validate_int_list(parts_dict["BYSECOND"], "BYSECOND", 0, 60))

    # BYMINUTE: 0-59
    if "BYMINUTE" in parts_dict:
        errors.extend(_validate_int_list(parts_dict["BYMINUTE"], "BYMINUTE", 0, 59))

    # BYHOUR: 0-23
    if "BYHOUR" in parts_dict:
        errors.extend(_validate_int_list(parts_dict["BYHOUR"], "BYHOUR", 0, 23))

    # BYDAY: [+/-N]weekday
    if "BYDAY" in parts_dict:
        errors.extend(_validate_byday(parts_dict["BYDAY"], freq))

    # BYMONTHDAY: -31 to -1, 1 to 31
    if "BYMONTHDAY" in parts_dict:
        errors.extend(_validate_int_list(parts_dict["BYMONTHDAY"], "BYMONTHDAY", -31, 31, exclude_zero=True))

    # BYYEARDAY: -366 to -1, 1 to 366
    if "BYYEARDAY" in parts_dict:
        errors.extend(_validate_int_list(parts_dict["BYYEARDAY"], "BYYEARDAY", -366, 366, exclude_zero=True))

    # BYWEEKNO: -53 to -1, 1 to 53
    if "BYWEEKNO" in parts_dict:
        errors.extend(_validate_int_list(parts_dict["BYWEEKNO"], "BYWEEKNO", -53, 53, exclude_zero=True))
        # BYWEEKNO only valid with YEARLY
        if freq != "YEARLY":
            errors.append("BYWEEKNO is only valid with FREQ=YEARLY.")

    # BYMONTH: 1-12
    if "BYMONTH" in parts_dict:
        errors.extend(_validate_int_list(parts_dict["BYMONTH"], "BYMONTH", 1, 12))

    # BYSETPOS: -366 to -1, 1 to 366; requires another BYxxx rule
    if "BYSETPOS" in parts_dict:
        errors.extend(_validate_int_list(parts_dict["BYSETPOS"], "BYSETPOS", -366, 366, exclude_zero=True))
        by_parts = [k for k in parts_dict if k.startswith("BY") and k != "BYSETPOS"]
        if not by_parts:
            errors.append("BYSETPOS requires at least one other BYxxx rule part.")

    # WKST: weekday
    if "WKST" in parts_dict:
        wkst = parts_dict["WKST"].upper()
        if wkst not in VALID_WEEKDAYS:
            errors.append(f"Invalid WKST value '{wkst}'. Must be a weekday abbreviation.")

    return errors


def _validate_int_list(
    value: str, name: str, min_val: int, max_val: int, exclude_zero: bool = False
) -> list[str]:
    """Validate a comma-separated list of integers within a range."""
    errors = []
    for item in value.split(','):
        item = item.strip()
        try:
            n = int(item)
            if exclude_zero and n == 0:
                errors.append(f"RRULE {name} value 0 is not allowed.")
            elif n < min_val or n > max_val:
                errors.append(f"RRULE {name} value {n} out of range [{min_val}..{max_val}].")
        except ValueError:
            errors.append(f"Invalid RRULE {name} value '{item}': must be integer.")
    return errors


BYDAY_RE_PATTERN = r'^([+-]?\d{1,2})?(SU|MO|TU|WE|TH|FR|SA)$'
import re
BYDAY_RE = re.compile(BYDAY_RE_PATTERN, re.IGNORECASE)


def _validate_byday(value: str, freq: str) -> list[str]:
    """Validate BYDAY values like MO, +2TU, -1FR."""
    errors = []
    for item in value.split(','):
        item = item.strip().upper()
        m = BYDAY_RE.match(item)
        if not m:
            errors.append(f"Invalid BYDAY value '{item}'. Expected [+/-N]weekday (e.g., MO, +2TU).")
            continue
        ordinal = m.group(1)
        if ordinal:
            n = int(ordinal)
            if n == 0:
                errors.append(f"BYDAY ordinal 0 is not valid in '{item}'.")
            if abs(n) > 53:
                errors.append(f"BYDAY ordinal {n} out of range in '{item}'.")
            # Ordinal prefix only valid with MONTHLY or YEARLY
            if freq not in ("MONTHLY", "YEARLY"):
                errors.append(
                    f"BYDAY with ordinal prefix ('{item}') is only valid "
                    f"with FREQ=MONTHLY or FREQ=YEARLY, not FREQ={freq}."
                )
    return errors
