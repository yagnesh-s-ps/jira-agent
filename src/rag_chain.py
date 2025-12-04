"""RAG chain for bug analysis using LangChain and Ollama."""

from typing import List, Optional
from langchain_ollama import OllamaLLM
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

from .config import OLLAMA_BASE_URL, OLLAMA_MODEL
from .vector_store import BugVectorStore


# Prompt templates for different analysis tasks
BUG_ANALYSIS_TEMPLATE = """You are a software quality analyst specializing in bug trend analysis and root cause identification.

Based on the following bug data from Jira:

{context}

Please answer the following question:
{question}

Provide a clear, structured response with specific insights from the data. Include:
- Key observations
- Patterns identified
- Actionable recommendations

Response:"""

ROOT_CAUSE_TEMPLATE = """You are an expert at identifying root causes of software defects.

Analyze the following bugs and categorize them by root cause:

{context}

Root Cause Categories:
1. Requirement Gaps: Missing, unclear, or changing requirements
2. Design or Architecture Issues: Poor design decisions or lack of design reviews
3. Coding Defects: Logic errors, incorrect implementations, or inadequate coding standards
4. Testing Gaps: Insufficient test coverage, missing test cases, or weak regression testing
5. Process or Tooling Issues: Ineffective workflows, misconfigured tools, or lack of automation
6. Human Factors: Communication gaps, inexperience, or oversight

Question: {question}

Provide a detailed breakdown with specific examples from the bug data.

Response:"""

TREND_ANALYSIS_TEMPLATE = """You are a data analyst specializing in software quality metrics and trends.

Analyze the following bug data:

{context}

Question: {question}

Provide insights on:
1. Trends over time
2. Distribution patterns
3. Areas of concern
4. Improvement opportunities

Use specific numbers and percentages where possible.

Response:"""


def format_docs(docs: List[Document]) -> str:
    """Format documents into a single string for context."""
    return "\n\n".join(doc.page_content for doc in docs)


class BugAnalysisRAG:
    """RAG-based bug analysis system."""

    def __init__(self, vector_store: BugVectorStore):
        self.vector_store = vector_store
        self.llm = None
        self._initialized = False

    def initialize(self) -> bool:
        """Initialize the LLM connection."""
        try:
            self.llm = OllamaLLM(
                model=OLLAMA_MODEL,
                base_url=OLLAMA_BASE_URL,
                temperature=0.3,
            )
            # Test the connection
            self.llm.invoke("test")
            self._initialized = True
            return True
        except Exception as e:
            print(f"Failed to initialize Ollama: {e}")
            print(f"Make sure Ollama is running with model '{OLLAMA_MODEL}'")
            print(f"Run: ollama pull {OLLAMA_MODEL}")
            return False

    def _create_chain(self, template: str):
        """Create a RAG chain with the given prompt template."""
        prompt = ChatPromptTemplate.from_template(template)
        retriever = self.vector_store.get_retriever(k=10)

        chain = (
            {"context": retriever | format_docs, "question": RunnablePassthrough()}
            | prompt
            | self.llm
            | StrOutputParser()
        )
        return chain

    def _run_chain(self, template: str, question: str) -> dict:
        """Run a chain and return results with sources."""
        if not self._initialized:
            if not self.initialize():
                return {"answer": "LLM not available. Please ensure Ollama is running.", "sources": []}

        try:
            chain = self._create_chain(template)
            answer = chain.invoke(question)

            # Get source documents separately
            sources = self.vector_store.search(question, k=5)

            return {
                "answer": answer,
                "sources": sources
            }
        except Exception as e:
            return {"answer": f"Error: {str(e)}", "sources": []}

    def analyze_bugs(self, question: str) -> dict:
        """
        General bug analysis query.

        Args:
            question: User's question about bugs

        Returns:
            Dict with answer and source documents
        """
        return self._run_chain(BUG_ANALYSIS_TEMPLATE, question)

    def analyze_root_causes(self, question: Optional[str] = None) -> dict:
        """
        Analyze root causes of bugs.

        Args:
            question: Specific question about root causes

        Returns:
            Dict with analysis and source documents
        """
        if not question:
            question = "What are the main root causes of these bugs and what percentage does each category represent?"

        return self._run_chain(ROOT_CAUSE_TEMPLATE, question)

    def analyze_trends(self, question: Optional[str] = None) -> dict:
        """
        Analyze bug trends over time.

        Args:
            question: Specific question about trends

        Returns:
            Dict with analysis and source documents
        """
        if not question:
            question = "What are the key trends in bug frequency, severity distribution, and resolution times?"

        return self._run_chain(TREND_ANALYSIS_TEMPLATE, question)

    def get_recommendations(self) -> dict:
        """Get actionable recommendations based on bug patterns."""
        question = """Based on the bug patterns, what are the top 5 actionable recommendations
        to prevent similar bugs in future development cycles?
        For each recommendation, specify which root cause category it addresses."""

        return self.analyze_bugs(question)

    def chat(self, message: str) -> str:
        """
        Interactive chat about bug data.

        Args:
            message: User message

        Returns:
            Response string
        """
        result = self.analyze_bugs(message)
        return result.get("answer", "Unable to process query.")


class SimpleBugAnalyzer:
    """Fallback analyzer when LLM is not available."""

    def __init__(self, vector_store: BugVectorStore):
        self.vector_store = vector_store

    def search_and_summarize(self, query: str, k: int = 5) -> str:
        """Search bugs and return a simple summary."""
        docs = self.vector_store.search(query, k=k)

        if not docs:
            return "No matching bugs found."

        summary = f"Found {len(docs)} relevant bugs:\n\n"
        for i, doc in enumerate(docs, 1):
            metadata = doc.metadata
            summary += f"{i}. [{metadata.get('id', 'N/A')}] "
            summary += f"Severity: {metadata.get('severity', 'N/A')}, "
            summary += f"Status: {metadata.get('status', 'N/A')}, "
            summary += f"Component: {metadata.get('component', 'N/A')}\n"

        return summary
