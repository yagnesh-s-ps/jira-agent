"""Bug trend analysis and statistics."""

from typing import List, Dict, Any, Tuple
from collections import defaultdict
from datetime import datetime
import pandas as pd

from .models import Bug, BugAnalytics, RootCauseCategory, Severity, Status, DiscoveryPhase


class BugTrendAnalyzer:
    """Analyzes bug data for trends and patterns."""

    def __init__(self, bugs: List[Bug]):
        self.bugs = bugs
        self._df = self._to_dataframe()

    def _to_dataframe(self) -> pd.DataFrame:
        """Convert bugs to pandas DataFrame for analysis."""
        data = []
        for bug in self.bugs:
            data.append({
                "id": bug.id,
                "summary": bug.summary,
                "severity": bug.severity.value,
                "status": bug.status.value,
                "component": bug.component or "Unknown",
                "reporter": bug.reporter or "Unknown",
                "assignee": bug.assignee or "Unassigned",
                "created_date": bug.created_date,
                "resolved_date": bug.resolved_date,
                "discovery_phase": bug.discovery_phase.value,
                "root_cause": bug.root_cause.value if bug.root_cause else "Unknown",
                "cycle_time_days": bug.cycle_time_days,
                "created_month": bug.created_date.strftime("%Y-%m"),
                "created_week": bug.created_date.strftime("%Y-W%W")
            })
        return pd.DataFrame(data)

    def get_analytics(self) -> BugAnalytics:
        """Generate comprehensive analytics."""
        analytics = BugAnalytics(
            total_bugs=len(self.bugs),
            bugs_by_severity=self._count_by_field("severity"),
            bugs_by_status=self._count_by_field("status"),
            bugs_by_component=self._count_by_field("component"),
            bugs_by_phase=self._count_by_field("discovery_phase"),
            bugs_by_root_cause=self._count_by_field("root_cause"),
            bugs_over_time=self._count_by_field("created_month"),
            avg_cycle_time_days=self._calculate_avg_cycle_time()
        )
        return analytics

    def _count_by_field(self, field: str) -> Dict[str, int]:
        """Count bugs grouped by a field."""
        return self._df[field].value_counts().to_dict()

    def _calculate_avg_cycle_time(self) -> float:
        """Calculate average cycle time for resolved bugs."""
        resolved = self._df[self._df["cycle_time_days"].notna()]
        if len(resolved) > 0:
            return resolved["cycle_time_days"].mean()
        return 0.0

    def get_severity_distribution(self) -> Dict[str, Tuple[int, float]]:
        """Get severity distribution with counts and percentages."""
        counts = self._count_by_field("severity")
        total = len(self.bugs)
        return {
            severity: (count, (count / total) * 100 if total > 0 else 0)
            for severity, count in counts.items()
        }

    def get_root_cause_distribution(self) -> Dict[str, Tuple[int, float]]:
        """Get root cause distribution with counts and percentages."""
        counts = self._count_by_field("root_cause")
        total = len(self.bugs)
        return {
            cause: (count, (count / total) * 100 if total > 0 else 0)
            for cause, count in counts.items()
        }

    def get_phase_distribution(self) -> Dict[str, Tuple[int, float]]:
        """Get discovery phase distribution."""
        counts = self._count_by_field("discovery_phase")
        total = len(self.bugs)
        return {
            phase: (count, (count / total) * 100 if total > 0 else 0)
            for phase, count in counts.items()
        }

    def get_bugs_over_time(self) -> pd.DataFrame:
        """Get bug counts over time (monthly)."""
        monthly = self._df.groupby("created_month").size().reset_index(name="count")
        monthly = monthly.sort_values("created_month")
        return monthly

    def get_resolution_stats(self) -> Dict[str, Any]:
        """Get resolution statistics."""
        resolved = self._df[self._df["resolved_date"].notna()]
        open_bugs = self._df[self._df["status"].isin(["Open", "In Progress", "Reopened"])]

        cycle_times = resolved["cycle_time_days"].dropna()

        return {
            "total_resolved": len(resolved),
            "total_open": len(open_bugs),
            "avg_cycle_time": cycle_times.mean() if len(cycle_times) > 0 else 0,
            "min_cycle_time": cycle_times.min() if len(cycle_times) > 0 else 0,
            "max_cycle_time": cycle_times.max() if len(cycle_times) > 0 else 0,
            "median_cycle_time": cycle_times.median() if len(cycle_times) > 0 else 0
        }

    def get_component_stats(self) -> pd.DataFrame:
        """Get statistics by component."""
        component_stats = self._df.groupby("component").agg({
            "id": "count",
            "cycle_time_days": "mean"
        }).reset_index()
        component_stats.columns = ["component", "bug_count", "avg_cycle_time"]
        component_stats = component_stats.sort_values("bug_count", ascending=False)
        return component_stats

    def get_severity_by_component(self) -> pd.DataFrame:
        """Get severity breakdown by component."""
        return pd.crosstab(self._df["component"], self._df["severity"])

    def get_production_bugs(self) -> List[Bug]:
        """Get bugs found in production."""
        return [b for b in self.bugs if b.discovery_phase == DiscoveryPhase.PRODUCTION]

    def get_critical_bugs(self) -> List[Bug]:
        """Get critical severity bugs."""
        return [b for b in self.bugs if b.severity == Severity.CRITICAL]

    def get_open_bugs(self) -> List[Bug]:
        """Get currently open bugs."""
        return [b for b in self.bugs if b.status in [Status.OPEN, Status.IN_PROGRESS, Status.REOPENED]]

    def identify_risk_areas(self) -> List[Dict[str, Any]]:
        """Identify high-risk areas based on bug patterns."""
        risks = []

        # Components with high bug counts
        component_counts = self._count_by_field("component")
        avg_per_component = sum(component_counts.values()) / len(component_counts) if component_counts else 0
        for component, count in component_counts.items():
            if count > avg_per_component * 1.5:
                risks.append({
                    "area": "Component",
                    "name": component,
                    "issue": f"High bug density ({count} bugs, {((count/len(self.bugs))*100):.1f}%)",
                    "severity": "High" if count > avg_per_component * 2 else "Medium"
                })

        # Root causes with high counts
        root_cause_counts = self._count_by_field("root_cause")
        for cause, count in root_cause_counts.items():
            pct = (count / len(self.bugs)) * 100 if self.bugs else 0
            if pct > 20:
                risks.append({
                    "area": "Root Cause",
                    "name": cause,
                    "issue": f"Frequent root cause ({count} bugs, {pct:.1f}%)",
                    "severity": "High" if pct > 30 else "Medium"
                })

        # Production bugs
        prod_bugs = len(self.get_production_bugs())
        if prod_bugs > 0:
            risks.append({
                "area": "Escaped Defects",
                "name": "Production",
                "issue": f"{prod_bugs} bugs escaped to production",
                "severity": "Critical" if prod_bugs > 5 else "High"
            })

        return risks

    def generate_recommendations(self) -> List[Dict[str, str]]:
        """Generate recommendations based on analysis."""
        recommendations = []
        root_cause_dist = self.get_root_cause_distribution()
        phase_dist = self.get_phase_distribution()

        # Root cause based recommendations
        if root_cause_dist.get("Coding Defects", (0, 0))[1] > 25:
            recommendations.append({
                "category": "Code Quality",
                "recommendation": "Increase code review rigor and implement static analysis tools",
                "addresses": "Coding Defects",
                "priority": "High"
            })

        if root_cause_dist.get("Testing Gaps", (0, 0))[1] > 20:
            recommendations.append({
                "category": "Testing",
                "recommendation": "Expand test coverage and implement automated regression testing",
                "addresses": "Testing Gaps",
                "priority": "High"
            })

        if root_cause_dist.get("Requirement Gaps", (0, 0))[1] > 15:
            recommendations.append({
                "category": "Requirements",
                "recommendation": "Improve requirements documentation and sign-off process",
                "addresses": "Requirement Gaps",
                "priority": "Medium"
            })

        if root_cause_dist.get("Design or Architecture Issues", (0, 0))[1] > 15:
            recommendations.append({
                "category": "Architecture",
                "recommendation": "Implement design reviews and document architecture decisions",
                "addresses": "Design or Architecture Issues",
                "priority": "Medium"
            })

        # Phase based recommendations
        if phase_dist.get("Production", (0, 0))[1] > 10:
            recommendations.append({
                "category": "QA Process",
                "recommendation": "Strengthen pre-production testing and staging validation",
                "addresses": "Production Escapes",
                "priority": "Critical"
            })

        # General recommendations
        resolution_stats = self.get_resolution_stats()
        if resolution_stats["avg_cycle_time"] > 14:
            recommendations.append({
                "category": "Process",
                "recommendation": "Investigate long resolution times and streamline bug triage",
                "addresses": "Slow Resolution",
                "priority": "Medium"
            })

        return recommendations

    def get_summary_report(self) -> str:
        """Generate a text summary report."""
        analytics = self.get_analytics()
        resolution_stats = self.get_resolution_stats()
        risks = self.identify_risk_areas()
        recommendations = self.generate_recommendations()

        report = []
        report.append("=" * 60)
        report.append("BUG TREND ANALYSIS REPORT")
        report.append("=" * 60)
        report.append("")

        # Overview
        report.append("OVERVIEW")
        report.append("-" * 40)
        report.append(f"Total Bugs: {analytics.total_bugs}")
        report.append(f"Open Bugs: {resolution_stats['total_open']}")
        report.append(f"Resolved Bugs: {resolution_stats['total_resolved']}")
        report.append(f"Avg Resolution Time: {resolution_stats['avg_cycle_time']:.1f} days")
        report.append("")

        # Severity Distribution
        report.append("SEVERITY DISTRIBUTION")
        report.append("-" * 40)
        for severity, count in sorted(analytics.bugs_by_severity.items(),
                                      key=lambda x: x[1], reverse=True):
            pct = (count / analytics.total_bugs) * 100 if analytics.total_bugs > 0 else 0
            report.append(f"  {severity}: {count} ({pct:.1f}%)")
        report.append("")

        # Root Cause Analysis
        report.append("ROOT CAUSE BREAKDOWN")
        report.append("-" * 40)
        for cause, count in sorted(analytics.bugs_by_root_cause.items(),
                                   key=lambda x: x[1], reverse=True):
            pct = (count / analytics.total_bugs) * 100 if analytics.total_bugs > 0 else 0
            report.append(f"  {cause}: {count} ({pct:.1f}%)")
        report.append("")

        # Discovery Phase
        report.append("DISCOVERY PHASE")
        report.append("-" * 40)
        for phase, count in sorted(analytics.bugs_by_phase.items(),
                                   key=lambda x: x[1], reverse=True):
            pct = (count / analytics.total_bugs) * 100 if analytics.total_bugs > 0 else 0
            report.append(f"  {phase}: {count} ({pct:.1f}%)")
        report.append("")

        # Risk Areas
        if risks:
            report.append("RISK AREAS")
            report.append("-" * 40)
            for risk in risks:
                report.append(f"  [{risk['severity']}] {risk['area']}: {risk['name']}")
                report.append(f"    {risk['issue']}")
            report.append("")

        # Recommendations
        if recommendations:
            report.append("RECOMMENDATIONS")
            report.append("-" * 40)
            for i, rec in enumerate(recommendations, 1):
                report.append(f"  {i}. [{rec['priority']}] {rec['category']}")
                report.append(f"     {rec['recommendation']}")
                report.append(f"     Addresses: {rec['addresses']}")
            report.append("")

        report.append("=" * 60)

        return "\n".join(report)
