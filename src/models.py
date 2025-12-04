"""Data models for bug tracking and analysis."""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from enum import Enum


class Severity(str, Enum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    TRIVIAL = "Trivial"


class Status(str, Enum):
    OPEN = "Open"
    IN_PROGRESS = "In Progress"
    RESOLVED = "Resolved"
    CLOSED = "Closed"
    REOPENED = "Reopened"


class DiscoveryPhase(str, Enum):
    DEVELOPMENT = "Development"
    CODE_REVIEW = "Code Review"
    QA = "QA"
    STAGING = "Staging"
    PRODUCTION = "Production"


class RootCauseCategory(str, Enum):
    REQUIREMENT_GAPS = "Requirement Gaps"
    DESIGN_ISSUES = "Design or Architecture Issues"
    CODING_DEFECTS = "Coding Defects"
    TESTING_GAPS = "Testing Gaps"
    PROCESS_ISSUES = "Process or Tooling Issues"
    HUMAN_FACTORS = "Human Factors"
    UNKNOWN = "Unknown"


class Bug(BaseModel):
    """Represents a bug/defect from Jira."""

    id: str = Field(..., description="Jira issue key (e.g., PROJ-123)")
    summary: str = Field(..., description="Bug title/summary")
    description: Optional[str] = Field(None, description="Detailed description")
    severity: Severity = Field(default=Severity.MEDIUM, description="Bug severity level")
    status: Status = Field(default=Status.OPEN, description="Current status")
    component: Optional[str] = Field(None, description="Component/module affected")
    reporter: Optional[str] = Field(None, description="Person who reported the bug")
    assignee: Optional[str] = Field(None, description="Person assigned to fix")
    created_date: datetime = Field(default_factory=datetime.now, description="When bug was created")
    resolved_date: Optional[datetime] = Field(None, description="When bug was resolved")
    discovery_phase: DiscoveryPhase = Field(default=DiscoveryPhase.QA, description="Phase where bug was found")
    labels: List[str] = Field(default_factory=list, description="Labels/tags")
    root_cause: Optional[RootCauseCategory] = Field(None, description="Categorized root cause")
    root_cause_notes: Optional[str] = Field(None, description="Additional root cause details")

    @property
    def cycle_time_days(self) -> Optional[float]:
        """Calculate days from creation to resolution."""
        if self.resolved_date and self.created_date:
            delta = self.resolved_date - self.created_date
            return delta.total_seconds() / (24 * 3600)
        return None

    def to_document_text(self) -> str:
        """Convert bug to text for embedding."""
        parts = [
            f"Bug ID: {self.id}",
            f"Summary: {self.summary}",
            f"Severity: {self.severity.value}",
            f"Status: {self.status.value}",
            f"Discovery Phase: {self.discovery_phase.value}",
        ]

        if self.description:
            parts.append(f"Description: {self.description}")
        if self.component:
            parts.append(f"Component: {self.component}")
        if self.root_cause:
            parts.append(f"Root Cause: {self.root_cause.value}")
        if self.root_cause_notes:
            parts.append(f"Root Cause Notes: {self.root_cause_notes}")
        if self.labels:
            parts.append(f"Labels: {', '.join(self.labels)}")

        return "\n".join(parts)


class BugAnalytics(BaseModel):
    """Analytics summary for a collection of bugs."""

    total_bugs: int = 0
    bugs_by_severity: dict = Field(default_factory=dict)
    bugs_by_status: dict = Field(default_factory=dict)
    bugs_by_component: dict = Field(default_factory=dict)
    bugs_by_phase: dict = Field(default_factory=dict)
    bugs_by_root_cause: dict = Field(default_factory=dict)
    bugs_over_time: dict = Field(default_factory=dict)  # month -> count
    avg_cycle_time_days: Optional[float] = None


class TrendAnalysis(BaseModel):
    """Results of trend analysis."""

    period: str = Field(..., description="Analysis period")
    key_findings: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    risk_areas: List[str] = Field(default_factory=list)
