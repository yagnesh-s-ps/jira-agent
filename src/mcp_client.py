"""Atlassian MCP Client for retrieving Jira bug data."""

import json
import asyncio
from typing import List, Optional, AsyncGenerator
from datetime import datetime
import httpx
from httpx_sse import aconnect_sse

from .config import ATLASSIAN_MCP_URL
from .models import Bug, Severity, Status, DiscoveryPhase


class AtlassianMCPClient:
    """Client for interacting with Atlassian Remote MCP Server."""

    def __init__(self, base_url: str = ATLASSIAN_MCP_URL):
        self.base_url = base_url
        self._client: Optional[httpx.AsyncClient] = None
        self._authenticated = False

    async def __aenter__(self):
        self._client = httpx.AsyncClient(timeout=60.0)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self._client:
            await self._client.aclose()

    async def connect(self) -> bool:
        """
        Connect to the Atlassian MCP server.
        Note: Full OAuth flow requires browser interaction.
        This is a simplified version for demonstration.
        """
        try:
            # In production, this would handle OAuth 2.1 flow
            # For now, we'll set up the connection structure
            self._authenticated = True
            return True
        except Exception as e:
            print(f"Connection error: {e}")
            return False

    async def search_bugs(
        self,
        project_key: Optional[str] = None,
        jql: Optional[str] = None,
        max_results: int = 100
    ) -> List[Bug]:
        """
        Search for bugs in Jira using JQL.

        Args:
            project_key: Jira project key to filter by
            jql: Custom JQL query (overrides project_key if provided)
            max_results: Maximum number of results to return

        Returns:
            List of Bug objects
        """
        if not jql:
            jql_parts = ["issuetype = Bug"]
            if project_key:
                jql_parts.append(f"project = {project_key}")
            jql = " AND ".join(jql_parts) + " ORDER BY created DESC"

        # This would send an MCP tool call to search Jira
        # For demonstration, we'll create the request structure
        request = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {
                "name": "jira_search",
                "arguments": {
                    "jql": jql,
                    "maxResults": max_results,
                    "fields": [
                        "summary", "description", "status", "priority",
                        "components", "reporter", "assignee", "created",
                        "resolutiondate", "labels"
                    ]
                }
            },
            "id": 1
        }

        # In production with OAuth, this would make the actual request
        # await self._send_mcp_request(request)

        return []

    async def get_bug_details(self, issue_key: str) -> Optional[Bug]:
        """Get detailed information about a specific bug."""
        request = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {
                "name": "jira_get_issue",
                "arguments": {
                    "issueKey": issue_key
                }
            },
            "id": 1
        }
        # Would send request and parse response
        return None

    def parse_jira_issue(self, issue_data: dict) -> Bug:
        """Parse Jira API response into Bug model."""
        fields = issue_data.get("fields", {})

        # Map Jira priority to our Severity
        priority_map = {
            "Highest": Severity.CRITICAL,
            "High": Severity.HIGH,
            "Medium": Severity.MEDIUM,
            "Low": Severity.LOW,
            "Lowest": Severity.TRIVIAL
        }

        # Map Jira status to our Status
        status_map = {
            "To Do": Status.OPEN,
            "Open": Status.OPEN,
            "In Progress": Status.IN_PROGRESS,
            "Done": Status.RESOLVED,
            "Closed": Status.CLOSED,
            "Reopened": Status.REOPENED
        }

        priority_name = fields.get("priority", {}).get("name", "Medium")
        status_name = fields.get("status", {}).get("name", "Open")

        # Parse dates
        created = None
        if fields.get("created"):
            created = datetime.fromisoformat(fields["created"].replace("Z", "+00:00"))

        resolved = None
        if fields.get("resolutiondate"):
            resolved = datetime.fromisoformat(fields["resolutiondate"].replace("Z", "+00:00"))

        # Get component
        components = fields.get("components", [])
        component = components[0].get("name") if components else None

        # Determine discovery phase from labels or custom field
        labels = [l for l in fields.get("labels", [])]
        discovery_phase = DiscoveryPhase.QA  # Default
        phase_labels = {
            "found-in-dev": DiscoveryPhase.DEVELOPMENT,
            "found-in-review": DiscoveryPhase.CODE_REVIEW,
            "found-in-qa": DiscoveryPhase.QA,
            "found-in-staging": DiscoveryPhase.STAGING,
            "found-in-prod": DiscoveryPhase.PRODUCTION
        }
        for label in labels:
            if label.lower() in phase_labels:
                discovery_phase = phase_labels[label.lower()]
                break

        return Bug(
            id=issue_data.get("key", ""),
            summary=fields.get("summary", ""),
            description=fields.get("description", ""),
            severity=priority_map.get(priority_name, Severity.MEDIUM),
            status=status_map.get(status_name, Status.OPEN),
            component=component,
            reporter=fields.get("reporter", {}).get("displayName"),
            assignee=fields.get("assignee", {}).get("displayName"),
            created_date=created or datetime.now(),
            resolved_date=resolved,
            discovery_phase=discovery_phase,
            labels=labels
        )


class MockMCPClient:
    """Mock client for testing without Atlassian connection."""

    def __init__(self):
        self._bugs = self._generate_sample_bugs()

    def _generate_sample_bugs(self) -> List[Bug]:
        """Generate realistic sample bug data for testing."""
        from datetime import timedelta
        import random

        sample_bugs = []
        components = ["Authentication", "Payment", "Dashboard", "API", "Database", "UI", "Reports"]
        reporters = ["Alice", "Bob", "Charlie", "Diana", "Eve"]
        assignees = ["Frank", "Grace", "Henry", "Ivy", "Jack"]

        summaries = [
            ("Login fails with special characters in password", Severity.HIGH, DiscoveryPhase.QA, "Coding Defects"),
            ("Payment gateway timeout not handled", Severity.CRITICAL, DiscoveryPhase.PRODUCTION, "Testing Gaps"),
            ("Dashboard loads slowly with large datasets", Severity.MEDIUM, DiscoveryPhase.STAGING, "Design or Architecture Issues"),
            ("API returns 500 on malformed JSON", Severity.HIGH, DiscoveryPhase.QA, "Coding Defects"),
            ("Database connection pool exhaustion", Severity.CRITICAL, DiscoveryPhase.PRODUCTION, "Design or Architecture Issues"),
            ("UI button not visible on mobile", Severity.LOW, DiscoveryPhase.QA, "Testing Gaps"),
            ("Report export missing columns", Severity.MEDIUM, DiscoveryPhase.STAGING, "Requirement Gaps"),
            ("Session expires without warning", Severity.MEDIUM, DiscoveryPhase.QA, "Requirement Gaps"),
            ("Search returns duplicate results", Severity.LOW, DiscoveryPhase.QA, "Coding Defects"),
            ("File upload fails for files > 10MB", Severity.HIGH, DiscoveryPhase.STAGING, "Requirement Gaps"),
            ("Race condition in concurrent updates", Severity.CRITICAL, DiscoveryPhase.PRODUCTION, "Design or Architecture Issues"),
            ("Missing validation on email field", Severity.MEDIUM, DiscoveryPhase.CODE_REVIEW, "Coding Defects"),
            ("Incorrect currency conversion", Severity.HIGH, DiscoveryPhase.QA, "Coding Defects"),
            ("Memory leak in background worker", Severity.CRITICAL, DiscoveryPhase.PRODUCTION, "Coding Defects"),
            ("Notification emails not sent", Severity.HIGH, DiscoveryPhase.STAGING, "Process or Tooling Issues"),
            ("User permissions not enforced", Severity.CRITICAL, DiscoveryPhase.QA, "Testing Gaps"),
            ("Date picker shows wrong timezone", Severity.LOW, DiscoveryPhase.QA, "Coding Defects"),
            ("Bulk import crashes on empty rows", Severity.MEDIUM, DiscoveryPhase.QA, "Testing Gaps"),
            ("SSL certificate validation bypassed", Severity.CRITICAL, DiscoveryPhase.CODE_REVIEW, "Coding Defects"),
            ("Pagination breaks with filters", Severity.MEDIUM, DiscoveryPhase.QA, "Coding Defects"),
            ("Audit log missing user actions", Severity.HIGH, DiscoveryPhase.STAGING, "Requirement Gaps"),
            ("Cache invalidation not working", Severity.MEDIUM, DiscoveryPhase.PRODUCTION, "Design or Architecture Issues"),
            ("API rate limiting not enforced", Severity.HIGH, DiscoveryPhase.STAGING, "Testing Gaps"),
            ("Backup script fails silently", Severity.CRITICAL, DiscoveryPhase.PRODUCTION, "Process or Tooling Issues"),
            ("Form data lost on back button", Severity.LOW, DiscoveryPhase.QA, "Coding Defects"),
            ("Inconsistent error messages", Severity.LOW, DiscoveryPhase.QA, "Requirement Gaps"),
            ("Webhook delivery not retried", Severity.MEDIUM, DiscoveryPhase.STAGING, "Design or Architecture Issues"),
            ("PDF export corrupted characters", Severity.MEDIUM, DiscoveryPhase.QA, "Coding Defects"),
            ("OAuth token refresh fails", Severity.HIGH, DiscoveryPhase.PRODUCTION, "Coding Defects"),
            ("Dark mode colors incorrect", Severity.LOW, DiscoveryPhase.QA, "Requirement Gaps"),
        ]

        base_date = datetime(2024, 1, 1)

        for i, (summary, severity, phase, root_cause) in enumerate(summaries):
            created = base_date + timedelta(days=random.randint(0, 300))
            resolved = None
            status = random.choice([Status.OPEN, Status.IN_PROGRESS, Status.RESOLVED, Status.CLOSED])

            if status in [Status.RESOLVED, Status.CLOSED]:
                resolved = created + timedelta(days=random.randint(1, 30))

            from .models import RootCauseCategory
            root_cause_map = {
                "Requirement Gaps": RootCauseCategory.REQUIREMENT_GAPS,
                "Design or Architecture Issues": RootCauseCategory.DESIGN_ISSUES,
                "Coding Defects": RootCauseCategory.CODING_DEFECTS,
                "Testing Gaps": RootCauseCategory.TESTING_GAPS,
                "Process or Tooling Issues": RootCauseCategory.PROCESS_ISSUES,
                "Human Factors": RootCauseCategory.HUMAN_FACTORS,
            }

            bug = Bug(
                id=f"PROJ-{1000 + i}",
                summary=summary,
                description=f"Detailed description for: {summary}. This bug was discovered during {phase.value} testing.",
                severity=severity,
                status=status,
                component=random.choice(components),
                reporter=random.choice(reporters),
                assignee=random.choice(assignees),
                created_date=created,
                resolved_date=resolved,
                discovery_phase=phase,
                labels=[f"found-in-{phase.value.lower().replace(' ', '-')}"],
                root_cause=root_cause_map.get(root_cause),
                root_cause_notes=f"Root cause analysis: {root_cause}"
            )
            sample_bugs.append(bug)

        return sample_bugs

    async def search_bugs(self, **kwargs) -> List[Bug]:
        """Return mock bug data."""
        return self._bugs

    async def get_bug_details(self, issue_key: str) -> Optional[Bug]:
        """Get a specific bug by key."""
        for bug in self._bugs:
            if bug.id == issue_key:
                return bug
        return None
