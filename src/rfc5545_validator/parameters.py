"""
RFC 5545 §3.2 - Property Parameter validation.

Validates parameter values for ALTREP, CN, CUTYPE, DELEGATED-FROM/TO, DIR,
ENCODING, FBTYPE, FMTTYPE, LANGUAGE, MEMBER, PARTSTAT, RANGE, RELATED,
RELTYPE, ROLE, RSVP, SENT-BY, VALUE, and X- parameters.
"""

from typing import Optional
from .content_line import ContentLine
from .models import ValidationResult

# §3.2.3 CUTYPE
VALID_CUTYPE = {"INDIVIDUAL", "GROUP", "RESOURCE", "ROOM", "UNKNOWN"}

# §3.2.9 FBTYPE
VALID_FBTYPE = {"FREE", "BUSY", "BUSY-UNAVAILABLE", "BUSY-TENTATIVE"}

# §3.2.10 FMTTYPE - should be a MIME type (type/subtype)
import re
FMTTYPE_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9!#$&\-^_]*/'
                         r'[A-Za-z0-9][A-Za-z0-9!#$&\-^_.+]*$')

# §3.2.12 LANGUAGE - RFC 5646 language tag (simplified check)
LANGUAGE_RE = re.compile(r'^[a-zA-Z]{2,8}(-[a-zA-Z0-9]{1,8})*$')

# §3.2.15 PARTSTAT per component type
VALID_PARTSTAT: dict[str, set[str]] = {
    "VEVENT": {"NEEDS-ACTION", "ACCEPTED", "DECLINED", "TENTATIVE", "DELEGATED"},
    "VTODO": {"NEEDS-ACTION", "ACCEPTED", "DECLINED", "TENTATIVE",
              "DELEGATED", "COMPLETED", "IN-PROCESS"},
    "VJOURNAL": {"NEEDS-ACTION", "ACCEPTED", "DECLINED"},
    "VFREEBUSY": {"NEEDS-ACTION", "ACCEPTED", "DECLINED"},
}

# §3.2.16 RANGE
VALID_RANGE = {"THISANDFUTURE"}

# §3.2.17 RELATED
VALID_RELATED = {"START", "END"}

# §3.2.18 RELTYPE
VALID_RELTYPE = {"PARENT", "CHILD", "SIBLING"}

# §3.2.19 ROLE
VALID_ROLE = {"CHAIR", "REQ-PARTICIPANT", "OPT-PARTICIPANT", "NON-PARTICIPANT"}

# §3.2.20 RSVP
VALID_RSVP = {"TRUE", "FALSE"}

# §3.2.6 ENCODING
VALID_ENCODING = {"8BIT", "BASE64"}

# §3.2.22 VALUE types
VALID_VALUE_TYPES = {
    "BINARY", "BOOLEAN", "CAL-ADDRESS", "DATE", "DATE-TIME",
    "DURATION", "FLOAT", "INTEGER", "PERIOD", "RECUR",
    "TEXT", "TIME", "URI", "UTC-OFFSET",
}

# Allowed VALUE overrides per property (§3.7/§3.8)
ALLOWED_VALUE_OVERRIDES: dict[str, set[str]] = {
    "DTSTART":       {"DATE", "DATE-TIME"},
    "DTEND":         {"DATE", "DATE-TIME"},
    "DUE":           {"DATE", "DATE-TIME"},
    "EXDATE":        {"DATE", "DATE-TIME"},
    "RDATE":         {"DATE", "DATE-TIME", "PERIOD"},
    "RECURRENCE-ID": {"DATE", "DATE-TIME"},
    "TRIGGER":       {"DURATION", "DATE-TIME"},
    "ATTACH":        {"URI", "BINARY"},
    "COMPLETED":     {"DATE-TIME"},
    "CREATED":       {"DATE-TIME"},
    "DTSTAMP":       {"DATE-TIME"},
    "LAST-MODIFIED": {"DATE-TIME"},
    "FREEBUSY":      {"PERIOD"},
}


def validate_parameters(cl: ContentLine, component_name: str,
                        result: ValidationResult) -> None:
    """Validate all parameters on a content line."""
    for pname, pvalues in cl.params.items():
        # X- parameters are always allowed
        if pname.startswith("X-"):
            continue

        for pval in pvalues:
            _validate_single_param(pname, pval, cl, component_name, result)


def _validate_single_param(pname: str, pval: str, cl: ContentLine,
                           component_name: str, result: ValidationResult) -> None:
    """Validate a single parameter value."""

    # §3.2.1 ALTREP - must be a quoted URI
    if pname == "ALTREP":
        if not pval or ':' not in pval:
            result.warning(
                f"ALTREP parameter should be a valid URI, got '{pval}'.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.1"
            )

    # §3.2.2 CN - any text, no validation needed

    # §3.2.3 CUTYPE
    elif pname == "CUTYPE":
        val = pval.upper()
        if val not in VALID_CUTYPE and not val.startswith("X-"):
            result.warning(
                f"Non-standard CUTYPE value '{pval}'. "
                f"Standard values: {', '.join(sorted(VALID_CUTYPE))}.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.3"
            )

    # §3.2.4 DELEGATED-FROM / §3.2.5 DELEGATED-TO - must be CAL-ADDRESS
    elif pname in ("DELEGATED-FROM", "DELEGATED-TO"):
        if not pval or ':' not in pval:
            result.warning(
                f"{pname} should be a valid CAL-ADDRESS (URI), got '{pval}'.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.4" if pname == "DELEGATED-FROM" else "3.2.5"
            )

    # §3.2.6 DIR - must be a quoted URI
    elif pname == "DIR":
        if not pval or ':' not in pval:
            result.warning(
                f"DIR parameter should be a valid URI, got '{pval}'.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.6"
            )

    # §3.2.7 ENCODING
    elif pname == "ENCODING":
        val = pval.upper()
        if val not in VALID_ENCODING:
            result.error(
                f"Invalid ENCODING value '{pval}'. Must be 8BIT or BASE64.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.7"
            )
        # ENCODING=BASE64 requires VALUE=BINARY
        if val == "BASE64":
            value_param = cl.params.get("VALUE", [])
            if not value_param or value_param[0].upper() != "BINARY":
                result.warning(
                    "ENCODING=BASE64 should be used with VALUE=BINARY.",
                    line=cl.line_number,
                    property_name=cl.name,
                    component=component_name,
                    rfc_section="3.2.7"
                )

    # §3.2.8 FBTYPE
    elif pname == "FBTYPE":
        val = pval.upper()
        if val not in VALID_FBTYPE and not val.startswith("X-"):
            result.warning(
                f"Non-standard FBTYPE value '{pval}'. "
                f"Standard values: {', '.join(sorted(VALID_FBTYPE))}.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.8"
            )

    # §3.2.10 FMTTYPE
    elif pname == "FMTTYPE":
        if not FMTTYPE_RE.match(pval):
            result.warning(
                f"FMTTYPE should be a valid MIME type (type/subtype), got '{pval}'.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.10"
            )

    # §3.2.12 LANGUAGE
    elif pname == "LANGUAGE":
        if not LANGUAGE_RE.match(pval):
            result.warning(
                f"LANGUAGE should be a valid RFC 5646 language tag, got '{pval}'.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.12"
            )

    # §3.2.13 MEMBER - list of CAL-ADDRESSes
    elif pname == "MEMBER":
        if not pval or ':' not in pval:
            result.warning(
                f"MEMBER should be a valid CAL-ADDRESS (URI), got '{pval}'.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.13"
            )

    # §3.2.15 PARTSTAT
    elif pname == "PARTSTAT":
        val = pval.upper()
        valid_for_comp = VALID_PARTSTAT.get(component_name)
        if valid_for_comp:
            if val not in valid_for_comp and not val.startswith("X-"):
                result.warning(
                    f"Non-standard PARTSTAT '{pval}' for {component_name}. "
                    f"Valid: {', '.join(sorted(valid_for_comp))}.",
                    line=cl.line_number,
                    property_name=cl.name,
                    component=component_name,
                    rfc_section="3.2.15"
                )

    # §3.2.16 RANGE
    elif pname == "RANGE":
        val = pval.upper()
        if val not in VALID_RANGE:
            result.error(
                f"Invalid RANGE value '{pval}'. Must be THISANDFUTURE.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.16"
            )

    # §3.2.17 RELATED
    elif pname == "RELATED":
        val = pval.upper()
        if val not in VALID_RELATED:
            result.error(
                f"Invalid RELATED value '{pval}'. Must be START or END.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.17"
            )

    # §3.2.18 RELTYPE
    elif pname == "RELTYPE":
        val = pval.upper()
        if val not in VALID_RELTYPE and not val.startswith("X-"):
            result.warning(
                f"Non-standard RELTYPE '{pval}'. "
                f"Standard values: {', '.join(sorted(VALID_RELTYPE))}.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.18"
            )

    # §3.2.19 ROLE
    elif pname == "ROLE":
        val = pval.upper()
        if val not in VALID_ROLE and not val.startswith("X-"):
            result.warning(
                f"Non-standard ROLE '{pval}'. "
                f"Standard values: {', '.join(sorted(VALID_ROLE))}.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.19"
            )

    # §3.2.20 RSVP
    elif pname == "RSVP":
        val = pval.upper()
        if val not in VALID_RSVP:
            result.error(
                f"Invalid RSVP value '{pval}'. Must be TRUE or FALSE.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.20"
            )

    # §3.2.21 SENT-BY - must be a CAL-ADDRESS
    elif pname == "SENT-BY":
        if not pval or ':' not in pval:
            result.warning(
                f"SENT-BY should be a valid CAL-ADDRESS (URI), got '{pval}'.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.21"
            )

    # §3.2.22 VALUE
    elif pname == "VALUE":
        val = pval.upper()
        if val not in VALID_VALUE_TYPES and not val.startswith("X-"):
            result.error(
                f"Invalid VALUE type '{pval}'. Must be one of: "
                f"{', '.join(sorted(VALID_VALUE_TYPES))}.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.22"
            )
        # Check if VALUE override is allowed for this property
        allowed = ALLOWED_VALUE_OVERRIDES.get(cl.name)
        if allowed and val not in allowed:
            result.error(
                f"VALUE={val} is not allowed for {cl.name}. "
                f"Allowed: {', '.join(sorted(allowed))}.",
                line=cl.line_number,
                property_name=cl.name,
                component=component_name,
                rfc_section="3.2.22"
            )

    # §3.2.14 TZID - validated at cross-component level (timezone refs)
    # No additional check needed here
