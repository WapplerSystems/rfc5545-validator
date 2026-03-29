"""
RFC 5545 iCalendar Validator - Core data models.

Defines the data structures used throughout the validator:
- Severity: Issue severity level enum
- ValidationIssue: A single validation finding
- ValidationResult: Container for all findings from a validation run
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Severity(Enum):
    """Severity level for a validation issue."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationIssue:
    """A single validation finding."""
    severity: Severity
    message: str
    line: Optional[int] = None
    component: Optional[str] = None
    property_name: Optional[str] = None
    rfc_section: Optional[str] = None

    def __str__(self) -> str:
        parts = [f"[{self.severity.value.upper()}]"]
        if self.line is not None:
            parts.append(f"Line {self.line}")
        if self.component:
            parts.append(f"[{self.component}]")
        if self.property_name:
            parts.append(f"({self.property_name})")
        if self.rfc_section:
            parts.append(f"(RFC 5545 §{self.rfc_section})")
        parts.append(self.message)
        return " ".join(parts)


class ValidationResult:
    """Container for all findings from a validation run."""

    def __init__(self) -> None:
        self.issues: list[ValidationIssue] = []

    def error(
        self,
        message: str,
        *,
        line: Optional[int] = None,
        component: Optional[str] = None,
        property_name: Optional[str] = None,
        rfc_section: Optional[str] = None,
    ) -> None:
        self.issues.append(ValidationIssue(
            severity=Severity.ERROR,
            message=message,
            line=line,
            component=component,
            property_name=property_name,
            rfc_section=rfc_section,
        ))

    def warning(
        self,
        message: str,
        *,
        line: Optional[int] = None,
        component: Optional[str] = None,
        property_name: Optional[str] = None,
        rfc_section: Optional[str] = None,
    ) -> None:
        self.issues.append(ValidationIssue(
            severity=Severity.WARNING,
            message=message,
            line=line,
            component=component,
            property_name=property_name,
            rfc_section=rfc_section,
        ))

    def info(
        self,
        message: str,
        *,
        line: Optional[int] = None,
        component: Optional[str] = None,
        property_name: Optional[str] = None,
        rfc_section: Optional[str] = None,
    ) -> None:
        self.issues.append(ValidationIssue(
            severity=Severity.INFO,
            message=message,
            line=line,
            component=component,
            property_name=property_name,
            rfc_section=rfc_section,
        ))

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == Severity.ERROR]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == Severity.WARNING]

    @property
    def infos(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == Severity.INFO]

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0

    def summary(self) -> str:
        return (
            f"{len(self.errors)} error(s), "
            f"{len(self.warnings)} warning(s), "
            f"{len(self.infos)} info(s)"
        )

    def __iter__(self):
        return iter(self.issues)

    def __len__(self) -> int:
        return len(self.issues)

    def __str__(self) -> str:
        if not self.issues:
            return "No issues"
        return self.summary()
