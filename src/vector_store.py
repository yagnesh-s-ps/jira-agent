"""ChromaDB vector store for bug data."""

from typing import List, Optional
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document

from .config import CHROMA_PERSIST_DIR, COLLECTION_NAME, EMBEDDING_MODEL
from .models import Bug


class BugVectorStore:
    """Vector store for bug documents using ChromaDB."""

    def __init__(self):
        # Use local HuggingFace embeddings (free, no API key needed)
        self.embeddings = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL,
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )

        # Initialize ChromaDB with persistence
        CHROMA_PERSIST_DIR.mkdir(parents=True, exist_ok=True)

        self.vectorstore = Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=self.embeddings,
            persist_directory=str(CHROMA_PERSIST_DIR)
        )

    def add_bugs(self, bugs: List[Bug]) -> int:
        """
        Add bugs to the vector store.

        Args:
            bugs: List of Bug objects to add

        Returns:
            Number of bugs added
        """
        documents = []
        metadatas = []
        ids = []

        for bug in bugs:
            doc_text = bug.to_document_text()
            documents.append(doc_text)

            metadata = {
                "id": bug.id,
                "severity": bug.severity.value,
                "status": bug.status.value,
                "component": bug.component or "Unknown",
                "discovery_phase": bug.discovery_phase.value,
                "root_cause": bug.root_cause.value if bug.root_cause else "Unknown",
                "created_date": bug.created_date.isoformat(),
                "resolved_date": bug.resolved_date.isoformat() if bug.resolved_date else None,
                "cycle_time_days": bug.cycle_time_days
            }
            metadatas.append(metadata)
            ids.append(bug.id)

        # Add to vectorstore
        self.vectorstore.add_texts(
            texts=documents,
            metadatas=metadatas,
            ids=ids
        )

        return len(bugs)

    def search(
        self,
        query: str,
        k: int = 5,
        filter_dict: Optional[dict] = None
    ) -> List[Document]:
        """
        Search for relevant bugs.

        Args:
            query: Search query
            k: Number of results to return
            filter_dict: Optional metadata filters

        Returns:
            List of matching documents
        """
        if filter_dict:
            return self.vectorstore.similarity_search(
                query,
                k=k,
                filter=filter_dict
            )
        return self.vectorstore.similarity_search(query, k=k)

    def search_by_severity(self, severity: str, k: int = 10) -> List[Document]:
        """Search for bugs by severity level."""
        return self.search(
            f"bugs with {severity} severity",
            k=k,
            filter_dict={"severity": severity}
        )

    def search_by_component(self, component: str, k: int = 10) -> List[Document]:
        """Search for bugs in a specific component."""
        return self.search(
            f"bugs in {component} component",
            k=k,
            filter_dict={"component": component}
        )

    def search_by_root_cause(self, root_cause: str, k: int = 10) -> List[Document]:
        """Search for bugs by root cause category."""
        return self.search(
            f"bugs caused by {root_cause}",
            k=k,
            filter_dict={"root_cause": root_cause}
        )

    def search_production_bugs(self, k: int = 10) -> List[Document]:
        """Search for bugs found in production."""
        return self.search(
            "bugs found in production environment",
            k=k,
            filter_dict={"discovery_phase": "Production"}
        )

    def get_all_documents(self) -> List[Document]:
        """Retrieve all documents from the store."""
        # ChromaDB doesn't have a direct 'get all' so we use a broad search
        results = self.vectorstore.get()
        documents = []
        if results and results.get('documents'):
            for i, doc in enumerate(results['documents']):
                metadata = results['metadatas'][i] if results.get('metadatas') else {}
                documents.append(Document(page_content=doc, metadata=metadata))
        return documents

    def clear(self):
        """Clear all documents from the store."""
        self.vectorstore.delete_collection()
        self.vectorstore = Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=self.embeddings,
            persist_directory=str(CHROMA_PERSIST_DIR)
        )

    def get_retriever(self, k: int = 5):
        """Get a retriever for use in RAG chains."""
        return self.vectorstore.as_retriever(search_kwargs={"k": k})
