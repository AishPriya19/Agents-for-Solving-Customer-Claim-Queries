# 🤖 AI-Powered Insurance Claim Assistant

A full-stack, AI-powered customer claim support system built with Streamlit, Python, and OpenRouter. The application provides intelligent claim status tracking, policy explanation, and automatic escalation for complex issues.

---

## ✨ Features

✅ **AI-Powered Chat Interface** - Natural language interaction using OpenRouter API
✅ **Claim Management** - SQLite database with real claim data
✅ **RAG Pipeline** - FAISS + Sentence Transformers for policy knowledge retrieval
✅ **Conversation Memory** - Multi-turn conversation support with context awareness
✅ **Intent Detection** - Automatically identifies query type (status, coverage, explanation, etc.)
✅ **Smart Escalation** - Detects frustration and complex issues, creates support tickets
✅ **Sentiment Analysis** - Analyzes customer emotion for appropriate responses
✅ **Fallback Responses** - Graceful handling when API fails
✅ **Multi-User Support** - Separate session management for different users

---

## 📁 Project Structure

```
claim_assistant/
├── app.py                 # Streamlit UI (chat interface)
├── backend.py             # Core logic orchestrator
├── db.py                  # SQLite database operations
├── rag.py                 # FAISS + Sentence Transformers RAG
├── memory.py              # Conversation memory & context builder
├── escalation.py          # Sentiment analysis & escalation logic
├── requirements.txt       # Python dependencies
├── .env.example           # Environment variable template
├── claims.db              # SQLite database (auto-created)
├── faiss_index.bin        # FAISS index (auto-created)
├── faiss_metadata.pkl     # Policy metadata (auto-created)
└── README.md              # This file
```

---

## 🏗️ Architecture

### Module Overview

#### 1. **app.py** (Streamlit UI)
- Chat interface with message history
- Sidebar showing claim details and sample claims
- User session management
- Color-coded messages (user/assistant/escalation)
- Sample question buttons

#### 2. **backend.py** (Orchestrator)
- `ClaimAssistant` class - Main logic engine
- Intent detection (status, coverage, explanation, escalation, general)
- Claim reference extraction from queries
- RAG context retrieval
- OpenRouter API integration
- Fallback response generation

#### 3. **db.py** (Database)
- Claims table (6 dummy claims)
- Tickets table (escalations)
- Conversations table (chat history)
- CRUD operations
- Query search functionality

#### 4. **rag.py** (Retrieval-Augmented Generation)
- FAISS index for vector similarity search
- Sentence Transformers embeddings (all-MiniLM-L6-v2)
- 10 sample policy documents
- Top-k policy retrieval
- Index persistence

#### 5. **memory.py** (Conversation Management)
- `ConversationMemory` - sliding window of recent messages
- `ContextBuilder` - constructs AI prompts with context
- System prompt design
- Reference extraction from history

#### 6. **escalation.py** (Smart Escalation)
- `SentimentAnalyzer` - detects frustration keywords
- `ComplexityDetector` - identifies complex queries
- `TicketManager` - formats escalation tickets
- `EscalationHandler` - orchestrates evaluation

---

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- pip (Python package manager)
- OpenRouter API key (get free: https://openrouter.io)

### Installation

1. **Clone/Extract the project:**
```bash
cd claim_assistant
```

2. **Create virtual environment (recommended):**
```bash
python -m venv venv
# On Windows:
venv\Scripts\activate
# On Mac/Linux:
source venv/bin/activate
```

3. **Install dependencies:**
```bash
pip install -r requirements.txt
```

4. **Setup environment variables:**
```bash
# Copy template
cp .env.example .env

# Edit .env and add your OpenRouter API key
# OPENROUTER_API_KEY=your-key-here
```

5. **Run the app:**
```bash
streamlit run app.py
```

6. **Open in browser:**
```
http://localhost:8501
```

---

## 📝 Sample Claims

The app includes 6 dummy claims for testing:

| Claim ID | User | Status | Amount | Description |
|----------|------|--------|--------|-------------|
| CLM-001 | user_123 | ✅ Approved | $5,000 | Car accident - comprehensive |
| CLM-002 | user_456 | ⏳ Pending | $8,000 | Medical expenses |
| CLM-003 | user_123 | 🟠 Partial | $3,000 | Water damage - homeowners |
| CLM-004 | user_789 | ❌ Denied | $2,500 | Not covered under policy |
| CLM-005 | user_456 | ✅ Approved | $1,500 | Dental treatment |
| CLM-006 | user_123 | ⏳ Pending | $6,000 | Life insurance benefit |

**Try asking:**
- "What's the status of CLM-001?"
- "Can I claim for water damage?"
- "Why was my claim partially approved?"

---

## 🔄 How It Works

### Query Processing Flow

```
User Input
    ↓
Intent Detection (status/coverage/explanation/escalation/general)
    ↓
Claim Reference Extraction (look for CLM-XXX or from history)
    ↓
Escalation Evaluation (sentiment + complexity check)
    ├→ Should Escalate? → Create Ticket → Return Escalation Message
    └→ Continue? → Get RAG Context (if coverage/explanation)
         ↓
Build AI Prompt (with claim data + policies + conversation history)
    ↓
Call OpenRouter API (openrouter/free model)
    ↓
Save to Memory & Database
    ↓
Return Response to User
```

---

## 🎯 Intent Examples

| Intent | Example Query | Response |
|--------|---------------|----------|
| **status** | "What's my claim status?" | Retrieves from DB, explains timeline |
| **coverage** | "Is water damage covered?" | Uses RAG to find policy, explains coverage |
| **explanation** | "Why was I partially approved?" | Combines DB + RAG, explains decision |
| **escalation** | "I'm very frustrated!" | Detects sentiment, creates ticket |
| **general** | "How does your system work?" | General Q&A |

---

## 🎛️ Escalation Triggers

The system automatically escalates to a human specialist when:

1. **Frustration Detected** - Keywords: "angry", "frustrated", "demand", etc.
2. **Complex Query** - Keywords: "dispute", "appeal", "lawsuit", etc.
3. **Denied Claims** - Automatic review for denied claims
4. **High-Value Claims** - Claims > $5,000
5. **Multiple Interactions** - Escalate after 3+ messages

---

## 📊 Database Schema

### claims table
```sql
CREATE TABLE claims (
    claim_id TEXT PRIMARY KEY,
    user_id TEXT,
    status TEXT,                    -- approved/pending/denied/partially_approved
    total_amount INTEGER,
    approved_amount INTEGER,
    reason TEXT,
    created_at TEXT,
    description TEXT
)
```

### tickets table
```sql
CREATE TABLE tickets (
    ticket_id TEXT PRIMARY KEY,     -- TKT-20240101120000
    user_id TEXT,
    claim_id TEXT,
    user_query TEXT,
    summary TEXT,
    status TEXT,                    -- open/resolved/closed
    created_at TEXT
)
```

### conversations table
```sql
CREATE TABLE conversations (
    id INTEGER PRIMARY KEY,
    user_id TEXT,
    role TEXT,                      -- user/assistant
    message TEXT,
    timestamp TEXT
)
```

---

## 🧠 RAG Pipeline

### Supported Topics (Policy Documents)

The system has knowledge about:
- Vehicle Comprehensive Coverage
- Health Insurance Medical Expenses
- Homeowners Liability Coverage
- Water Damage and Flooding
- Claim Approval Process
- Exclusions and Limitations
- Dental Treatment Coverage
- Life Insurance Benefits
- Partial Approval Reasons
- Dispute Resolution and Appeals

Each policy is embedded using Sentence Transformers and searchable via FAISS.

---

## 🛠️ Customization

### Add Custom Claims
Edit `db.py`, function `insert_dummy_claims()`:
```python
dummy_claims = [
    {
        "claim_id": "CLM-XXX",
        "user_id": "user_123",
        "status": "approved",
        "total_amount": 5000,
        ...
    }
]
```

### Add Policy Documents
Edit `rag.py`, variable `POLICY_DOCUMENTS`:
```python
POLICY_DOCUMENTS = [
    {
        "id": "POL-XXX",
        "title": "Your Policy Title",
        "content": "Your policy details here..."
    }
]
```

### Change AI Model
Edit `backend.py`:
```python
MODEL = "openrouter/free"  # Change to other models
```

### Adjust Escalation Sensitivity
Edit `app.py`, call to `backend.process_query()`:
```python
# Change sensitivity level
escalation_eval = evaluate_escalation(query, claim_data, sensitivity="high")
```

---

## 🐛 Troubleshooting

### API Key Not Working
```bash
# Check your .env file has the correct key
cat .env

# Verify OpenRouter account has credits
# Get key from: https://openrouter.io/
```

### FAISS Index Not Created
```bash
# Delete and regenerate
rm faiss_index.bin faiss_metadata.pkl

# Restart the app
streamlit run app.py
```

### Import Errors
```bash
# Reinstall dependencies
pip install -r requirements.txt --upgrade --force-reinstall
```

### Slow Responses
- First response is slow because Sentence Transformers model downloads (~400MB)
- Subsequent responses are faster
- Use lighter model if needed: change `EMBEDDING_MODEL` in `rag.py`

---

## 🔐 Security Notes

- API key stored in `.env` file (never commit this)
- Database stored locally (`claims.db`)
- Conversation history stored in SQLite
- No sensitive data transmitted outside your system
- OpenRouter API call is encrypted (HTTPS)

---

## 📈 Performance Tips

1. **First Run**: Downloading Sentence Transformers model (~400MB) - takes 1-2 minutes
2. **API Calls**: OpenRouter free model is slower but works well
3. **Large Claims Table**: Current setup handles up to 10K claims efficiently
4. **Scaling**: For production, consider:
   - PostgreSQL instead of SQLite
   - Redis for conversation caching
   - Pgvector for vector storage
   - Async API calls

---

## 📞 Support

For issues or questions:
1. Check troubleshooting section above
2. Review OpenRouter documentation: https://openrouter.io/docs
3. Check Streamlit docs: https://docs.streamlit.io
4. Check Sentence Transformers: https://huggingface.co/sentence-transformers

---

## 📄 License

This project is provided as-is for educational and commercial use.

---

## 🎓 Learning Resources

- **Streamlit**: https://docs.streamlit.io
- **FAISS**: https://github.com/facebookresearch/faiss
- **Sentence Transformers**: https://www.sbert.net
- **OpenRouter**: https://openrouter.io
- **SQLite**: https://www.sqlite.org/docs.html

---

**Happy chatting! 🚀**
