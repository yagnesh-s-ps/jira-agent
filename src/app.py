"""Streamlit Web UI for Bug Trend Analysis RAG Assistant."""

import sys
from pathlib import Path

# Add project root to path for imports
PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from datetime import datetime
import asyncio

from src.models import Bug, RootCauseCategory
from src.mcp_client import MockMCPClient, AtlassianMCPClient
from src.vector_store import BugVectorStore
from src.rag_chain import BugAnalysisRAG, SimpleBugAnalyzer
from src.analyzer import BugTrendAnalyzer
from src.config import OLLAMA_MODEL
from src.atlassian_oauth import AtlassianOAuth, get_oauth_client


def init_session_state():
    """Initialize session state variables."""
    if "bugs" not in st.session_state:
        st.session_state.bugs = []
    if "vector_store" not in st.session_state:
        st.session_state.vector_store = None
    if "rag" not in st.session_state:
        st.session_state.rag = None
    if "analyzer" not in st.session_state:
        st.session_state.analyzer = None
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    if "data_loaded" not in st.session_state:
        st.session_state.data_loaded = False
    if "oauth_client" not in st.session_state:
        st.session_state.oauth_client = None
    if "atlassian_connected" not in st.session_state:
        st.session_state.atlassian_connected = False
    if "access_token" not in st.session_state:
        st.session_state.access_token = None
    if "data_source" not in st.session_state:
        st.session_state.data_source = "Sample Data"

    # Check for existing Atlassian tokens on startup
    if not st.session_state.atlassian_connected:
        oauth = get_oauth_client()
        if oauth.is_authenticated():
            st.session_state.oauth_client = oauth
            st.session_state.atlassian_connected = True
            st.session_state.access_token = oauth.access_token
            st.session_state.data_source = "Atlassian Jira"


def load_sample_data():
    """Load sample bug data for demonstration."""
    with st.spinner("Loading sample bug data..."):
        client = MockMCPClient()
        bugs = asyncio.run(client.search_bugs())
        st.session_state.bugs = bugs

        # Initialize vector store and add bugs
        st.session_state.vector_store = BugVectorStore()
        st.session_state.vector_store.clear()
        st.session_state.vector_store.add_bugs(bugs)

        # Initialize analyzer
        st.session_state.analyzer = BugTrendAnalyzer(bugs)

        # Initialize RAG
        st.session_state.rag = BugAnalysisRAG(st.session_state.vector_store)

        st.session_state.data_loaded = True
        st.success(f"Loaded {len(bugs)} bugs successfully!")


def load_atlassian_data(project_key: str = None, include_all_issues: bool = False):
    """Load bug data from Atlassian Jira."""
    issue_type = "all issues" if include_all_issues else "bugs"
    source = f"project {project_key}" if project_key else "all projects"
    with st.spinner(f"Fetching {issue_type} from Jira ({source})..."):
        try:
            oauth = st.session_state.oauth_client
            if not oauth or not oauth.is_authenticated():
                st.error("Not authenticated with Atlassian. Please connect first.")
                return

            # Use selected cloud_id if available
            if hasattr(st.session_state, 'selected_cloud_id') and st.session_state.selected_cloud_id:
                oauth.cloud_id = st.session_state.selected_cloud_id

            st.info(f"🔍 Querying Jira... (Cloud ID: {oauth.cloud_id})")

            bugs = oauth.fetch_jira_bugs(project_key, include_all_issues=include_all_issues)

            # Show debug info
            debug_info = oauth.get_last_debug_info()
            if debug_info:
                with st.expander("🔍 Debug Info", expanded=not bugs):
                    st.code(f"""JQL: {debug_info.get('jql', 'N/A')}
Cloud ID: {debug_info.get('cloud_id', 'N/A')}
Total Found: {debug_info.get('total', 0)}
Retrieved: {debug_info.get('retrieved', 0)}
Error: {debug_info.get('error', 'None')}""")

            if not bugs:
                st.warning(f"No {issue_type} found in {source}.")
                if debug_info.get('error'):
                    st.error(f"Error: {debug_info.get('error')}")
                return

            st.session_state.bugs = bugs

            # Initialize vector store and add bugs
            st.session_state.vector_store = BugVectorStore()
            st.session_state.vector_store.clear()
            st.session_state.vector_store.add_bugs(bugs)

            # Initialize analyzer
            st.session_state.analyzer = BugTrendAnalyzer(bugs)

            # Initialize RAG
            st.session_state.rag = BugAnalysisRAG(st.session_state.vector_store)

            st.session_state.data_loaded = True
            st.success(f"Loaded {len(bugs)} bugs from Jira!")

        except Exception as e:
            st.error(f"Failed to load data: {str(e)}")


def render_sidebar():
    """Render the sidebar with data source options."""
    with st.sidebar:
        st.title("🔌 Data Source")

        # Determine default index based on connection state
        default_index = 1 if st.session_state.atlassian_connected else 0
        options = ["Sample Data", "Atlassian Jira"]

        data_source = st.radio(
            "Select data source:",
            options,
            index=default_index,
            help="Choose sample data for testing or connect to Atlassian Jira"
        )

        # Update session state
        st.session_state.data_source = data_source

        if data_source == "Sample Data":
            st.info("💡 Sample data includes 30 realistic bugs for demonstration")
            if st.button("Load Sample Data", type="primary", use_container_width=True):
                load_sample_data()

        else:
            render_atlassian_connection()

        st.divider()

        # LLM Status
        st.subheader("🤖 LLM Status")
        if st.session_state.rag:
            if st.session_state.rag.initialize():
                st.success(f"✓ Ollama ({OLLAMA_MODEL})")
            else:
                st.error("✗ Ollama not available")
                st.code(f"ollama pull {OLLAMA_MODEL}")
        else:
            st.info("Load data first")

        st.divider()

        # Data summary
        if st.session_state.data_loaded:
            st.subheader("📊 Data Summary")
            st.metric("Total Bugs", len(st.session_state.bugs))
            if st.session_state.analyzer:
                stats = st.session_state.analyzer.get_resolution_stats()
                st.metric("Open Bugs", stats["total_open"])
                st.metric("Resolved", stats["total_resolved"])


def render_atlassian_connection():
    """Render Atlassian OAuth connection UI."""
    st.subheader("🔐 Atlassian Connection")

    # Check for OAuth callback
    query_params = st.query_params
    if "code" in query_params and not st.session_state.atlassian_connected:
        auth_code = query_params.get("code")
        handle_oauth_callback(auth_code)

    if st.session_state.atlassian_connected:
        st.success("✓ Connected to Atlassian")

        # Show available sites
        oauth = st.session_state.oauth_client
        if oauth:
            sites = oauth.get_accessible_resources()
            if sites:
                site_options = {s["name"]: s["id"] for s in sites}
                selected_site = st.selectbox(
                    "Select Atlassian Site",
                    options=list(site_options.keys())
                )
                if selected_site:
                    st.session_state.selected_cloud_id = site_options[selected_site]

        project_key = st.text_input(
            "Project Key (optional)",
            placeholder="e.g., PROJ, BUG, MYAPP",
            help="Enter a project key to filter, or leave empty for all projects"
        )

        include_all = st.checkbox(
            "Include all issue types",
            value=True,
            help="Fetch all issues (not just bugs) - recommended for full analysis"
        )

        col1, col2 = st.columns(2)
        with col1:
            btn_label = "🔄 Load All Issues" if not project_key else f"🔄 Load from {project_key.upper()}"
            if st.button(btn_label, type="primary", use_container_width=True):
                load_atlassian_data(project_key.upper() if project_key else None, include_all)
        with col2:
            if st.button("🚪 Disconnect", use_container_width=True):
                disconnect_atlassian()

    else:
        # Check if we have a pending auth URL
        if "auth_url" in st.session_state and st.session_state.auth_url:
            st.warning("👇 Click the link below to authorize:")
            st.markdown(f"### [🔗 Authorize with Atlassian]({st.session_state.auth_url})")
            st.caption("After authorizing, you'll be redirected back here.")

            if st.button("🔄 Cancel", use_container_width=True):
                st.session_state.auth_url = None
                st.rerun()
        else:
            st.info("""
            **To connect to Atlassian:**
            1. Click 'Connect to Atlassian' below
            2. Authorize in your browser
            3. You'll be redirected back here
            """)

            if st.button("🔗 Connect to Atlassian", type="primary", use_container_width=True):
                start_oauth_flow()
                st.rerun()


def start_oauth_flow():
    """Start the OAuth flow for Atlassian."""
    try:
        oauth = get_oauth_client()
        auth_url = oauth.get_authorization_url()

        st.session_state.oauth_client = oauth
        st.session_state.auth_url = auth_url

    except Exception as e:
        st.error(f"Failed to start OAuth: {str(e)}")


def handle_oauth_callback(auth_code: str):
    """Handle OAuth callback with authorization code."""
    try:
        oauth = st.session_state.oauth_client
        if not oauth:
            oauth = get_oauth_client()
            st.session_state.oauth_client = oauth

        # Exchange code for tokens
        if oauth.exchange_code_for_token(auth_code):
            st.session_state.atlassian_connected = True
            st.session_state.access_token = oauth.access_token
            st.session_state.auth_url = None  # Clear pending auth URL
            st.session_state.data_source = "Atlassian Jira"

            # Clear the URL params
            st.query_params.clear()
            st.rerun()
        else:
            st.error("Failed to authenticate. Please try again.")
            st.session_state.auth_url = None

    except Exception as e:
        st.error(f"OAuth error: {str(e)}")
        st.session_state.auth_url = None


def disconnect_atlassian():
    """Disconnect from Atlassian."""
    st.session_state.atlassian_connected = False
    st.session_state.oauth_client = None
    st.session_state.access_token = None
    st.session_state.data_loaded = False
    st.session_state.bugs = []
    st.rerun()


def render_overview_tab():
    """Render the overview dashboard tab."""
    if not st.session_state.data_loaded:
        st.info("👈 Please load data from the sidebar first")
        return

    analyzer = st.session_state.analyzer
    analytics = analyzer.get_analytics()

    # Key Metrics Row
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Total Bugs", analytics.total_bugs)

    with col2:
        resolution_stats = analyzer.get_resolution_stats()
        st.metric("Open Bugs", resolution_stats["total_open"])

    with col3:
        st.metric("Avg Resolution Time", f"{resolution_stats['avg_cycle_time']:.1f} days")

    with col4:
        prod_bugs = len(analyzer.get_production_bugs())
        st.metric("Production Escapes", prod_bugs, delta_color="inverse")

    st.divider()

    # Charts Row 1
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Bugs by Severity")
        severity_data = pd.DataFrame([
            {"Severity": k, "Count": v}
            for k, v in analytics.bugs_by_severity.items()
        ])
        if not severity_data.empty:
            # Order by severity
            order = ["Critical", "High", "Medium", "Low", "Trivial"]
            severity_data["Severity"] = pd.Categorical(
                severity_data["Severity"], categories=order, ordered=True
            )
            severity_data = severity_data.sort_values("Severity")

            fig = px.bar(
                severity_data, x="Severity", y="Count",
                color="Severity",
                color_discrete_map={
                    "Critical": "#FF4B4B",
                    "High": "#FFA500",
                    "Medium": "#FFDD00",
                    "Low": "#90EE90",
                    "Trivial": "#87CEEB"
                }
            )
            fig.update_layout(showlegend=False)
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Bugs by Status")
        status_data = pd.DataFrame([
            {"Status": k, "Count": v}
            for k, v in analytics.bugs_by_status.items()
        ])
        if not status_data.empty:
            fig = px.pie(status_data, values="Count", names="Status", hole=0.4)
            st.plotly_chart(fig, use_container_width=True)

    # Charts Row 2
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Bugs Over Time")
        time_data = analyzer.get_bugs_over_time()
        if not time_data.empty:
            fig = px.line(time_data, x="created_month", y="count", markers=True)
            fig.update_layout(xaxis_title="Month", yaxis_title="Bug Count")
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Bugs by Component")
        component_data = pd.DataFrame([
            {"Component": k, "Count": v}
            for k, v in analytics.bugs_by_component.items()
        ])
        if not component_data.empty:
            component_data = component_data.sort_values("Count", ascending=True)
            fig = px.bar(component_data, x="Count", y="Component", orientation="h")
            st.plotly_chart(fig, use_container_width=True)


def render_root_cause_tab():
    """Render the root cause analysis tab."""
    if not st.session_state.data_loaded:
        st.info("👈 Please load data from the sidebar first")
        return

    analyzer = st.session_state.analyzer
    analytics = analyzer.get_analytics()

    st.subheader("Root Cause Distribution")

    col1, col2 = st.columns([2, 1])

    with col1:
        root_cause_data = pd.DataFrame([
            {"Root Cause": k, "Count": v}
            for k, v in analytics.bugs_by_root_cause.items()
        ])
        if not root_cause_data.empty:
            root_cause_data = root_cause_data.sort_values("Count", ascending=False)
            fig = px.bar(
                root_cause_data, x="Root Cause", y="Count",
                color="Count",
                color_continuous_scale="Reds"
            )
            fig.update_layout(xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Breakdown")
        total = analytics.total_bugs
        for cause, count in sorted(
            analytics.bugs_by_root_cause.items(),
            key=lambda x: x[1], reverse=True
        ):
            pct = (count / total) * 100 if total > 0 else 0
            st.write(f"**{cause}**")
            st.progress(pct / 100)
            st.caption(f"{count} bugs ({pct:.1f}%)")

    st.divider()

    # Discovery Phase Analysis
    st.subheader("Discovery Phase Analysis")

    col1, col2 = st.columns(2)

    with col1:
        phase_data = pd.DataFrame([
            {"Phase": k, "Count": v}
            for k, v in analytics.bugs_by_phase.items()
        ])
        if not phase_data.empty:
            # Order by development lifecycle
            order = ["Development", "Code Review", "QA", "Staging", "Production"]
            phase_data["Phase"] = pd.Categorical(
                phase_data["Phase"], categories=order, ordered=True
            )
            phase_data = phase_data.sort_values("Phase")

            fig = px.funnel(phase_data, x="Count", y="Phase")
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.info("""
        **Discovery Phase Insights:**

        - **Development/Code Review**: Early catches - good!
        - **QA**: Expected bug discovery phase
        - **Staging**: Should be minimal
        - **Production**: Escaped defects - investigate!

        Focus on shifting bug detection left (earlier in the cycle).
        """)

    # Root Cause by Severity Heatmap
    st.subheader("Root Cause by Severity")

    df = analyzer._df
    heatmap_data = pd.crosstab(df["root_cause"], df["severity"])

    if not heatmap_data.empty:
        fig = px.imshow(
            heatmap_data,
            labels=dict(x="Severity", y="Root Cause", color="Count"),
            color_continuous_scale="YlOrRd"
        )
        st.plotly_chart(fig, use_container_width=True)


def render_trends_tab():
    """Render the trends analysis tab."""
    if not st.session_state.data_loaded:
        st.info("👈 Please load data from the sidebar first")
        return

    analyzer = st.session_state.analyzer

    # Resolution Time Analysis
    st.subheader("Resolution Time Analysis")

    resolution_stats = analyzer.get_resolution_stats()

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Average", f"{resolution_stats['avg_cycle_time']:.1f} days")
    with col2:
        st.metric("Median", f"{resolution_stats['median_cycle_time']:.1f} days")
    with col3:
        st.metric("Fastest", f"{resolution_stats['min_cycle_time']:.1f} days")
    with col4:
        st.metric("Slowest", f"{resolution_stats['max_cycle_time']:.1f} days")

    st.divider()

    # Component Analysis
    st.subheader("Component Performance")

    component_stats = analyzer.get_component_stats()

    if not component_stats.empty:
        fig = go.Figure()

        fig.add_trace(go.Bar(
            x=component_stats["component"],
            y=component_stats["bug_count"],
            name="Bug Count",
            marker_color="indianred"
        ))

        fig.add_trace(go.Scatter(
            x=component_stats["component"],
            y=component_stats["avg_cycle_time"],
            name="Avg Resolution Time (days)",
            yaxis="y2",
            mode="lines+markers",
            marker_color="blue"
        ))

        fig.update_layout(
            yaxis=dict(title="Bug Count"),
            yaxis2=dict(title="Avg Resolution Time (days)", overlaying="y", side="right"),
            legend=dict(x=0, y=1.1, orientation="h")
        )

        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # Risk Areas
    st.subheader("Identified Risk Areas")

    risks = analyzer.identify_risk_areas()

    if risks:
        for risk in risks:
            severity_color = {
                "Critical": "red",
                "High": "orange",
                "Medium": "yellow"
            }.get(risk["severity"], "blue")

            st.markdown(f"""
            <div style="padding: 10px; border-left: 4px solid {severity_color}; margin-bottom: 10px; background-color: rgba(0,0,0,0.05);">
                <strong>[{risk['severity']}] {risk['area']}: {risk['name']}</strong><br/>
                {risk['issue']}
            </div>
            """, unsafe_allow_html=True)
    else:
        st.success("No critical risk areas identified")


def render_recommendations_tab():
    """Render the recommendations tab."""
    if not st.session_state.data_loaded:
        st.info("👈 Please load data from the sidebar first")
        return

    analyzer = st.session_state.analyzer

    st.subheader("Actionable Recommendations")

    recommendations = analyzer.generate_recommendations()

    if recommendations:
        for i, rec in enumerate(recommendations, 1):
            # Use Unicode emojis instead of shortcodes
            priority_emoji = {
                "Critical": "🔴",
                "High": "🟠",
                "Medium": "🟡"
            }.get(rec["priority"], "⚪")

            with st.expander(f"{priority_emoji} {rec['category']}: {rec['recommendation']}", expanded=True):
                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"**Priority:** {rec['priority']}")
                with col2:
                    st.write(f"**Addresses:** {rec['addresses']}")
    else:
        st.success("No critical recommendations at this time")

    st.divider()

    # Full Report
    st.subheader("Full Analysis Report")

    if st.button("📄 Generate Report"):
        with st.spinner("Generating report..."):
            report = analyzer.get_summary_report()
            st.code(report, language=None)
            st.download_button(
                "⬇️ Download Report",
                report,
                file_name=f"bug_analysis_report_{datetime.now().strftime('%Y%m%d')}.txt",
                mime="text/plain"
            )


def render_chat_tab():
    """Render the RAG chat interface tab."""
    if not st.session_state.data_loaded:
        st.info("👈 Please load data from the sidebar first")
        return

    st.subheader("🤖 Ask Questions About Your Bugs")

    # Suggested questions
    st.caption("Suggested questions:")
    suggested = [
        "What are the main patterns in our bug data?",
        "Which components have the most critical bugs?",
        "What root causes should we focus on first?",
        "How can we reduce production escapes?",
        "What's causing the longest resolution times?"
    ]

    cols = st.columns(2)
    for i, q in enumerate(suggested):
        with cols[i % 2]:
            if st.button(q, key=f"suggested_{i}"):
                st.session_state.current_question = q

    st.divider()

    # Chat input
    question = st.text_input(
        "Your question:",
        value=st.session_state.get("current_question", ""),
        placeholder="Ask anything about your bug data..."
    )

    if st.button("Ask", type="primary") and question:
        with st.spinner("🔍 Analyzing..."):
            rag = st.session_state.rag

            if rag and rag.initialize():
                result = rag.analyze_bugs(question)
                st.session_state.chat_history.append({
                    "question": question,
                    "answer": result["answer"]
                })
            else:
                # Fallback to simple search
                simple = SimpleBugAnalyzer(st.session_state.vector_store)
                answer = simple.search_and_summarize(question)
                st.session_state.chat_history.append({
                    "question": question,
                    "answer": answer
                })

        st.session_state.current_question = ""

    # Display chat history
    if st.session_state.chat_history:
        st.divider()
        for chat in reversed(st.session_state.chat_history[-5:]):
            st.markdown(f"**❓ Q:** {chat['question']}")
            st.markdown(f"**💡 A:** {chat['answer']}")
            st.divider()


def render_bugs_tab():
    """Render the bug list tab."""
    if not st.session_state.data_loaded:
        st.info("👈 Please load data from the sidebar first")
        return

    bugs = st.session_state.bugs

    # Filters
    col1, col2, col3 = st.columns(3)

    with col1:
        severity_filter = st.multiselect(
            "Severity",
            options=["Critical", "High", "Medium", "Low", "Trivial"],
            default=[]
        )

    with col2:
        status_filter = st.multiselect(
            "Status",
            options=["Open", "In Progress", "Resolved", "Closed", "Reopened"],
            default=[]
        )

    with col3:
        component_filter = st.multiselect(
            "Component",
            options=list(set(b.component for b in bugs if b.component)),
            default=[]
        )

    # Filter bugs
    filtered_bugs = bugs
    if severity_filter:
        filtered_bugs = [b for b in filtered_bugs if b.severity.value in severity_filter]
    if status_filter:
        filtered_bugs = [b for b in filtered_bugs if b.status.value in status_filter]
    if component_filter:
        filtered_bugs = [b for b in filtered_bugs if b.component in component_filter]

    st.caption(f"Showing {len(filtered_bugs)} of {len(bugs)} bugs")

    # Display as dataframe
    if filtered_bugs:
        df = pd.DataFrame([
            {
                "ID": b.id,
                "Summary": b.summary[:50] + "..." if len(b.summary) > 50 else b.summary,
                "Severity": b.severity.value,
                "Status": b.status.value,
                "Component": b.component or "N/A",
                "Phase": b.discovery_phase.value,
                "Root Cause": b.root_cause.value if b.root_cause else "Unknown",
                "Created": b.created_date.strftime("%Y-%m-%d"),
                "Cycle Time": f"{b.cycle_time_days:.1f}d" if b.cycle_time_days else "-"
            }
            for b in filtered_bugs
        ])

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "ID": st.column_config.TextColumn("ID", width="small"),
                "Severity": st.column_config.TextColumn("Severity", width="small"),
                "Status": st.column_config.TextColumn("Status", width="small"),
            }
        )


def main():
    """Main application entry point."""
    st.set_page_config(
        page_title="Bug Trend Analysis",
        page_icon="🐛",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    st.title("🐛 Bug Trend Analysis Assistant")
    st.caption("RAG-powered bug analysis using Atlassian MCP")

    init_session_state()
    render_sidebar()

    # Main content tabs
    tabs = st.tabs([
        "📊 Overview",
        "🔍 Root Causes",
        "📈 Trends",
        "💡 Recommendations",
        "🤖 Ask AI",
        "📋 Bug List"
    ])

    with tabs[0]:
        render_overview_tab()

    with tabs[1]:
        render_root_cause_tab()

    with tabs[2]:
        render_trends_tab()

    with tabs[3]:
        render_recommendations_tab()

    with tabs[4]:
        render_chat_tab()

    with tabs[5]:
        render_bugs_tab()


if __name__ == "__main__":
    main()
