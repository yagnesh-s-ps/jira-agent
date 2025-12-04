# Bug Trend Analysis RAG Assistant

A Retrieval-Augmented Generation (RAG) assistant for analyzing bug trends from Atlassian Jira. Built with LangChain, ChromaDB, Ollama, and Streamlit.

## Features

- **Atlassian Jira Integration** - Connect via OAuth 2.0 to fetch issues from your Jira instance
- **Sample Data Mode** - Demo with 30 realistic mock bugs
- **RAG-Powered Analysis** - Ask natural language questions about your bug data
- **Trend Visualization** - Interactive charts for severity, status, components, and time trends
- **Root Cause Categorization** - Automatic classification into 6 root cause categories
- **Actionable Recommendations** - AI-generated improvement suggestions

## Tech Stack

| Component | Technology |
|-----------|------------|
| Language | Python 3.10+ |
| RAG Framework | LangChain |
| Vector Store | ChromaDB |
| Embeddings | Sentence Transformers (HuggingFace) |
| LLM | Ollama (Llama 3.2) |
| Web UI | Streamlit |
| Visualization | Plotly |

## Prerequisites

- **Python 3.10+**
- **Ollama** - For local LLM inference
- **Node.js 18+** (optional) - Only if using MCP remote proxy

## Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd jira-agent
```

### 2. Create virtual environment

```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Install and configure Ollama

```bash
# Install Ollama (Linux/macOS)
curl -fsSL https://ollama.com/install.sh | sh

# Pull the Llama 3.2 model
ollama pull llama3.2

# Start Ollama server (if not running)
ollama serve
```

### 5. Configure environment (for Atlassian integration)

```bash
cp .env.example .env
```

Edit `.env` and add your Atlassian OAuth credentials (see below).

## Atlassian OAuth Setup

To connect to your Jira instance:

1. Go to [Atlassian Developer Console](https://developer.atlassian.com/console/myapps/)
2. Click **Create** → **OAuth 2.0 integration**
3. Name your app (e.g., "Bug Trend Analysis")
4. Configure:
   - **Callback URL**: `http://localhost:8501`
   - **Permissions**: `read:jira-work`, `read:jira-user`
5. Copy **Client ID** and **Client Secret** to your `.env` file:

```env
ATLASSIAN_CLIENT_ID=your_client_id_here
ATLASSIAN_CLIENT_SECRET=your_client_secret_here
```

## Usage

### Start the application

```bash
streamlit run src/app.py
```

Or use the main entry point:

```bash
python main.py
```

The app will be available at `http://localhost:8501`

### Using Sample Data

1. Select **Sample Data** in the sidebar
2. Click **Load Sample Data**
3. Explore the dashboard tabs

### Using Atlassian Jira

1. Select **Atlassian Jira** in the sidebar
2. Click **Connect to Atlassian**
3. Click the authorization link and approve access
4. (Optional) Enter a Project Key to filter, or leave empty for all projects
5. Check **Include all issue types** to fetch all issues
6. Click **Load All Issues**

## Project Structure

```
jira-agent/
├── src/
│   ├── __init__.py
│   ├── app.py              # Streamlit web UI
│   ├── config.py           # Configuration settings
│   ├── models.py           # Data models (Bug, Analytics)
│   ├── mcp_client.py       # MCP client + Mock data
│   ├── atlassian_oauth.py  # OAuth 2.0 implementation
│   ├── vector_store.py     # ChromaDB integration
│   ├── rag_chain.py        # LangChain RAG pipeline
│   └── analyzer.py         # Trend analysis logic
├── data/                   # Data storage (gitignored)
├── tests/                  # Test files
├── .env.example            # Environment template
├── .mcp.json              # MCP server configuration
├── requirements.txt        # Python dependencies
├── setup.sh               # Setup script
├── main.py                # Entry point
└── README.md
```

## Root Cause Categories

Bugs are automatically categorized into:

1. **Requirement Gaps** - Missing, unclear, or changing requirements
2. **Design or Architecture Issues** - Poor design decisions
3. **Coding Defects** - Logic errors, incorrect implementations
4. **Testing Gaps** - Insufficient test coverage
5. **Process or Tooling Issues** - Workflow or tool problems
6. **Human Factors** - Communication gaps, oversight

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `OLLAMA_BASE_URL` | Ollama server URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | LLM model to use | `llama3.2` |
| `ATLASSIAN_CLIENT_ID` | OAuth Client ID | - |
| `ATLASSIAN_CLIENT_SECRET` | OAuth Client Secret | - |

## Troubleshooting

### Ollama not connecting

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Start Ollama if not running
ollama serve
```

### No issues found from Jira

- Check the **Debug Info** expander for error messages
- Ensure you have read permissions for the project
- Try checking **Include all issue types**
- Leave Project Key empty to fetch from all projects

### OAuth errors

- Ensure callback URL matches exactly: `http://localhost:8501`
- Check that Client ID and Secret are correct in `.env`
- Try disconnecting and reconnecting

## License

MIT License
