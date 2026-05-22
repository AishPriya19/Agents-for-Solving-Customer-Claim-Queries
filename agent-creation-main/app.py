"""
Streamlit UI for the AI-powered claim assistant.
Provides a chat interface for customers to interact with the system.
"""

import streamlit as st
from datetime import datetime
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import backend modules
from db import init_database, insert_dummy_claims, get_user_claims, get_conversation_history
from rag import init_rag
from backend import create_assistant


# Configure Streamlit page
st.set_page_config(
    page_title="🏥 Insurance Claim Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .chat-message-user {
        background-color: #e3f2fd;
        padding: 12px;
        border-radius: 8px;
        margin: 8px 0;
        border-left: 4px solid #2196F3;
    }
    
    .chat-message-assistant {
        background-color: #f5f5f5;
        padding: 12px;
        border-radius: 8px;
        margin: 8px 0;
        border-left: 4px solid #4CAF50;
    }
    
    .chat-message-escalation {
        background-color: #fff3e0;
        padding: 12px;
        border-radius: 8px;
        margin: 8px 0;
        border-left: 4px solid #FF9800;
    }
    
    .title-section {
        padding: 20px;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border-radius: 10px;
        margin-bottom: 20px;
    }
    
    .metadata-badge {
        display: inline-block;
        background-color: #e0e0e0;
        padding: 4px 8px;
        border-radius: 4px;
        font-size: 12px;
        margin-right: 8px;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def init_app():
    """Initialize database and RAG pipeline on app startup."""
    init_database()
    insert_dummy_claims()
    init_rag()
    return True


def get_user_session_id():
    """Get or create user session ID."""
    if 'user_id' not in st.session_state:
        st.session_state.user_id = "user_" + datetime.now().strftime("%Y%m%d%H%M%S")
    return st.session_state.user_id


def initialize_chat_state():
    """Initialize chat-related session state."""
    if 'messages' not in st.session_state:
        st.session_state.messages = []
    if 'assistant' not in st.session_state:
        user_id = get_user_session_id()
        st.session_state.assistant = create_assistant(user_id)


def format_message_display(message: dict) -> None:
    """Format and display a single message."""
    role = message.get("role", "")
    content = message.get("content", "")
    metadata = message.get("metadata", {})
    
    if role == "user":
        with st.container():
            st.markdown(f'<div class="chat-message-user"><strong>You:</strong> {content}</div>', 
                       unsafe_allow_html=True)
    
    elif role == "assistant":
        # Check if escalated
        is_escalated = metadata.get("escalated", False)
        
        if is_escalated:
            st.markdown(f'<div class="chat-message-escalation">'
                       f'<strong>🎯 Support Team:</strong> {content}</div>', 
                       unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="chat-message-assistant">'
                       f'<strong>🤖 AI Assistant:</strong> {content}</div>', 
                       unsafe_allow_html=True)
        
        # Display metadata badges
        if metadata:
            cols = st.columns([1, 6])
            with cols[0]:
                badges = []
                if intent := metadata.get("intent"):
                    badges.append(f'<span class="metadata-badge">Intent: {intent.upper()}</span>')
                if claim_id := metadata.get("claim_id"):
                    badges.append(f'<span class="metadata-badge">Claim: {claim_id}</span>')
                if ticket_id := metadata.get("ticket_id"):
                    badges.append(f'<span class="metadata-badge">Ticket: {ticket_id}</span>')
                
                if badges:
                    st.markdown(" ".join(badges), unsafe_allow_html=True)


def display_chat_history():
    """Display all messages in the current session."""
    if st.session_state.messages:
        for message in st.session_state.messages:
            format_message_display(message)
    else:
        st.info("👋 Welcome! Start by asking about your claims, coverage, or any insurance questions.")


def handle_user_input(user_input: str) -> None:
    """Process user input and generate response."""
    if not user_input.strip():
        return
    
    # Add user message to session
    st.session_state.messages.append({
        "role": "user",
        "content": user_input,
        "metadata": {}
    })
    
    # Show loading indicator
    with st.spinner("🤔 Processing your query..."):
        # Get assistant response
        assistant = st.session_state.assistant
        response, metadata = assistant.process_query(user_input)
        
        # Add assistant response to session
        st.session_state.messages.append({
            "role": "assistant",
            "content": response,
            "metadata": metadata
        })


def display_sidebar():
    """Display sidebar with user info and options."""
    with st.sidebar:
        st.markdown("### 📋 Assistant Info")

        openrouter_enabled = os.getenv("OPENROUTER_ENABLED", "true").lower() == "true"
        if openrouter_enabled:
            st.success("Mode: Online (OpenRouter enabled)")
        else:
            st.warning("Mode: Offline (OpenRouter disabled)")
        
        user_id = get_user_session_id()
        st.text(f"User ID: {user_id}")
        
        # Display interaction count
        assistant = st.session_state.assistant
        st.metric("Interactions", len(st.session_state.messages) // 2)
        
        # Current claim info
        if assistant.current_claim:
            st.markdown("### 📌 Current Claim")
            claim = assistant.current_claim
            
            # Status with color coding
            status_colors = {
                "approved": "🟢",
                "pending": "🟡",
                "denied": "🔴",
                "partially_approved": "🟠"
            }
            status_emoji = status_colors.get(claim.get("status"), "⚪")
            
            st.write(f"**ID:** {claim.get('claim_id')}")
            st.write(f"**Status:** {status_emoji} {claim.get('status').upper()}")
            st.write(f"**Total Amount:** ${claim.get('total_amount', 0):,}")
            st.write(f"**Approved:** ${claim.get('approved_amount', 0):,}")
            st.write(f"**Created:** {claim.get('created_at')}")
            st.write(f"**Reason:** {claim.get('reason')}")
        
        # Available sample claims
        st.markdown("### 📚 Sample Claims")
        st.text("You can ask about:")
        st.text("• CLM-001 (approved)")
        st.text("• CLM-002 (pending)")
        st.text("• CLM-003 (partial)")
        st.text("• CLM-004 (denied)")
        st.text("• CLM-005 (approved)")
        st.text("• CLM-006 (pending)")
        
        # Options
        st.markdown("### ⚙️ Options")
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("🗑️ Clear Chat"):
                st.session_state.messages = []
                st.session_state.assistant = create_assistant(get_user_session_id())
                st.rerun()
        
        with col2:
            if st.button("🔄 New Session"):
                del st.session_state.user_id
                del st.session_state.messages
                del st.session_state.assistant
                st.rerun()
        
        # Sample questions
        st.markdown("### 💡 Sample Questions")
        sample_questions = [
            "What's the status of CLM-001?",
            "Can I claim for water damage?",
            "Why was my claim partially approved?",
            "What does comprehensive coverage include?"
        ]
        
        for question in sample_questions:
            if st.button(question, use_container_width=True, key=f"q_{question}"):
                st.session_state.input_text = question
                st.rerun()


def main():
    """Main Streamlit application."""
    # Initialize app
    init_app()
    initialize_chat_state()
    
    # Display sidebar
    display_sidebar()
    
    # Main content area
    st.markdown("""
    <div class="title-section">
        <h1>🤖 AI-Powered Insurance Claim Assistant</h1>
        <p>Chat with our intelligent assistant to check claim status, understand coverage, and get support.</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Display chat history
    display_chat_history()
    
    # Input section
    st.markdown("---")

    # Use a form to safely submit and clear input without mutating widget state.
    with st.form("chat_form", clear_on_submit=True):
        col1, col2 = st.columns([5, 1])

        with col1:
            user_input = st.text_input(
                "Your message:",
                placeholder="Ask about your claim, coverage, or anything else..."
            )

        with col2:
            send_button = st.form_submit_button("📤 Send", use_container_width=True)

    if send_button and user_input:
        handle_user_input(user_input)
        st.rerun()
    
    # Footer
    st.markdown("---")
    st.markdown("""
    <div style="text-align: center; color: #666; font-size: 12px;">
        <p>💬 This is an AI assistant. For complex issues, you will be automatically escalated to a human specialist.</p>
        <p>🔒 Your data is secure and stored locally in our database.</p>
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
