"""
RFC 5545 Semantic Validation - Cross-property constraints.

Covers:
- Chronological ordering (DTSTART < DTEND, DTSTART < DUE)
- REQUEST-STATUS format (§3.8.8.3)
- RECURRENCE-ID rules (§3.8.4.4)
- EXDATE/RDATE type consistency with DTSTART
- SEQUENCE non-negative (§3.8.7.4)
- Multiple RRULE warning (§3.8.5.3)
- CREATED <= LAST-MODIFIED ordering
- TZID parameter on UTC DATE-TIME (not allowed)
- FREEBUSY period ordering
"""

import re
from typing import Optional

from .content_line import ContentLine
from .models import ValidationResult


def validate_semantics(comp, result: ValidationResult) -> None:
    """Run all semantic validations on a component tree."""
    _validate_chronological_order(comp, result)
    _validate_request_status(comp, result)
    _validate_recurrence_id(comp, result)
    _validate_exdate_rdate_consistency(comp, result)
    _validate_sequence(comp, result)
    _validate_multiple_rrule(comp, result)
    _validate_created_last_modified(comp, result)
    _validate_tzid_on_utc(comp, result)
    _validate_freebusy_periods(comp, result)

    # Recurse
    for sub in comp.subcomponents:
        validate_semantics(sub, result)


# -----------------------------------------------------------------------
# Chronological ordering
# -----------------------------------------------------------------------

def _parse_datetime_sortable(value: str) -> Optional[str]:
    """Return a sortable string from DATE or DATE-TIME value (strip Z)."""
    if not value:
        return None
    return value.rstrip('Z')


def _validate_chronological_order(comp, result: ValidationResult) -> None:
    """Check DTSTART < DTEND, DTSTART < DUE."""
    if comp.name not in ("VEVENT", "VTODO", "VFREEBUSY"):
        return

    dtstart = _find(comp, "DTSTART")
    dtend = _find(comp, "DTEND")
    due = _find(comp, "DUE")

    if dtstart and dtend:
        s = _parse_datetime_sortable(dtstart.value)
        e = _parse_datetime_sortable(dtend.value)
        if s and e and e <= s:
            result.error(
                f"DTEND ({dtend.value}) must be later than DTSTART ({dtstart.value}).",
                component=comp.name,
                property_name="DTEND",
                line=dtend.line_number,
                rfc_section="3.8.2.2"
            )

    if dtstart and due:
        s = _parse_datetime_sortable(dtstart.value)
        d = _parse_datetime_sortable(due.value)
        if s and d and d < s:
            result.error(
                f"DUE ({due.value}) must not be earlier than DTSTART ({dtstart.value}).",
                component=comp.name,
                property_name="DUE",
                line=due.line_number,
                rfc_section="3.8.2.3"
            )


# -----------------------------------------------------------------------
# REQUEST-STATUS format (§3.8.8.3)
# -----------------------------------------------------------------------
# Format: statcode ";" statdesc [";" extdata]
# statcode: hierarchical numeric e.g. 2.0, 3.1.2

REQUEST_STATUS_RE = re.compile(
    r'^(\d+\.\d+(\.\d+)?)'  # statcode
    r';'                      # separator
    r'([^;]*)'               # statdesc (TEXT)
    r'(;.*)?$'               # optional extdata
)


def _validate_request_status(comp, result: ValidationResult) -> None:
    """Validate REQUEST-STATUS format."""
    for p in comp.properties:
        if p.name != "REQUEST-STATUS":
            continue
        if not REQUEST_STATUS_RE.match(p.value):
            result.error(
                f"Invalid REQUEST-STATUS format '{p.value}'. "
                "Must be: statcode;statdesc[;extdata] "
                "(e.g., '2.0;Success' or '3.1;Invalid property name;DTSTART').",
                component=comp.name,
                property_name="REQUEST-STATUS",
                line=p.line_number,
                rfc_section="3.8.8.3"
            )
        else:
            # Validate statcode range (1.x - 4.x are standard)
            m = REQUEST_STATUS_RE.match(p.value)
            if m:
                major = int(m.group(1).split('.')[0])
                if major < 1 or major > 4:
                    result.warning(
                        f"REQUEST-STATUS code {m.group(1)} has non-standard "
                        f"major digit. Standard range is 1.x through 4.x.",
                        component=comp.name,
                        property_name="REQUEST-STATUS",
                        line=p.line_number,
                        rfc_section="3.8.8.3"
                    )


# -----------------------------------------------------------------------
# RECURRENCE-ID rules (§3.8.4.4)
# -----------------------------------------------------------------------

def _validate_recurrence_id(comp, result: ValidationResult) -> None:
    """Validate RECURRENCE-ID constraints."""
    if comp.name not in ("VEVENT", "VTODO", "VJOURNAL"):
        return

    recur_id = _find(comp, "RECURRENCE-ID")
    if not recur_id:
        return

    # RECURRENCE-ID requires UID
    uid = _find(comp, "UID")
    if not uid:
        result.error(
            "Component with RECURRENCE-ID must have UID.",
            component=comp.name,
            property_name="RECURRENCE-ID",
            line=recur_id.line_number,
            rfc_section="3.8.4.4"
        )

    # RECURRENCE-ID type must match DTSTART type of the master
    # (We can only check it matches the DTSTART in this component)
    dtstart = _find(comp, "DTSTART")
    if dtstart:
        start_is_date = _is_date_value(dtstart)
        recur_is_date = _is_date_value(recur_id)
        if start_is_date != recur_is_date:
            result.error(
                "RECURRENCE-ID value type must match DTSTART value type "
                "(both DATE or both DATE-TIME).",
                component=comp.name,
                property_name="RECURRENCE-ID",
                line=recur_id.line_number,
                rfc_section="3.8.4.4"
            )

    # RANGE parameter: only THISANDFUTURE is valid (checked in parameters.py)


# -----------------------------------------------------------------------
# EXDATE/RDATE type consistency with DTSTART
# -----------------------------------------------------------------------

def _validate_exdate_rdate_consistency(comp, result: ValidationResult) -> None:
    """EXDATE and RDATE types should match DTSTART type."""
    if comp.name not in ("VEVENT", "VTODO", "VJOURNAL"):
        return

    dtstart = _find(comp, "DTSTART")
    if not dtstart:
        return

    start_is_date = _is_date_value(dtstart)

    for p in comp.properties:
        if p.name not in ("EXDATE", "RDATE"):
            continue

        prop_is_date = _is_date_value(p)
        # RDATE can also be PERIOD
        if p.name == "RDATE" and "VALUE" in p.params:
            if p.params["VALUE"][0].upper() == "PERIOD":
                if start_is_date:
                    result.error(
                        "RDATE with VALUE=PERIOD not allowed when DTSTART is DATE.",
                        component=comp.name,
                        property_name="RDATE",
                        line=p.line_number,
                        rfc_section="3.8.5.2"
                    )
                continue

        if start_is_date != prop_is_date:
            result.error(
                f"{p.name} value type must match DTSTART value type.",
                component=comp.name,
                property_name=p.name,
                line=p.line_number,
                rfc_section="3.8.5.1" if p.name == "EXDATE" else "3.8.5.2"
            )


# -----------------------------------------------------------------------
# SEQUENCE (§3.8.7.4) - must be non-negative integer
# -----------------------------------------------------------------------

def _validate_sequence(comp, result: ValidationResult) -> None:
    """SEQUENCE must be a non-negative integer."""
    seq = _find(comp, "SEQUENCE")
    if not seq:
        return
    try:
        val = int(seq.value)
        if val < 0:
            result.error(
                f"SEQUENCE must be non-negative, found {val}.",
                component=comp.name,
                property_name="SEQUENCE",
                line=seq.line_number,
                rfc_section="3.8.7.4"
            )
    except ValueError:
        pass  # type validation catches this


# -----------------------------------------------------------------------
# Multiple RRULE (§3.8.5.3)
# -----------------------------------------------------------------------

def _validate_multiple_rrule(comp, result: ValidationResult) -> None:
    """RFC 5545 says RRULE SHOULD NOT occur more than once."""
    if comp.name not in ("VEVENT", "VTODO", "VJOURNAL"):
        return
    rrule_count = sum(1 for p in comp.properties if p.name == "RRULE")
    if rrule_count > 1:
        result.warning(
            f"RRULE appears {rrule_count} times. "
            "RFC 5545 §3.8.5.3 states it SHOULD NOT occur more than once.",
            component=comp.name,
            property_name="RRULE",
            line=comp.start_line,
            rfc_section="3.8.5.3"
        )


# -----------------------------------------------------------------------
# CREATED <= LAST-MODIFIED
# -----------------------------------------------------------------------

def _validate_created_last_modified(comp, result: ValidationResult) -> None:
    """CREATED should not be after LAST-MODIFIED."""
    created = _find(comp, "CREATED")
    last_mod = _find(comp, "LAST-MODIFIED")
    if not created or not last_mod:
        return

    c = _parse_datetime_sortable(created.value)
    l = _parse_datetime_sortable(last_mod.value)
    if c and l and c > l:
        result.warning(
            f"CREATED ({created.value}) is later than LAST-MODIFIED ({last_mod.value}). "
            "This is likely an error.",
            component=comp.name,
            line=created.line_number,
            rfc_section="3.8.7"
        )


# -----------------------------------------------------------------------
# TZID parameter on UTC DATE-TIME (not allowed)
# -----------------------------------------------------------------------

def _validate_tzid_on_utc(comp, result: ValidationResult) -> None:
    """TZID parameter must not appear on UTC DATE-TIME values (ending with Z)."""
    for p in comp.properties:
        if "TZID" in p.params and p.value.endswith('Z'):
            result.error(
                f"TZID parameter must not be used with UTC DATE-TIME "
                f"(value ends with 'Z').",
                component=comp.name,
                property_name=p.name,
                line=p.line_number,
                rfc_section="3.2.19"
            )


# -----------------------------------------------------------------------
# FREEBUSY period ordering (§3.8.2.6)
# -----------------------------------------------------------------------

def _validate_freebusy_periods(comp, result: ValidationResult) -> None:
    """FREEBUSY values should be sorted by start time."""
    if comp.name != "VFREEBUSY":
        return

    for p in comp.properties:
        if p.name != "FREEBUSY":
            continue
        periods = p.value.split(',')
        starts = []
        for period in periods:
            period = period.strip()
            if '/' in period:
                start = period.split('/')[0]
                starts.append(start)
        # Check sorting
        if starts != sorted(starts):
            result.warning(
                "FREEBUSY periods SHOULD be sorted in ascending order by start time.",
                component=comp.name,
                property_name="FREEBUSY",
                line=p.line_number,
                rfc_section="3.8.2.6"
            )


# -----------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------

def _find(comp, name: str) -> Optional[ContentLine]:
    for p in comp.properties:
        if p.name == name:
            return p
    return None


def _is_date_value(cl: ContentLine) -> bool:
    """Check if a content line represents a DATE value."""
    if "VALUE" in cl.params:
        return cl.params["VALUE"][0].upper() == "DATE"
    return 'T' not in cl.value
