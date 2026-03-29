"""
RFC 5545 §3.6 - Component validation.

Validates structural rules: required properties, cardinality, mutual exclusions,
type consistency, sub-component rules, and semantic constraints.
"""

from dataclasses import dataclass, field
from typing import Optional

from .content_line import ContentLine
from .models import ValidationResult
from .properties import (
    COMPONENT_PROPERTIES,
    VALID_SUBCOMPONENTS,
    PROPERTY_DEFAULT_TYPES,
    VALID_STATUS_VALUES,
    VALID_CLASS_VALUES,
    VALID_TRANSP_VALUES,
    VALID_ACTION_VALUES,
)
from .value_types import (
    validate_value_type,
    validate_datetime,
    validate_date,
    validate_duration,
    validate_geo,
    validate_utc_offset,
    is_date_only,
    is_utc_datetime,
)
from .rrule import validate_rrule
from .parameters import validate_parameters


@dataclass
class Component:
    """Parsed iCalendar component."""
    name: str
    properties: list[ContentLine] = field(default_factory=list)
    subcomponents: list["Component"] = field(default_factory=list)
    start_line: int = 0


def build_component_tree(content_lines: list[ContentLine], result: ValidationResult) -> Optional[Component]:
    """
    Build a tree of components from parsed content lines.
    Returns the root VCALENDAR component.
    """
    stack: list[Component] = []
    root: Optional[Component] = None

    for cl in content_lines:
        if cl.name == "BEGIN":
            comp_name = cl.value.upper()
            comp = Component(name=comp_name, start_line=cl.line_number)

            if stack:
                parent = stack[-1]
                valid_subs = VALID_SUBCOMPONENTS.get(parent.name, set())
                # Allow X- components anywhere
                if comp_name not in valid_subs and not comp_name.startswith("X-"):
                    result.error(
                        f"Component {comp_name} is not a valid sub-component of {parent.name}.",
                        line=cl.line_number,
                        component=parent.name,
                        rfc_section="3.6"
                    )
                parent.subcomponents.append(comp)
            else:
                if comp_name != "VCALENDAR":
                    result.error(
                        f"Top-level component must be VCALENDAR, found '{comp_name}'.",
                        line=cl.line_number,
                        rfc_section="3.4"
                    )
                root = comp

            stack.append(comp)

        elif cl.name == "END":
            comp_name = cl.value.upper()
            if not stack:
                result.error(
                    f"Unexpected END:{comp_name} without matching BEGIN.",
                    line=cl.line_number,
                    rfc_section="3.6"
                )
            elif stack[-1].name != comp_name:
                result.error(
                    f"Mismatched END:{comp_name}, expected END:{stack[-1].name}.",
                    line=cl.line_number,
                    component=stack[-1].name,
                    rfc_section="3.6"
                )
                stack.pop()
            else:
                stack.pop()
        else:
            if stack:
                stack[-1].properties.append(cl)
            else:
                result.error(
                    f"Property '{cl.name}' found outside any component.",
                    line=cl.line_number,
                    rfc_section="3.6"
                )

    if stack:
        for comp in stack:
            result.error(
                f"Component {comp.name} opened at line {comp.start_line} was never closed.",
                component=comp.name,
                rfc_section="3.6"
            )

    return root


def validate_component(comp: Component, result: ValidationResult, has_method: bool = False) -> None:
    """Recursively validate a component and its sub-components."""
    # Skip validation for unknown/X- components
    if comp.name.startswith("X-"):
        return

    _validate_property_constraints(comp, result, has_method)
    _validate_property_values(comp, result)
    _validate_semantic_rules(comp, result, has_method)

    # §3.2: Validate parameter values on all properties
    for p in comp.properties:
        if not p.name.startswith("X-"):
            validate_parameters(p, comp.name, result)

    # Recurse into sub-components
    method = has_method
    if comp.name == "VCALENDAR":
        method = any(p.name == "METHOD" for p in comp.properties)

    for sub in comp.subcomponents:
        validate_component(sub, result, has_method=method)


def _validate_property_constraints(comp: Component, result: ValidationResult, has_method: bool) -> None:
    """Check required properties and cardinality (§3.6.*)."""
    constraints = COMPONENT_PROPERTIES.get(comp.name)
    if not constraints:
        return

    # Count occurrences
    prop_counts: dict[str, int] = {}
    for p in comp.properties:
        prop_counts[p.name] = prop_counts.get(p.name, 0) + 1

    # Check required
    for prop_name, constraint in constraints.items():
        if constraint.required and prop_name not in prop_counts:
            # Special case: DTSTART in VEVENT is only required when no METHOD
            if comp.name == "VEVENT" and prop_name == "DTSTART" and has_method:
                continue
            result.error(
                f"Required property {prop_name} is missing.",
                component=comp.name,
                property_name=prop_name,
                line=comp.start_line,
                rfc_section="3.6"
            )

    # Check max cardinality
    for prop_name, count in prop_counts.items():
        if prop_name.startswith("X-"):
            continue  # X-properties always allowed
        constraint = constraints.get(prop_name)
        if constraint and constraint.max_count > 0 and count > constraint.max_count:
            result.error(
                f"Property {prop_name} appears {count} times but maximum is {constraint.max_count}.",
                component=comp.name,
                property_name=prop_name,
                line=comp.start_line,
                rfc_section="3.6"
            )


def _validate_property_values(comp: Component, result: ValidationResult) -> None:
    """Validate individual property values against their types."""
    for p in comp.properties:
        if p.name.startswith("X-"):
            continue

        # Determine value type (explicit VALUE param overrides default)
        value_type = None
        if "VALUE" in p.params:
            value_type = p.params["VALUE"][0].upper()
        else:
            value_type = PROPERTY_DEFAULT_TYPES.get(p.name)

        if not value_type or value_type == "SPECIAL":
            # Handle special cases
            if p.name == "GEO":
                err = validate_geo(p.value)
                if err:
                    result.error(err, line=p.line_number, component=comp.name,
                                 property_name=p.name, rfc_section="3.8.1.6")
            continue

        # For multi-valued properties (comma-separated), validate each
        if p.name in ("CATEGORIES", "RESOURCES") and value_type == "TEXT":
            # These are comma-separated TEXT lists; skip individual validation
            continue

        if p.name in ("EXDATE", "RDATE") and ',' in p.value:
            # Multi-valued date lists
            for val in p.value.split(','):
                val = val.strip()
                err = validate_value_type(val, value_type)
                if err:
                    result.error(err, line=p.line_number, component=comp.name,
                                 property_name=p.name, rfc_section="3.3")
        elif p.name == "FREEBUSY" and ',' in p.value:
            from .value_types import validate_period
            for val in p.value.split(','):
                val = val.strip()
                err = validate_period(val)
                if err:
                    result.error(err, line=p.line_number, component=comp.name,
                                 property_name=p.name, rfc_section="3.3")
        elif p.name == "RRULE":
            # Deep RRULE validation
            dtstart_is_date = _get_dtstart_is_date(comp)
            errors = validate_rrule(p.value, dtstart_is_date=dtstart_is_date)
            for err in errors:
                result.error(err, line=p.line_number, component=comp.name,
                             property_name="RRULE", rfc_section="3.3.10")
        else:
            err = validate_value_type(p.value, value_type)
            if err:
                result.error(err, line=p.line_number, component=comp.name,
                             property_name=p.name, rfc_section="3.3")


def _validate_semantic_rules(comp: Component, result: ValidationResult, has_method: bool) -> None:
    """Validate cross-property semantic constraints."""
    props = {p.name: p for p in comp.properties}
    prop_list = comp.properties

    if comp.name == "VCALENDAR":
        _validate_vcalendar(comp, result)
    elif comp.name == "VEVENT":
        _validate_vevent(comp, props, result, has_method)
    elif comp.name == "VTODO":
        _validate_vtodo(comp, props, result)
    elif comp.name == "VJOURNAL":
        _validate_vjournal(comp, props, result)
    elif comp.name == "VFREEBUSY":
        _validate_vfreebusy(comp, props, result)
    elif comp.name == "VTIMEZONE":
        _validate_vtimezone(comp, result)
    elif comp.name in ("STANDARD", "DAYLIGHT"):
        _validate_tz_observance(comp, props, result)
    elif comp.name == "VALARM":
        _validate_valarm(comp, props, result)


# -----------------------------------------------------------------------
# VCALENDAR §3.4 / §3.6
# -----------------------------------------------------------------------
def _validate_vcalendar(comp: Component, result: ValidationResult) -> None:
    version_prop = _find_prop(comp, "VERSION")
    if version_prop and version_prop.value != "2.0":
        result.error(
            f"VERSION must be '2.0', found '{version_prop.value}'.",
            component="VCALENDAR",
            property_name="VERSION",
            line=version_prop.line_number,
            rfc_section="3.7.4"
        )

    # Must contain at least one calendar component
    real_components = [s for s in comp.subcomponents if s.name in
                       ("VEVENT", "VTODO", "VJOURNAL", "VFREEBUSY", "VTIMEZONE")]
    if not real_components:
        result.error(
            "VCALENDAR must contain at least one calendar component "
            "(VEVENT, VTODO, VJOURNAL, VFREEBUSY, or VTIMEZONE).",
            component="VCALENDAR",
            line=comp.start_line,
            rfc_section="3.6"
        )


# -----------------------------------------------------------------------
# VEVENT §3.6.1
# -----------------------------------------------------------------------
def _validate_vevent(comp: Component, props: dict, result: ValidationResult, has_method: bool) -> None:
    # DTEND and DURATION mutually exclusive
    if "DTEND" in props and "DURATION" in props:
        result.error(
            "VEVENT must not contain both DTEND and DURATION.",
            component="VEVENT",
            line=comp.start_line,
            rfc_section="3.6.1"
        )

    # DTSTART required if no METHOD on VCALENDAR
    if not has_method and "DTSTART" not in props:
        result.error(
            "DTSTART is required in VEVENT when VCALENDAR has no METHOD.",
            component="VEVENT",
            line=comp.start_line,
            rfc_section="3.6.1"
        )

    # Type consistency: DTSTART and DTEND must have same type
    _check_date_type_consistency(comp, "DTSTART", "DTEND", result, "3.6.1")

    # If DTSTART is DATE, DURATION must not have time component
    # (actually this is not strictly required, but DTEND must also be DATE)

    # STATUS values
    _check_status(comp, props, result)

    # TRANSP values
    transp = _find_prop(comp, "TRANSP")
    if transp and transp.value.upper() not in VALID_TRANSP_VALUES:
        result.error(
            f"Invalid TRANSP value '{transp.value}'. Must be OPAQUE or TRANSPARENT.",
            component="VEVENT",
            property_name="TRANSP",
            line=transp.line_number,
            rfc_section="3.8.2.7"
        )

    # CLASS values
    _check_class(comp, props, result)

    # PRIORITY range: 0-9
    _check_priority(comp, props, result)

    # DTSTAMP and CREATED should be UTC
    _check_utc_datetime(comp, "DTSTAMP", result)
    _check_utc_datetime(comp, "CREATED", result)


# -----------------------------------------------------------------------
# VTODO §3.6.2
# -----------------------------------------------------------------------
def _validate_vtodo(comp: Component, props: dict, result: ValidationResult) -> None:
    # DUE and DURATION mutually exclusive
    if "DUE" in props and "DURATION" in props:
        result.error(
            "VTODO must not contain both DUE and DURATION.",
            component="VTODO",
            line=comp.start_line,
            rfc_section="3.6.2"
        )

    # DURATION requires DTSTART
    if "DURATION" in props and "DTSTART" not in props:
        result.error(
            "VTODO with DURATION must also have DTSTART.",
            component="VTODO",
            line=comp.start_line,
            rfc_section="3.6.2"
        )

    # Type consistency DTSTART / DUE
    _check_date_type_consistency(comp, "DTSTART", "DUE", result, "3.6.2")

    # COMPLETED must be DATE-TIME in UTC
    completed = _find_prop(comp, "COMPLETED")
    if completed:
        if not is_utc_datetime(completed.value):
            result.error(
                "COMPLETED must be a DATE-TIME value in UTC.",
                component="VTODO",
                property_name="COMPLETED",
                line=completed.line_number,
                rfc_section="3.8.2.1"
            )

    # PERCENT-COMPLETE: 0-100
    pct = _find_prop(comp, "PERCENT-COMPLETE")
    if pct:
        try:
            val = int(pct.value)
            if not (0 <= val <= 100):
                result.error(
                    f"PERCENT-COMPLETE must be 0-100, found {val}.",
                    component="VTODO",
                    property_name="PERCENT-COMPLETE",
                    line=pct.line_number,
                    rfc_section="3.8.1.8"
                )
        except ValueError:
            pass  # type error caught elsewhere

    _check_status(comp, props, result)
    _check_class(comp, props, result)
    _check_priority(comp, props, result)
    _check_utc_datetime(comp, "DTSTAMP", result)


# -----------------------------------------------------------------------
# VJOURNAL §3.6.3
# -----------------------------------------------------------------------
def _validate_vjournal(comp: Component, props: dict, result: ValidationResult) -> None:
    _check_status(comp, props, result)
    _check_class(comp, props, result)
    _check_utc_datetime(comp, "DTSTAMP", result)


# -----------------------------------------------------------------------
# VFREEBUSY §3.6.4
# -----------------------------------------------------------------------
def _validate_vfreebusy(comp: Component, props: dict, result: ValidationResult) -> None:
    # DTSTART and DTEND must be UTC DATE-TIME
    for pname in ("DTSTART", "DTEND"):
        p = _find_prop(comp, pname)
        if p:
            if is_date_only(p.value):
                result.error(
                    f"{pname} in VFREEBUSY must be DATE-TIME, not DATE.",
                    component="VFREEBUSY",
                    property_name=pname,
                    line=p.line_number,
                    rfc_section="3.6.4"
                )
            elif not is_utc_datetime(p.value):
                result.warning(
                    f"{pname} in VFREEBUSY SHOULD be in UTC.",
                    component="VFREEBUSY",
                    property_name=pname,
                    line=p.line_number,
                    rfc_section="3.6.4"
                )
    _check_utc_datetime(comp, "DTSTAMP", result)


# -----------------------------------------------------------------------
# VTIMEZONE §3.6.5
# -----------------------------------------------------------------------
def _validate_vtimezone(comp: Component, result: ValidationResult) -> None:
    # Must contain at least one STANDARD or DAYLIGHT
    observances = [s for s in comp.subcomponents if s.name in ("STANDARD", "DAYLIGHT")]
    if not observances:
        result.error(
            "VTIMEZONE must contain at least one STANDARD or DAYLIGHT sub-component.",
            component="VTIMEZONE",
            line=comp.start_line,
            rfc_section="3.6.5"
        )


def _validate_tz_observance(comp: Component, props: dict, result: ValidationResult) -> None:
    """Validate STANDARD or DAYLIGHT sub-component."""
    # TZOFFSETFROM and TZOFFSETTO must not be +0000/-0000?
    # Actually RFC 5545 does not forbid zero offset, only the UTC-OFFSET type
    # definition says it "MUST NOT" be -0000. Let's check for that.
    for pname in ("TZOFFSETFROM", "TZOFFSETTO"):
        p = _find_prop(comp, pname)
        if p and p.value in ("-0000", "-000000"):
            result.warning(
                f"{pname} SHOULD NOT use -0000; use +0000 to represent UTC offset zero.",
                component=comp.name,
                property_name=pname,
                line=p.line_number,
                rfc_section="3.3.14"
            )

    # DTSTART in timezone observance must be local time (no Z, no TZID)
    dtstart = _find_prop(comp, "DTSTART")
    if dtstart:
        if dtstart.value.endswith('Z'):
            result.error(
                "DTSTART in STANDARD/DAYLIGHT must be local time (no 'Z' suffix).",
                component=comp.name,
                property_name="DTSTART",
                line=dtstart.line_number,
                rfc_section="3.6.5"
            )
        if "TZID" in dtstart.params:
            result.error(
                "DTSTART in STANDARD/DAYLIGHT must not have TZID parameter.",
                component=comp.name,
                property_name="DTSTART",
                line=dtstart.line_number,
                rfc_section="3.6.5"
            )


# -----------------------------------------------------------------------
# VALARM §3.6.6
# -----------------------------------------------------------------------
def _validate_valarm(comp: Component, props: dict, result: ValidationResult) -> None:
    action_prop = _find_prop(comp, "ACTION")
    if not action_prop:
        return  # required check already done

    action = action_prop.value.upper()

    if action not in VALID_ACTION_VALUES and not action.startswith("X-"):
        result.error(
            f"Invalid ACTION value '{action}'. Must be AUDIO, DISPLAY, or EMAIL.",
            component="VALARM",
            property_name="ACTION",
            line=action_prop.line_number,
            rfc_section="3.8.6.1"
        )
        return

    if action == "AUDIO":
        # Optional: max 1 ATTACH
        attach_count = sum(1 for p in comp.properties if p.name == "ATTACH")
        if attach_count > 1:
            result.error(
                "VALARM with ACTION=AUDIO allows at most one ATTACH.",
                component="VALARM",
                line=comp.start_line,
                rfc_section="3.6.6"
            )

    elif action == "DISPLAY":
        # DESCRIPTION required
        if "DESCRIPTION" not in props:
            result.error(
                "VALARM with ACTION=DISPLAY requires DESCRIPTION.",
                component="VALARM",
                line=comp.start_line,
                rfc_section="3.6.6"
            )

    elif action == "EMAIL":
        # DESCRIPTION and SUMMARY required, at least one ATTENDEE
        if "DESCRIPTION" not in props:
            result.error(
                "VALARM with ACTION=EMAIL requires DESCRIPTION.",
                component="VALARM",
                line=comp.start_line,
                rfc_section="3.6.6"
            )
        if "SUMMARY" not in props:
            result.error(
                "VALARM with ACTION=EMAIL requires SUMMARY.",
                component="VALARM",
                line=comp.start_line,
                rfc_section="3.6.6"
            )
        attendees = [p for p in comp.properties if p.name == "ATTENDEE"]
        if not attendees:
            result.error(
                "VALARM with ACTION=EMAIL requires at least one ATTENDEE.",
                component="VALARM",
                line=comp.start_line,
                rfc_section="3.6.6"
            )

    # DURATION and REPEAT must both be present or both absent
    has_duration = "DURATION" in props
    has_repeat = "REPEAT" in props
    if has_duration != has_repeat:
        result.error(
            "VALARM DURATION and REPEAT must both be present or both absent.",
            component="VALARM",
            line=comp.start_line,
            rfc_section="3.6.6"
        )


# -----------------------------------------------------------------------
# Helper functions
# -----------------------------------------------------------------------
def _find_prop(comp: Component, name: str) -> Optional[ContentLine]:
    """Find first property with given name in component."""
    for p in comp.properties:
        if p.name == name:
            return p
    return None


def _get_dtstart_is_date(comp: Component) -> bool:
    """Check if DTSTART in this component is a DATE value."""
    dtstart = _find_prop(comp, "DTSTART")
    if not dtstart:
        return False
    if "VALUE" in dtstart.params and dtstart.params["VALUE"][0].upper() == "DATE":
        return True
    return is_date_only(dtstart.value)


def _check_date_type_consistency(
    comp: Component, start_name: str, end_name: str,
    result: ValidationResult, section: str
) -> None:
    """Check that two date properties have consistent types (both DATE or both DATE-TIME)."""
    start = _find_prop(comp, start_name)
    end = _find_prop(comp, end_name)
    if not start or not end:
        return

    start_is_date = is_date_only(start.value)
    if "VALUE" in start.params:
        start_is_date = start.params["VALUE"][0].upper() == "DATE"

    end_is_date = is_date_only(end.value)
    if "VALUE" in end.params:
        end_is_date = end.params["VALUE"][0].upper() == "DATE"

    if start_is_date != end_is_date:
        result.error(
            f"{start_name} and {end_name} must have the same value type "
            f"(both DATE or both DATE-TIME).",
            component=comp.name,
            line=end.line_number,
            rfc_section=section
        )


def _check_status(comp: Component, props: dict, result: ValidationResult) -> None:
    """Validate STATUS value for the component type."""
    status = _find_prop(comp, "STATUS")
    if not status:
        return
    valid = VALID_STATUS_VALUES.get(comp.name)
    if valid and status.value.upper() not in valid:
        result.error(
            f"Invalid STATUS '{status.value}' for {comp.name}. "
            f"Valid values: {', '.join(sorted(valid))}.",
            component=comp.name,
            property_name="STATUS",
            line=status.line_number,
            rfc_section="3.8.1.11"
        )


def _check_class(comp: Component, props: dict, result: ValidationResult) -> None:
    """Validate CLASS value."""
    cls = _find_prop(comp, "CLASS")
    if not cls:
        return
    if cls.value.upper() not in VALID_CLASS_VALUES and not cls.value.upper().startswith("X-"):
        result.warning(
            f"Non-standard CLASS value '{cls.value}'. "
            f"Standard values: {', '.join(sorted(VALID_CLASS_VALUES))}.",
            component=comp.name,
            property_name="CLASS",
            line=cls.line_number,
            rfc_section="3.8.1.3"
        )


def _check_priority(comp: Component, props: dict, result: ValidationResult) -> None:
    """Validate PRIORITY range 0-9."""
    prio = _find_prop(comp, "PRIORITY")
    if not prio:
        return
    try:
        val = int(prio.value)
        if not (0 <= val <= 9):
            result.error(
                f"PRIORITY must be 0-9, found {val}.",
                component=comp.name,
                property_name="PRIORITY",
                line=prio.line_number,
                rfc_section="3.8.1.9"
            )
    except ValueError:
        pass  # type error caught elsewhere


def _check_utc_datetime(comp: Component, prop_name: str, result: ValidationResult) -> None:
    """Check that a property value is UTC DATE-TIME."""
    p = _find_prop(comp, prop_name)
    if not p:
        return
    if not is_utc_datetime(p.value):
        result.warning(
            f"{prop_name} SHOULD be in UTC (ending with 'Z').",
            component=comp.name,
            property_name=prop_name,
            line=p.line_number,
            rfc_section="3.8.7"
        )
