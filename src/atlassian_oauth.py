"""Atlassian OAuth 2.0 integration for Jira access."""

import os
import json
import secrets
import hashlib
import base64
from urllib.parse import urlencode
from typing import Optional, List, Dict, Any
from datetime import datetime
from pathlib import Path
import httpx

from .models import Bug, Severity, Status, DiscoveryPhase, RootCauseCategory
from .config import PROJECT_ROOT

# OAuth Configuration
# To use this, you need to create an OAuth 2.0 app at:
# https://developer.atlassian.com/console/myapps/

ATLASSIAN_AUTH_URL = "https://auth.atlassian.com/authorize"
ATLASSIAN_TOKEN_URL = "https://auth.atlassian.com/oauth/token"
ATLASSIAN_API_URL = "https://api.atlassian.com"

# Default redirect URI for local development
DEFAULT_REDIRECT_URI = "http://localhost:8501"

# Token storage path
TOKEN_FILE = PROJECT_ROOT / "data" / ".atlassian_tokens.json"
PKCE_FILE = PROJECT_ROOT / "data" / ".pkce_state.json"


class AtlassianOAuth:
    """Handle Atlassian OAuth 2.0 authentication flow."""

    def __init__(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        redirect_uri: str = DEFAULT_REDIRECT_URI
    ):
        """
        Initialize OAuth client.

        Args:
            client_id: OAuth app client ID (or set ATLASSIAN_CLIENT_ID env var)
            client_secret: OAuth app client secret (or set ATLASSIAN_CLIENT_SECRET env var)
            redirect_uri: OAuth callback URL
        """
        self.client_id = client_id or os.getenv("ATLASSIAN_CLIENT_ID", "")
        self.client_secret = client_secret or os.getenv("ATLASSIAN_CLIENT_SECRET", "")
        self.redirect_uri = redirect_uri

        self.access_token: Optional[str] = None
        self.refresh_token: Optional[str] = None
        self.token_expiry: Optional[datetime] = None
        self.cloud_id: Optional[str] = None

        # PKCE parameters
        self._code_verifier: Optional[str] = None
        self._state: Optional[str] = None

        # Try to load existing tokens
        self._load_tokens()
        # Load PKCE state if exists (for callback handling)
        self._load_pkce_state()

    def _generate_pkce_pair(self) -> tuple:
        """Generate PKCE code verifier and challenge."""
        # Generate code verifier (43-128 characters)
        code_verifier = secrets.token_urlsafe(64)

        # Generate code challenge (SHA256 hash of verifier, base64url encoded)
        digest = hashlib.sha256(code_verifier.encode()).digest()
        code_challenge = base64.urlsafe_b64encode(digest).decode().rstrip("=")

        return code_verifier, code_challenge

    def get_authorization_url(self) -> str:
        """
        Generate the authorization URL for user consent.

        Returns:
            Authorization URL to redirect user to
        """
        if not self.client_id:
            raise ValueError(
                "Client ID not configured. Set ATLASSIAN_CLIENT_ID environment variable "
                "or create an OAuth app at https://developer.atlassian.com/console/myapps/"
            )

        # Generate PKCE values
        self._code_verifier, code_challenge = self._generate_pkce_pair()
        self._state = secrets.token_urlsafe(32)

        # Build authorization URL with proper encoding
        params = {
            "audience": "api.atlassian.com",
            "client_id": self.client_id,
            "scope": "read:jira-work read:jira-user offline_access",
            "redirect_uri": self.redirect_uri,
            "state": self._state,
            "response_type": "code",
            "prompt": "consent",
            "code_challenge": code_challenge,
            "code_challenge_method": "S256"
        }

        # Use urlencode to properly encode all parameters
        query_string = urlencode(params)

        # Save PKCE state for callback handling (survives page reload)
        self._save_pkce_state()

        return f"{ATLASSIAN_AUTH_URL}?{query_string}"

    def exchange_code_for_token(self, authorization_code: str) -> bool:
        """
        Exchange authorization code for access token.

        Args:
            authorization_code: Code received from OAuth callback

        Returns:
            True if successful, False otherwise
        """
        if not self._code_verifier:
            # If no verifier, try without PKCE (for manual token entry)
            return self._exchange_without_pkce(authorization_code)

        try:
            with httpx.Client() as client:
                response = client.post(
                    ATLASSIAN_TOKEN_URL,
                    data={
                        "grant_type": "authorization_code",
                        "client_id": self.client_id,
                        "client_secret": self.client_secret,
                        "code": authorization_code,
                        "redirect_uri": self.redirect_uri,
                        "code_verifier": self._code_verifier
                    }
                )

                if response.status_code == 200:
                    data = response.json()
                    self.access_token = data.get("access_token")
                    self.refresh_token = data.get("refresh_token")

                    expires_in = data.get("expires_in", 3600)
                    self.token_expiry = datetime.now().timestamp() + expires_in

                    self._save_tokens()
                    self._clear_pkce_state()  # Clear PKCE state after success
                    return True
                else:
                    print(f"Token exchange failed: {response.status_code} - {response.text}")
                    self._clear_pkce_state()  # Clear on failure too
                    return False

        except Exception as e:
            print(f"Token exchange error: {e}")
            self._clear_pkce_state()
            return False

    def _exchange_without_pkce(self, authorization_code: str) -> bool:
        """Exchange code without PKCE (fallback)."""
        try:
            with httpx.Client() as client:
                response = client.post(
                    ATLASSIAN_TOKEN_URL,
                    data={
                        "grant_type": "authorization_code",
                        "client_id": self.client_id,
                        "client_secret": self.client_secret,
                        "code": authorization_code,
                        "redirect_uri": self.redirect_uri
                    }
                )

                if response.status_code == 200:
                    data = response.json()
                    self.access_token = data.get("access_token")
                    self.refresh_token = data.get("refresh_token")
                    self._save_tokens()
                    self._clear_pkce_state()
                    return True
                else:
                    print(f"Token exchange (no PKCE) failed: {response.status_code} - {response.text}")

        except Exception as e:
            print(f"Token exchange error: {e}")

        return False

    def refresh_access_token(self) -> bool:
        """Refresh the access token using refresh token."""
        if not self.refresh_token:
            return False

        try:
            with httpx.Client() as client:
                response = client.post(
                    ATLASSIAN_TOKEN_URL,
                    data={
                        "grant_type": "refresh_token",
                        "client_id": self.client_id,
                        "client_secret": self.client_secret,
                        "refresh_token": self.refresh_token
                    }
                )

                if response.status_code == 200:
                    data = response.json()
                    self.access_token = data.get("access_token")
                    if data.get("refresh_token"):
                        self.refresh_token = data.get("refresh_token")

                    expires_in = data.get("expires_in", 3600)
                    self.token_expiry = datetime.now().timestamp() + expires_in

                    self._save_tokens()
                    return True

        except Exception as e:
            print(f"Token refresh error: {e}")

        return False

    def is_authenticated(self) -> bool:
        """Check if we have valid authentication."""
        if not self.access_token:
            return False

        # Check if token is expired
        if self.token_expiry and datetime.now().timestamp() > self.token_expiry:
            # Try to refresh
            return self.refresh_access_token()

        return True

    def _save_tokens(self):
        """Save tokens to file for persistence."""
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "token_expiry": self.token_expiry,
            "cloud_id": self.cloud_id
        }

        with open(TOKEN_FILE, "w") as f:
            json.dump(data, f)

    def _load_tokens(self):
        """Load tokens from file if they exist."""
        if TOKEN_FILE.exists():
            try:
                with open(TOKEN_FILE, "r") as f:
                    data = json.load(f)

                self.access_token = data.get("access_token")
                self.refresh_token = data.get("refresh_token")
                self.token_expiry = data.get("token_expiry")
                self.cloud_id = data.get("cloud_id")
            except Exception:
                pass

    def _save_pkce_state(self):
        """Save PKCE state for OAuth callback handling."""
        PKCE_FILE.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "code_verifier": self._code_verifier,
            "state": self._state
        }

        with open(PKCE_FILE, "w") as f:
            json.dump(data, f)

    def _load_pkce_state(self):
        """Load PKCE state if it exists."""
        if PKCE_FILE.exists():
            try:
                with open(PKCE_FILE, "r") as f:
                    data = json.load(f)

                self._code_verifier = data.get("code_verifier")
                self._state = data.get("state")
            except Exception:
                pass

    def _clear_pkce_state(self):
        """Clear PKCE state after successful token exchange."""
        if PKCE_FILE.exists():
            try:
                PKCE_FILE.unlink()
            except Exception:
                pass
        self._code_verifier = None
        self._state = None

    def get_accessible_resources(self) -> List[Dict[str, Any]]:
        """Get list of accessible Atlassian sites."""
        if not self.is_authenticated():
            return []

        try:
            with httpx.Client() as client:
                response = client.get(
                    f"{ATLASSIAN_API_URL}/oauth/token/accessible-resources",
                    headers={"Authorization": f"Bearer {self.access_token}"}
                )

                if response.status_code == 200:
                    return response.json()

        except Exception as e:
            print(f"Error getting resources: {e}")

        return []

    def set_cloud_id(self, cloud_id: str):
        """Set the cloud ID to use for API calls."""
        self.cloud_id = cloud_id
        self._save_tokens()

    def fetch_jira_bugs(
        self,
        project_key: Optional[str] = None,
        max_results: int = 100,
        include_all_issues: bool = False
    ) -> List[Bug]:
        """
        Fetch bugs from Jira.

        Args:
            project_key: Jira project key (optional - if None, fetches from all projects)
            max_results: Maximum number of results
            include_all_issues: If True, fetch all issues (not just bugs)

        Returns:
            List of Bug objects
        """
        if not self.is_authenticated():
            raise ValueError("Not authenticated")

        if not self.cloud_id:
            # Get first available site
            sites = self.get_accessible_resources()
            if sites:
                self.cloud_id = sites[0]["id"]
                self._save_tokens()
            else:
                raise ValueError("No accessible Atlassian sites")

        # Try multiple issue type names (Jira can have different names)
        bug_type_names = ["Bug", "bug", "Defect", "defect", "Fehler"]

        # Build JQL query
        jql_parts = []

        # Add project filter if specified
        if project_key:
            jql_parts.append(f"project = {project_key}")

        # Add issue type filter unless including all
        if not include_all_issues:
            type_conditions = " OR ".join([f'issuetype = "{t}"' for t in bug_type_names])
            jql_parts.append(f"({type_conditions})")

        # Always add a time filter (required by new API - no unbounded queries)
        # Default to last 2 years of issues
        jql_parts.append("created >= -730d")

        # Combine parts
        jql = " AND ".join(jql_parts) + " ORDER BY created DESC"

        print(f"JQL Query: {jql}")  # Debug logging
        print(f"Cloud ID: {self.cloud_id}")
        print(f"Access Token (first 20 chars): {self.access_token[:20] if self.access_token else 'None'}...")

        # Store debug info for UI
        self._last_debug = {
            "jql": jql,
            "cloud_id": self.cloud_id,
            "error": None,
            "total": 0,
            "retrieved": 0
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                # Use the new /search/jql endpoint (old /search is deprecated)
                url = f"{ATLASSIAN_API_URL}/ex/jira/{self.cloud_id}/rest/api/3/search/jql"
                print(f"Request URL: {url}")

                response = client.get(
                    url,
                    headers={"Authorization": f"Bearer {self.access_token}"},
                    params={
                        "jql": jql,
                        "maxResults": max_results,
                        "fields": "summary,description,status,priority,components,reporter,assignee,created,resolutiondate,labels,issuetype,project"
                    }
                )

                print(f"API Response Status: {response.status_code}")

                if response.status_code == 200:
                    data = response.json()
                    total = data.get("total", 0)
                    issues = data.get("issues", [])
                    print(f"Total issues found: {total}, Retrieved: {len(issues)}")

                    self._last_debug["total"] = total
                    self._last_debug["retrieved"] = len(issues)

                    if issues:
                        # Debug: print first issue
                        print(f"First issue: {issues[0].get('key')} - {issues[0].get('fields', {}).get('summary', 'N/A')}")

                    return self._parse_issues(issues)
                else:
                    error_msg = f"API Error {response.status_code}: {response.text}"
                    print(error_msg)
                    self._last_debug["error"] = error_msg
                    return []

        except Exception as e:
            error_msg = f"Exception: {str(e)}"
            print(f"Error fetching bugs: {e}")
            self._last_debug["error"] = error_msg
            return []

    def get_last_debug_info(self) -> dict:
        """Get debug info from last API call."""
        return getattr(self, '_last_debug', {})

    def _parse_issues(self, issues: List[Dict]) -> List[Bug]:
        """Parse Jira issues into Bug objects."""
        bugs = []

        priority_map = {
            "Highest": Severity.CRITICAL,
            "High": Severity.HIGH,
            "Medium": Severity.MEDIUM,
            "Low": Severity.LOW,
            "Lowest": Severity.TRIVIAL
        }

        status_map = {
            "To Do": Status.OPEN,
            "Open": Status.OPEN,
            "In Progress": Status.IN_PROGRESS,
            "Done": Status.RESOLVED,
            "Closed": Status.CLOSED,
            "Reopened": Status.REOPENED
        }

        for issue in issues:
            try:
                fields = issue.get("fields", {})

                # Parse priority
                priority_name = "Medium"
                if fields.get("priority"):
                    priority_name = fields["priority"].get("name", "Medium")
                severity = priority_map.get(priority_name, Severity.MEDIUM)

                # Parse status
                status_name = "Open"
                if fields.get("status"):
                    status_name = fields["status"].get("name", "Open")
                status = status_map.get(status_name, Status.OPEN)

                # Parse dates
                created = datetime.now()
                if fields.get("created"):
                    created = datetime.fromisoformat(
                        fields["created"].replace("Z", "+00:00")
                    )

                resolved = None
                if fields.get("resolutiondate"):
                    resolved = datetime.fromisoformat(
                        fields["resolutiondate"].replace("Z", "+00:00")
                    )

                # Parse component
                components = fields.get("components", [])
                component = components[0].get("name") if components else None

                # Parse labels and determine discovery phase
                labels = fields.get("labels", [])
                discovery_phase = DiscoveryPhase.QA  # Default

                phase_keywords = {
                    "dev": DiscoveryPhase.DEVELOPMENT,
                    "development": DiscoveryPhase.DEVELOPMENT,
                    "review": DiscoveryPhase.CODE_REVIEW,
                    "qa": DiscoveryPhase.QA,
                    "test": DiscoveryPhase.QA,
                    "staging": DiscoveryPhase.STAGING,
                    "uat": DiscoveryPhase.STAGING,
                    "prod": DiscoveryPhase.PRODUCTION,
                    "production": DiscoveryPhase.PRODUCTION,
                    "live": DiscoveryPhase.PRODUCTION
                }

                for label in labels:
                    label_lower = label.lower()
                    for keyword, phase in phase_keywords.items():
                        if keyword in label_lower:
                            discovery_phase = phase
                            break

                # Try to determine root cause from labels/description
                root_cause = self._infer_root_cause(
                    fields.get("summary", ""),
                    self._extract_description(fields.get("description")),
                    labels
                )

                # Parse reporter/assignee
                reporter = None
                if fields.get("reporter"):
                    reporter = fields["reporter"].get("displayName")

                assignee = None
                if fields.get("assignee"):
                    assignee = fields["assignee"].get("displayName")

                bug = Bug(
                    id=issue.get("key", ""),
                    summary=fields.get("summary", ""),
                    description=self._extract_description(fields.get("description")),
                    severity=severity,
                    status=status,
                    component=component,
                    reporter=reporter,
                    assignee=assignee,
                    created_date=created,
                    resolved_date=resolved,
                    discovery_phase=discovery_phase,
                    labels=labels,
                    root_cause=root_cause
                )
                bugs.append(bug)

            except Exception as e:
                print(f"Error parsing issue {issue.get('key')}: {e}")
                continue

        return bugs

    def _extract_description(self, description: Any) -> str:
        """Extract plain text from Jira description (ADF format)."""
        if not description:
            return ""

        if isinstance(description, str):
            return description

        # Handle Atlassian Document Format
        if isinstance(description, dict):
            return self._adf_to_text(description)

        return str(description)

    def _adf_to_text(self, adf: Dict) -> str:
        """Convert Atlassian Document Format to plain text."""
        text_parts = []

        def extract_text(node):
            if isinstance(node, dict):
                if node.get("type") == "text":
                    text_parts.append(node.get("text", ""))
                for child in node.get("content", []):
                    extract_text(child)
            elif isinstance(node, list):
                for item in node:
                    extract_text(item)

        extract_text(adf)
        return " ".join(text_parts)

    def _infer_root_cause(
        self,
        summary: str,
        description: str,
        labels: List[str]
    ) -> Optional[RootCauseCategory]:
        """Infer root cause category from bug content."""
        text = f"{summary} {description} {' '.join(labels)}".lower()

        # Keywords for each category
        categories = {
            RootCauseCategory.REQUIREMENT_GAPS: [
                "requirement", "spec", "unclear", "missing", "scope",
                "change request", "not specified", "ambiguous"
            ],
            RootCauseCategory.DESIGN_ISSUES: [
                "design", "architecture", "structure", "pattern",
                "coupling", "dependency", "scalability"
            ],
            RootCauseCategory.CODING_DEFECTS: [
                "null", "exception", "error", "crash", "incorrect",
                "wrong", "logic", "typo", "syntax", "bug", "defect"
            ],
            RootCauseCategory.TESTING_GAPS: [
                "test", "coverage", "regression", "edge case",
                "untested", "qa", "missed test"
            ],
            RootCauseCategory.PROCESS_ISSUES: [
                "process", "workflow", "tool", "ci", "cd", "deploy",
                "config", "environment", "build"
            ],
            RootCauseCategory.HUMAN_FACTORS: [
                "communication", "missed", "oversight", "forgot",
                "misunderstand", "training", "handoff"
            ]
        }

        # Count matches for each category
        scores = {}
        for category, keywords in categories.items():
            score = sum(1 for kw in keywords if kw in text)
            if score > 0:
                scores[category] = score

        if scores:
            return max(scores, key=scores.get)

        # Default to coding defects if no clear match
        return RootCauseCategory.CODING_DEFECTS


def get_oauth_client() -> AtlassianOAuth:
    """Get configured OAuth client."""
    return AtlassianOAuth()
