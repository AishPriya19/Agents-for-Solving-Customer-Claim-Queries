# 🚀 Quick Start Guide - 5 Minutes to Running

Follow these steps to get the AI Claim Assistant running locally.

## Step 1: Setup (2 minutes)

```bash
# Navigate to the project folder
cd claim_assistant

# Create virtual environment
python -m venv venv

# Activate it
# On Windows PowerShell:
.\venv\Scripts\Activate.ps1
# On Windows CMD:
venv\Scripts\activate.bat
# On Mac/Linux:
source venv/bin/activate
```

## Step 2: Install Dependencies (1 minute)

```bash
pip install -r requirements.txt
```

> Note: First install downloads Sentence Transformers model (~400MB). Takes 1-2 minutes.

## Step 3: Setup API Key (1 minute)

```bash
# Copy the template
cp .env.example .env

# Edit .env and add your key:
# OPENROUTER_API_KEY=sk-or-v1-xxxxx

# Get a free key from: https://openrouter.io
```

## Step 4: Run the App (1 minute)

```bash
streamlit run app.py
```

The app will open at: `http://localhost:8501`

---

## 🎯 Test It Now!

1. **Ask about a claim:**
   ```
   "What's the status of CLM-001?"
   ```
   Expected: Status is APPROVED for $5,000

2. **Ask about coverage:**
   ```
   "Can I claim for water damage?"
   ```
   Expected: Yes, with details about deductible and coverage

3. **Test escalation (with frustration):**
   ```
   "I'm very frustrated! Why was my CLM-002 denied?"
   ```
   Expected: Ticket created and escalated

---

## 📊 What Happens Behind the Scenes?

```
Your Message
    ↓
✓ Intent Detection (is it about status? coverage? frustration?)
✓ Claim Lookup (finds your claim from database)
✓ Sentiment Analysis (detects emotion)
✓ Policy Search (finds relevant policies via FAISS)
✓ AI Response (calls OpenRouter API with context)
✓ Smart Escalation (escalates if needed)
    ↓
Your Response
```

---

## 🆘 Troubleshooting

### "No module named streamlit"
```bash
pip install -r requirements.txt
```

### "OPENROUTER_API_KEY not set"
- Check your `.env` file exists
- Make sure it has: `OPENROUTER_API_KEY=sk-or-v1-xxxxx`
- Restart Streamlit: `streamlit run app.py`

### "Slow first response"
- Sentence Transformers model is loading (~400MB)
- This happens once - subsequent responses are faster

### "Connection error"
- Check internet connection
- Verify OpenRouter API key is correct
- Try: `curl https://openrouter.io/api/v1/models`

---

## 💡 Sample Questions to Try

```
📌 Status Questions:
- "What's the status of CLM-001?"
- "When will I get my payment?"

📌 Coverage Questions:
- "Is water damage covered?"
- "What's included in health insurance?"

📌 Explanation Questions:
- "Why was my claim partially approved?"
- "Why was I denied?"

📌 Escalation (Frustration):
- "I'm very upset about this decision!"
- "I need to speak with a manager!"
```

---

## 🏗️ Project Files

```
claim_assistant/
├── app.py              ← Streamlit chat interface
├── backend.py          ← AI logic & orchestration
├── db.py               ← Database (SQLite)
├── rag.py              ← Policy search (FAISS)
├── memory.py           ← Conversation history
├── escalation.py       ← Smart escalation logic
├── requirements.txt    ← Dependencies
├── .env.example        ← Environment template
├── README.md           ← Full documentation
├── QUICKSTART.md       ← This file
└── claims.db           ← Database (auto-created)
```

---

## 🎯 What You Can Do

✅ Check claim status in real-time
✅ Get policy explanations instantly
✅ Understand why claims were approved/denied/partial
✅ Multi-turn conversations with context
✅ Automatic escalation to human specialist
✅ View conversation history
✅ Switch between different users

---

## 🔧 Next Steps

Once running, you can:

1. **Customize Claims**: Edit `db.py` to add your claims
2. **Add Policies**: Edit `rag.py` to add policy documents
3. **Change Model**: Edit `backend.py` to use different OpenRouter models
4. **Deploy**: Use Streamlit Cloud or Docker for production

---

## 📞 Need Help?

- **Streamlit Docs**: https://docs.streamlit.io
- **OpenRouter**: https://openrouter.io
- **FAISS**: https://github.com/facebookresearch/faiss
- **Full README**: See `README.md` in project folder

---

**You're all set! 🎉**

Try asking: `"What's the status of CLM-001?"` to see it in action!
