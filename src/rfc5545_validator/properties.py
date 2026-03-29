"""
RFC 5545 §3.7/§3.8 - Property definitions and constraints per component.

Defines which properties are required, optional, and their cardinality for
each iCalendar component type.
"""

from dataclasses import dataclass, field
from typing import Optional

# --------------------------------------------------------------------------
# Default value types for each property (RFC 5545 §3.7, §3.8)
# --------------------------------------------------------------------------
PROPERTY_DEFAULT_TYPES: dict[str, str] = {
    # Calendar properties (§3.7)
    "CALSCALE": "TEXT",
    "METHOD": "TEXT",
    "PRODID": "TEXT",
    "VERSION": "TEXT",
    # Descriptive (§3.8.1)
    "ATTACH": "URI",        # or BINARY with ENCODING=BASE64
    "CATEGORIES": "TEXT",
    "CLASS": "TEXT",
    "COMMENT": "TEXT",
    "DESCRIPTION": "TEXT",
    "GEO": "SPECIAL",       # two FLOAT semicolon-separated
    "LOCATION": "TEXT",
    "PERCENT-COMPLETE": "INTEGER",
    "PRIORITY": "INTEGER",
    "RESOURCES": "TEXT",
    "STATUS": "TEXT",
    "SUMMARY": "TEXT",
    # Date and Time (§3.8.2)
    "COMPLETED": "DATE-TIME",
    "DTEND": "DATE-TIME",    # or DATE
    "DUE": "DATE-TIME",      # or DATE
    "DTSTART": "DATE-TIME",  # or DATE
    "DURATION": "DURATION",
    "FREEBUSY": "PERIOD",
    "TRANSP": "TEXT",
    # Timezone (§3.8.3)
    "TZID": "TEXT",
    "TZNAME": "TEXT",
    "TZOFFSETFROM": "UTC-OFFSET",
    "TZOFFSETTO": "UTC-OFFSET",
    "TZURL": "URI",
    # Relationship (§3.8.4)
    "ATTENDEE": "CAL-ADDRESS",
    "CONTACT": "TEXT",
    "ORGANIZER": "CAL-ADDRESS",
    "RECURRENCE-ID": "DATE-TIME",  # or DATE
    "RELATED-TO": "TEXT",
    "URL": "URI",
    "UID": "TEXT",
    # Recurrence (§3.8.5)
    "EXDATE": "DATE-TIME",    # or DATE
    "RDATE": "DATE-TIME",     # or DATE or PERIOD
    "RRULE": "RECUR",
    # Alarm (§3.8.6)
    "ACTION": "TEXT",
    "REPEAT": "INTEGER",
    "TRIGGER": "DURATION",    # or DATE-TIME with VALUE=DATE-TIME
    # Change Management (§3.8.7)
    "CREATED": "DATE-TIME",
    "DTSTAMP": "DATE-TIME",
    "LAST-MODIFIED": "DATE-TIME",
    "SEQUENCE": "INTEGER",
    # Miscellaneous (§3.8.8)
    "REQUEST-STATUS": "TEXT",
}

# Valid values for specific properties
VALID_STATUS_VALUES: dict[str, set[str]] = {
    "VEVENT": {"TENTATIVE", "CONFIRMED", "CANCELLED"},
    "VTODO": {"NEEDS-ACTION", "COMPLETED", "IN-PROCESS", "CANCELLED"},
    "VJOURNAL": {"DRAFT", "FINAL", "CANCELLED"},
}

VALID_CLASS_VALUES = {"PUBLIC", "PRIVATE", "CONFIDENTIAL"}
VALID_TRANSP_VALUES = {"OPAQUE", "TRANSPARENT"}
VALID_ACTION_VALUES = {"AUDIO", "DISPLAY", "EMAIL"}

# Valid parameters per property (§3.2)
VALID_PARAMS: dict[str, set[str]] = {
    "CALSCALE": set(),
    "METHOD": set(),
    "PRODID": set(),
    "VERSION": set(),
    "ATTACH": {"FMTTYPE", "VALUE", "ENCODING"},
    "CATEGORIES": {"LANGUAGE"},
    "CLASS": set(),
    "COMMENT": {"ALTREP", "LANGUAGE"},
    "DESCRIPTION": {"ALTREP", "LANGUAGE"},
    "GEO": set(),
    "LOCATION": {"ALTREP", "LANGUAGE"},
    "PERCENT-COMPLETE": set(),
    "PRIORITY": set(),
    "RESOURCES": {"ALTREP", "LANGUAGE"},
    "STATUS": set(),
    "SUMMARY": {"ALTREP", "LANGUAGE"},
    "COMPLETED": set(),
    "DTEND": {"VALUE", "TZID"},
    "DUE": {"VALUE", "TZID"},
    "DTSTART": {"VALUE", "TZID"},
    "DURATION": set(),
    "FREEBUSY": {"FBTYPE"},
    "TRANSP": set(),
    "TZID": set(),
    "TZNAME": {"LANGUAGE"},
    "TZOFFSETFROM": set(),
    "TZOFFSETTO": set(),
    "TZURL": set(),
    "ATTENDEE": {"CUTYPE", "MEMBER", "ROLE", "PARTSTAT", "RSVP", "DELEGATED-TO",
                 "DELEGATED-FROM", "SENT-BY", "CN", "DIR", "LANGUAGE"},
    "CONTACT": {"ALTREP", "LANGUAGE"},
    "ORGANIZER": {"CN", "DIR", "SENT-BY", "LANGUAGE"},
    "RECURRENCE-ID": {"VALUE", "TZID", "RANGE"},
    "RELATED-TO": {"RELTYPE"},
    "URL": set(),
    "UID": set(),
    "EXDATE": {"VALUE", "TZID"},
    "RDATE": {"VALUE", "TZID"},
    "RRULE": set(),
    "ACTION": set(),
    "REPEAT": set(),
    "TRIGGER": {"VALUE", "RELATED"},
    "CREATED": set(),
    "DTSTAMP": set(),
    "LAST-MODIFIED": set(),
    "SEQUENCE": set(),
    "REQUEST-STATUS": {"LANGUAGE"},
}


# --------------------------------------------------------------------------
# Cardinality per component: 0 = not allowed, 1 = max once, -1 = unlimited
# "R" prefix = required
# --------------------------------------------------------------------------
@dataclass
class PropertyConstraint:
    """Constraint for a property within a component."""
    required: bool = False
    max_count: int = -1  # -1 = unlimited, 1 = at most once


# Component property rules derived from RFC 5545 §3.6.*
COMPONENT_PROPERTIES: dict[str, dict[str, PropertyConstraint]] = {
    # ---------------------------------------------------------------
    # §3.6 VCALENDAR
    # ---------------------------------------------------------------
    "VCALENDAR": {
        "PRODID":   PropertyConstraint(required=True, max_count=1),
        "VERSION":  PropertyConstraint(required=True, max_count=1),
        "CALSCALE": PropertyConstraint(max_count=1),
        "METHOD":   PropertyConstraint(max_count=1),
    },

    # ---------------------------------------------------------------
    # §3.6.1 VEVENT
    # ---------------------------------------------------------------
    "VEVENT": {
        "DTSTAMP":       PropertyConstraint(required=True, max_count=1),
        "UID":           PropertyConstraint(required=True, max_count=1),
        "DTSTART":       PropertyConstraint(max_count=1),  # conditionally required
        "CLASS":         PropertyConstraint(max_count=1),
        "CREATED":       PropertyConstraint(max_count=1),
        "DESCRIPTION":   PropertyConstraint(max_count=1),
        "GEO":           PropertyConstraint(max_count=1),
        "LAST-MODIFIED": PropertyConstraint(max_count=1),
        "LOCATION":      PropertyConstraint(max_count=1),
        "ORGANIZER":     PropertyConstraint(max_count=1),
        "PRIORITY":      PropertyConstraint(max_count=1),
        "SEQUENCE":      PropertyConstraint(max_count=1),
        "STATUS":        PropertyConstraint(max_count=1),
        "SUMMARY":       PropertyConstraint(max_count=1),
        "TRANSP":        PropertyConstraint(max_count=1),
        "URL":           PropertyConstraint(max_count=1),
        "RECURRENCE-ID": PropertyConstraint(max_count=1),
        "DTEND":         PropertyConstraint(max_count=1),
        "DURATION":      PropertyConstraint(max_count=1),
        # Multi-allowed
        "RRULE":         PropertyConstraint(max_count=-1),
        "ATTACH":        PropertyConstraint(max_count=-1),
        "ATTENDEE":      PropertyConstraint(max_count=-1),
        "CATEGORIES":    PropertyConstraint(max_count=-1),
        "COMMENT":       PropertyConstraint(max_count=-1),
        "CONTACT":       PropertyConstraint(max_count=-1),
        "EXDATE":        PropertyConstraint(max_count=-1),
        "RDATE":         PropertyConstraint(max_count=-1),
        "RELATED-TO":    PropertyConstraint(max_count=-1),
        "RESOURCES":     PropertyConstraint(max_count=-1),
        "REQUEST-STATUS": PropertyConstraint(max_count=-1),
    },

    # ---------------------------------------------------------------
    # §3.6.2 VTODO
    # ---------------------------------------------------------------
    "VTODO": {
        "DTSTAMP":       PropertyConstraint(required=True, max_count=1),
        "UID":           PropertyConstraint(required=True, max_count=1),
        "CLASS":         PropertyConstraint(max_count=1),
        "COMPLETED":     PropertyConstraint(max_count=1),
        "CREATED":       PropertyConstraint(max_count=1),
        "DESCRIPTION":   PropertyConstraint(max_count=1),
        "DTSTART":       PropertyConstraint(max_count=1),
        "GEO":           PropertyConstraint(max_count=1),
        "LAST-MODIFIED": PropertyConstraint(max_count=1),
        "LOCATION":      PropertyConstraint(max_count=1),
        "ORGANIZER":     PropertyConstraint(max_count=1),
        "PERCENT-COMPLETE": PropertyConstraint(max_count=1),
        "PRIORITY":      PropertyConstraint(max_count=1),
        "RECURRENCE-ID": PropertyConstraint(max_count=1),
        "SEQUENCE":      PropertyConstraint(max_count=1),
        "STATUS":        PropertyConstraint(max_count=1),
        "SUMMARY":       PropertyConstraint(max_count=1),
        "URL":           PropertyConstraint(max_count=1),
        "DUE":           PropertyConstraint(max_count=1),
        "DURATION":      PropertyConstraint(max_count=1),
        # Multi-allowed
        "RRULE":         PropertyConstraint(max_count=-1),
        "ATTACH":        PropertyConstraint(max_count=-1),
        "ATTENDEE":      PropertyConstraint(max_count=-1),
        "CATEGORIES":    PropertyConstraint(max_count=-1),
        "COMMENT":       PropertyConstraint(max_count=-1),
        "CONTACT":       PropertyConstraint(max_count=-1),
        "EXDATE":        PropertyConstraint(max_count=-1),
        "RDATE":         PropertyConstraint(max_count=-1),
        "RELATED-TO":    PropertyConstraint(max_count=-1),
        "RESOURCES":     PropertyConstraint(max_count=-1),
        "REQUEST-STATUS": PropertyConstraint(max_count=-1),
    },

    # ---------------------------------------------------------------
    # §3.6.3 VJOURNAL
    # ---------------------------------------------------------------
    "VJOURNAL": {
        "DTSTAMP":       PropertyConstraint(required=True, max_count=1),
        "UID":           PropertyConstraint(required=True, max_count=1),
        "CLASS":         PropertyConstraint(max_count=1),
        "CREATED":       PropertyConstraint(max_count=1),
        "DTSTART":       PropertyConstraint(max_count=1),
        "LAST-MODIFIED": PropertyConstraint(max_count=1),
        "ORGANIZER":     PropertyConstraint(max_count=1),
        "RECURRENCE-ID": PropertyConstraint(max_count=1),
        "SEQUENCE":      PropertyConstraint(max_count=1),
        "STATUS":        PropertyConstraint(max_count=1),
        "SUMMARY":       PropertyConstraint(max_count=1),
        "URL":           PropertyConstraint(max_count=1),
        # Multi-allowed
        "RRULE":         PropertyConstraint(max_count=-1),
        "ATTACH":        PropertyConstraint(max_count=-1),
        "ATTENDEE":      PropertyConstraint(max_count=-1),
        "CATEGORIES":    PropertyConstraint(max_count=-1),
        "COMMENT":       PropertyConstraint(max_count=-1),
        "CONTACT":       PropertyConstraint(max_count=-1),
        "DESCRIPTION":   PropertyConstraint(max_count=-1),
        "EXDATE":        PropertyConstraint(max_count=-1),
        "RDATE":         PropertyConstraint(max_count=-1),
        "RELATED-TO":    PropertyConstraint(max_count=-1),
        "REQUEST-STATUS": PropertyConstraint(max_count=-1),
    },

    # ---------------------------------------------------------------
    # §3.6.4 VFREEBUSY
    # ---------------------------------------------------------------
    "VFREEBUSY": {
        "DTSTAMP":   PropertyConstraint(required=True, max_count=1),
        "UID":       PropertyConstraint(required=True, max_count=1),
        "CONTACT":   PropertyConstraint(max_count=1),
        "DTSTART":   PropertyConstraint(max_count=1),
        "DTEND":     PropertyConstraint(max_count=1),
        "ORGANIZER": PropertyConstraint(max_count=1),
        "URL":       PropertyConstraint(max_count=1),
        # Multi
        "ATTENDEE":  PropertyConstraint(max_count=-1),
        "COMMENT":   PropertyConstraint(max_count=-1),
        "FREEBUSY":  PropertyConstraint(max_count=-1),
        "REQUEST-STATUS": PropertyConstraint(max_count=-1),
    },

    # ---------------------------------------------------------------
    # §3.6.5 VTIMEZONE
    # ---------------------------------------------------------------
    "VTIMEZONE": {
        "TZID":          PropertyConstraint(required=True, max_count=1),
        "LAST-MODIFIED": PropertyConstraint(max_count=1),
        "TZURL":         PropertyConstraint(max_count=1),
    },

    # ---------------------------------------------------------------
    # §3.6.5 STANDARD / DAYLIGHT (sub-components of VTIMEZONE)
    # ---------------------------------------------------------------
    "STANDARD": {
        "DTSTART":      PropertyConstraint(required=True, max_count=1),
        "TZOFFSETFROM": PropertyConstraint(required=True, max_count=1),
        "TZOFFSETTO":   PropertyConstraint(required=True, max_count=1),
        # Multi
        "COMMENT":      PropertyConstraint(max_count=-1),
        "RDATE":        PropertyConstraint(max_count=-1),
        "RRULE":        PropertyConstraint(max_count=-1),
        "TZNAME":       PropertyConstraint(max_count=-1),
    },

    "DAYLIGHT": {
        "DTSTART":      PropertyConstraint(required=True, max_count=1),
        "TZOFFSETFROM": PropertyConstraint(required=True, max_count=1),
        "TZOFFSETTO":   PropertyConstraint(required=True, max_count=1),
        # Multi
        "COMMENT":      PropertyConstraint(max_count=-1),
        "RDATE":        PropertyConstraint(max_count=-1),
        "RRULE":        PropertyConstraint(max_count=-1),
        "TZNAME":       PropertyConstraint(max_count=-1),
    },

    # ---------------------------------------------------------------
    # §3.6.6 VALARM
    # ---------------------------------------------------------------
    "VALARM": {
        "ACTION":  PropertyConstraint(required=True, max_count=1),
        "TRIGGER": PropertyConstraint(required=True, max_count=1),
        # Other properties depend on ACTION value; checked at validation time
        "DESCRIPTION": PropertyConstraint(max_count=1),
        "SUMMARY":     PropertyConstraint(max_count=1),
        "DURATION":    PropertyConstraint(max_count=1),
        "REPEAT":      PropertyConstraint(max_count=1),
        "ATTACH":      PropertyConstraint(max_count=-1),
        "ATTENDEE":    PropertyConstraint(max_count=-1),
    },
}

# Which components can be nested inside which
VALID_SUBCOMPONENTS: dict[str, set[str]] = {
    "VCALENDAR": {"VEVENT", "VTODO", "VJOURNAL", "VFREEBUSY", "VTIMEZONE"},
    "VEVENT":    {"VALARM"},
    "VTODO":     {"VALARM"},
    "VTIMEZONE": {"STANDARD", "DAYLIGHT"},
    "VJOURNAL":  set(),
    "VFREEBUSY": set(),
    "VALARM":    set(),
    "STANDARD":  set(),
    "DAYLIGHT":  set(),
}
