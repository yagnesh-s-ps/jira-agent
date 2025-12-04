"""Configuration settings for the Bug Trend Analysis RAG Assistant."""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
CHROMA_PERSIST_DIR = DATA_DIR / "chroma_db"

# Atlassian MCP Settings
ATLASSIAN_MCP_URL = "https://mcp.atlassian.com/v1/sse"

# Ollama Settings
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")

# Embedding Settings (using local sentence-transformers)
EMBEDDING_MODEL = "all-MiniLM-L6-v2"  # Fast, lightweight, free

# ChromaDB Settings
COLLECTION_NAME = "jira_bugs"

# Root Cause Categories
ROOT_CAUSE_CATEGORIES = {
    "requirement_gaps": {
        "name": "Requirement Gaps",
        "description": "Missing, unclear, or changing requirements",
        "keywords": ["requirement", "spec", "unclear", "missing", "scope", "change request"]
    },
    "design_issues": {
        "name": "Design or Architecture Issues",
        "description": "Poor design decisions or lack of design reviews",
        "keywords": ["design", "architecture", "structure", "pattern", "coupling", "dependency"]
    },
    "coding_defects": {
        "name": "Coding Defects",
        "description": "Logic errors, incorrect implementations, or inadequate coding standards",
        "keywords": ["logic", "null", "exception", "error", "crash", "incorrect", "wrong", "bug"]
    },
    "testing_gaps": {
        "name": "Testing Gaps",
        "description": "Insufficient test coverage, missing test cases, or weak regression testing",
        "keywords": ["test", "coverage", "regression", "edge case", "untested", "qa"]
    },
    "process_issues": {
        "name": "Process or Tooling Issues",
        "description": "Ineffective workflows, misconfigured tools, or lack of automation",
        "keywords": ["process", "workflow", "tool", "ci", "cd", "deploy", "config", "environment"]
    },
    "human_factors": {
        "name": "Human Factors",
        "description": "Communication gaps, inexperience, or oversight",
        "keywords": ["communication", "missed", "oversight", "forgot", "misunderstand", "training"]
    }
}

# Bug Severity Levels
SEVERITY_LEVELS = ["Critical", "High", "Medium", "Low", "Trivial"]

# Bug Phases (when discovered)
DISCOVERY_PHASES = ["Development", "Code Review", "QA", "Staging", "Production"]
