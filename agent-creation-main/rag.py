"""
RAG (Retrieval-Augmented Generation) module using FAISS and Sentence Transformers.
Handles policy document embeddings and semantic search for relevant information.
"""

import numpy as np
import pickle
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

try:
    from sentence_transformers import SentenceTransformer
except Exception:
    SentenceTransformer = None

try:
    import faiss
except ImportError:
    faiss = None

# Load the embedding model
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
INDEX_PATH = "faiss_index.bin"
METADATA_PATH = "faiss_metadata.pkl"

# Sample policy documents
POLICY_DOCUMENTS = [
    {
        "id": "POL-001",
        "title": "Vehicle Comprehensive Coverage",
        "content": "Comprehensive coverage covers damages to your vehicle from non-collision incidents including theft, vandalism, weather, fire, and animal collision. Deductible applies. Includes glass repair/replacement. Does not cover mechanical failure or wear and tear."
    },
    {
        "id": "POL-002",
        "title": "Health Insurance Medical Expenses",
        "content": "Medical expense coverage includes hospital stays, emergency room visits, surgery, prescription medications, and doctor visits. In-network providers have lower copay. Out-of-network visits require pre-authorization. Annual deductible of $1000. Coverage limit: $100,000 per incident."
    },
    {
        "id": "POL-003",
        "title": "Homeowners Liability Coverage",
        "content": "Liability coverage protects against legal responsibility for bodily injury or property damage to others on your premises. Includes legal defense costs. Covers up to $300,000. Does not cover intentional acts or business activities."
    },
    {
        "id": "POL-004",
        "title": "Water Damage and Flooding",
        "content": "Water damage from internal sources (burst pipes, leaks) is covered. Flood damage from external sources requires separate flood insurance. Deductible: $500. Coverage includes structural damage and contents. Mold remediation covered up to $5000."
    },
    {
        "id": "POL-005",
        "title": "Claim Approval Process",
        "content": "Claims are reviewed within 5-7 business days. Submit documentation including receipts, photos, and incident reports. Claims adjuster may request additional information. Partial approvals are made when coverage is limited or claim exceeds policy limits. Appeal period: 30 days."
    },
    {
        "id": "POL-006",
        "title": "Exclusions and Limitations",
        "content": "Not covered: pre-existing conditions, maintenance/wear and tear, intentional damage, violations of law, lack of reasonable care. Policy limits may cap claims. Deductibles apply to each claim. Exclusions vary by coverage type."
    },
    {
        "id": "POL-007",
        "title": "Dental Treatment Coverage",
        "content": "Dental coverage includes preventive care (100% covered), basic restorative (80% covered), major restorative (50% covered), and orthodontics (50% covered, up to $1500 lifetime). Annual maximum: $1200. Pre-authorization required for major work."
    },
    {
        "id": "POL-008",
        "title": "Life Insurance Benefits",
        "content": "Life insurance provides death benefit to named beneficiaries. Standard waiting period: 6 months for natural death. Accidental death covered from day one. Require birth certificate and identification from beneficiary. Processing time: 2-4 weeks after documentation."
    },
    {
        "id": "POL-009",
        "title": "Partial Approval Reasons",
        "content": "Claims may be partially approved when: claimed amount exceeds policy limit, coverage is partial (e.g., 80/20), deductible is applied, or only portion of claim is covered. Remaining amount may be covered by other insurance. Supplemental coverage can fill gaps."
    },
    {
        "id": "POL-010",
        "title": "Dispute Resolution and Appeals",
        "content": "Disagree with decision? File appeal within 30 days. Provide additional evidence or new information. Go to arbitration for coverage disputes. Filing complaint with state insurance commissioner available if dissatisfied with resolution."
    }
]


class RAGPipeline:
    """Handles embeddings and semantic search using FAISS."""
    
    def __init__(self):
        """Initialize RAG pipeline with embeddings model."""
        self.model = None
        self.index = None
        self.metadata = []
        self.chunks = []
        self.vectorizer = None
        self.doc_vectors = None

        # Use sentence-transformers + FAISS when available; otherwise fallback to TF-IDF.
        self.use_semantic_model = SentenceTransformer is not None and faiss is not None
        if self.use_semantic_model:
            self.model = SentenceTransformer(EMBEDDING_MODEL)
        
        # Try to load existing FAISS index only for semantic mode.
        if self.use_semantic_model and Path(INDEX_PATH).exists() and Path(METADATA_PATH).exists():
            self.load_index()
        else:
            self.create_index()
    
    def create_index(self):
        """Create FAISS index from policy documents."""
        print("🔨 Building policy retrieval index...")
        
        # Prepare documents (split into chunks if needed)
        self.chunks = []
        self.metadata = []
        
        for doc in POLICY_DOCUMENTS:
            # For simplicity, treat each policy as one chunk
            # In production, you'd split into sentences/paragraphs
            chunk_text = f"{doc['title']}\n{doc['content']}"
            self.chunks.append(chunk_text)
            self.metadata.append({
                "id": doc["id"],
                "title": doc["title"],
                "content": doc["content"]
            })
        
        if self.use_semantic_model:
            # Generate embeddings
            print(f"📊 Generating sentence embeddings for {len(self.chunks)} documents...")
            embeddings = self.model.encode(self.chunks, convert_to_numpy=True)

            # Create FAISS index
            dimension = embeddings.shape[1]
            self.index = faiss.IndexFlatL2(dimension)
            self.index.add(embeddings.astype(np.float32))

            # Save index and metadata
            self.save_index()
            print(f"✓ FAISS index created and saved ({len(self.chunks)} documents)")
        else:
            # Fallback index for environments with dependency conflicts.
            self.vectorizer = TfidfVectorizer(stop_words="english")
            self.doc_vectors = self.vectorizer.fit_transform(self.chunks)
            print(f"✓ TF-IDF fallback index ready ({len(self.chunks)} documents)")
    
    def save_index(self):
        """Save FAISS index to disk."""
        if self.index:
            faiss.write_index(self.index, INDEX_PATH)
        with open(METADATA_PATH, "wb") as f:
            pickle.dump({
                "metadata": self.metadata,
                "chunks": self.chunks
            }, f)
    
    def load_index(self):
        """Load existing FAISS index from disk."""
        if not self.use_semantic_model:
            self.create_index()
            return

        print("📂 Loading existing FAISS index...")
        self.index = faiss.read_index(INDEX_PATH)
        with open(METADATA_PATH, "rb") as f:
            data = pickle.load(f)
            self.metadata = data["metadata"]
            self.chunks = data["chunks"]
        print(f"✓ Index loaded ({len(self.chunks)} documents)")
    
    def retrieve(self, query: str, top_k: int = 3) -> list:
        """
        Retrieve top-k most relevant policy documents for a query.
        
        Args:
            query: User query or search string
            top_k: Number of results to return (default: 3)
        
        Returns:
            List of dicts with relevance score and metadata
        """
        results = []

        if self.use_semantic_model:
            if not self.index:
                return []

            # Encode query
            query_embedding = self.model.encode([query], convert_to_numpy=True)

            # Search FAISS index
            distances, indices = self.index.search(query_embedding.astype(np.float32), top_k)

            for distance, idx in zip(distances[0], indices):
                if idx < len(self.metadata):
                    # L2 distance: lower is better
                    # Convert to similarity score (higher is better)
                    similarity_score = 1 / (1 + distance)

                    results.append({
                        "title": self.metadata[idx]["title"],
                        "content": self.metadata[idx]["content"],
                        "policy_id": self.metadata[idx]["id"],
                        "similarity_score": float(similarity_score)
                    })
        else:
            if self.vectorizer is None or self.doc_vectors is None:
                self.create_index()

            query_vector = self.vectorizer.transform([query])
            similarities = cosine_similarity(query_vector, self.doc_vectors)[0]
            top_indices = np.argsort(similarities)[::-1][:top_k]

            for idx in top_indices:
                results.append({
                    "title": self.metadata[idx]["title"],
                    "content": self.metadata[idx]["content"],
                    "policy_id": self.metadata[idx]["id"],
                    "similarity_score": float(similarities[idx])
                })
        
        return results
    
    def get_context_from_query(self, query: str, max_chars: int = 1500) -> str:
        """
        Get relevant policy context for a query.
        
        Args:
            query: User query
            max_chars: Maximum characters to return
        
        Returns:
            Formatted context string
        """
        results = self.retrieve(query, top_k=3)
        
        if not results:
            return "No relevant policies found."
        
        context = "RELEVANT POLICIES:\n" + "=" * 50 + "\n"
        total_chars = 0
        
        for i, result in enumerate(results, 1):
            policy_text = f"\n{i}. {result['title']} (Policy: {result['policy_id']})\n"
            policy_text += f"Relevance: {result['similarity_score']:.0%}\n"
            policy_text += f"{result['content']}\n"
            
            total_chars += len(policy_text)
            if total_chars > max_chars:
                break
            
            context += policy_text
        
        return context


# Global RAG instance
_rag_pipeline = None


def init_rag():
    """Initialize the global RAG pipeline."""
    global _rag_pipeline
    if _rag_pipeline is None:
        _rag_pipeline = RAGPipeline()
    return _rag_pipeline


def retrieve_relevant_policies(query: str, top_k: int = 3) -> list:
    """Retrieve relevant policies for a query."""
    rag = init_rag()
    return rag.retrieve(query, top_k=top_k)


def get_rag_context(query: str) -> str:
    """Get formatted RAG context for a query."""
    rag = init_rag()
    return rag.get_context_from_query(query)


if __name__ == "__main__":
    # Test RAG
    rag = init_rag()
    
    test_queries = [
        "Can I claim for water damage?",
        "What's covered under comprehensive insurance?",
        "How long does claim approval take?"
    ]
    
    for query in test_queries:
        print(f"\n📝 Query: {query}")
        results = rag.retrieve(query, top_k=2)
        for i, result in enumerate(results, 1):
            print(f"\n  {i}. {result['title']} ({result['similarity_score']:.0%})")
            print(f"     {result['content'][:100]}...")
