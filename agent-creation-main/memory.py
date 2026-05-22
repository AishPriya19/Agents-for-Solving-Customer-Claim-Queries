"""
Memory module for managing conversation context and chat history.
Stores recent messages for multi-turn conversation support.
"""

import json
from datetime import datetime
from typing import List, Dict
from collections import deque


class ConversationMemory:
    """Manages conversation history with a sliding window of recent messages."""
    
    def __init__(self, max_messages: int = 20):
        """
        Initialize conversation memory.
        
        Args:
            max_messages: Maximum number of messages to keep in memory
        """
        self.max_messages = max_messages
        self.messages: Dict[str, deque] = {}  # user_id -> deque of messages
    
    def add_message(self, user_id: str, role: str, content: str, metadata: dict = None):
        """
        Add a message to conversation history.
        
        Args:
            user_id: User identifier
            role: 'user' or 'assistant'
            content: Message content
            metadata: Optional metadata (e.g., claim_id, sentiment)
        """
        if user_id not in self.messages:
            self.messages[user_id] = deque(maxlen=self.max_messages)
        
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        
        self.messages[user_id].append(message)
    
    def get_history(self, user_id: str, last_n: int = None) -> List[Dict]:
        """
        Get conversation history for a user.
        
        Args:
            user_id: User identifier
            last_n: Get last N messages (default: all)
        
        Returns:
            List of messages
        """
        if user_id not in self.messages:
            return []
        
        history = list(self.messages[user_id])
        if last_n:
            history = history[-last_n:]
        
        return history
    
    def get_context_string(self, user_id: str, last_n: int = 10) -> str:
        """
        Get formatted context string for AI model.
        
        Args:
            user_id: User identifier
            last_n: Number of recent messages to include
        
        Returns:
            Formatted context string
        """
        history = self.get_history(user_id, last_n=last_n)
        
        if not history:
            return "No previous conversation context."
        
        context = "CONVERSATION HISTORY:\n" + "=" * 50 + "\n"
        
        for msg in history:
            role = msg["role"].upper()
            content = msg["content"]
            # Truncate long messages
            if len(content) > 200:
                content = content[:200] + "..."
            context += f"{role}: {content}\n"
        
        return context
    
    def clear_history(self, user_id: str):
        """Clear conversation history for a user."""
        if user_id in self.messages:
            self.messages[user_id].clear()
    
    def get_last_message(self, user_id: str, role: str = None):
        """
        Get the last message (optionally of a specific role).
        
        Args:
            user_id: User identifier
            role: Optional role filter ('user' or 'assistant')
        
        Returns:
            Last message or None
        """
        history = self.get_history(user_id)
        if not history:
            return None
        
        if role:
            for msg in reversed(history):
                if msg["role"] == role:
                    return msg
            return None
        
        return history[-1]
    
    def extract_references(self, user_id: str) -> Dict:
        """
        Extract references to previous claims/entities from conversation.
        
        Args:
            user_id: User identifier
        
        Returns:
            Dict with extracted references (claim_ids, entities)
        """
        history = self.get_history(user_id)
        references = {
            "claim_ids": [],
            "entities": []
        }
        
        # Look for claim references in metadata
        for msg in history:
            metadata = msg.get("metadata", {})
            if "claim_id" in metadata:
                references["claim_ids"].append(metadata["claim_id"])
            if "entity" in metadata:
                references["entities"].append(metadata["entity"])
        
        # Return unique values
        references["claim_ids"] = list(set(references["claim_ids"]))
        references["entities"] = list(set(references["entities"]))
        
        return references


class ContextBuilder:
    """Builds context for AI model from multiple sources."""
    
    @staticmethod
    def build_system_prompt() -> str:
        """Build system prompt for the AI model."""
        return """You are an intelligent customer claims support assistant for an insurance company.
Your role is to:
1. Help customers understand their claims
2. Provide policy information when asked
3. Explain claim decisions (approval, denial, partial approval)
4. Answer questions about coverage
5. Escalate complex issues professionally

Guidelines:
- Be empathetic and professional
- Use provided context (policies, claim data) to answer accurately
- If unsure, acknowledge limitations and offer to escalate
- Provide clear, concise explanations
- For denied claims, always explain the reason
- For partial approvals, clarify what's covered and what isn't

Keep responses under 200 words unless more detail is needed."""
    
    @staticmethod
    def build_context(
        claim_data: Dict = None,
        rag_context: str = None,
        conversation_history: str = None,
        user_sentiment: str = None
    ) -> str:
        """
        Build comprehensive context for the AI model.
        
        Args:
            claim_data: Current claim information
            rag_context: Retrieved policy information
            conversation_history: Previous messages
            user_sentiment: Detected user sentiment
        
        Returns:
            Formatted context string
        """
        context_parts = []
        
        # Add user sentiment if detected
        if user_sentiment:
            context_parts.append(f"⚠️ DETECTED SENTIMENT: {user_sentiment}\n")
        
        # Add claim data if available
        if claim_data:
            context_parts.append("CURRENT CLAIM:\n" + "=" * 50)
            context_parts.append(f"Claim ID: {claim_data.get('claim_id')}")
            context_parts.append(f"Status: {claim_data.get('status')}")
            context_parts.append(f"Total Amount: ${claim_data.get('total_amount', 0)}")
            context_parts.append(f"Approved Amount: ${claim_data.get('approved_amount', 0)}")
            context_parts.append(f"Reason: {claim_data.get('reason')}")
            context_parts.append(f"Description: {claim_data.get('description')}\n")
        
        # Add RAG context
        if rag_context:
            context_parts.append(rag_context)
        
        # Add conversation history
        if conversation_history:
            context_parts.append("\n" + conversation_history)
        
        return "\n".join(filter(None, context_parts))
    
    @staticmethod
    def build_prompt_for_escalation(
        user_query: str,
        claim_info: Dict = None,
        reason: str = "Complex issue requiring specialist review"
    ) -> str:
        """
        Build summary for escalation ticket.
        
        Args:
            user_query: Original user query
            claim_info: Claim information
            reason: Reason for escalation
        
        Returns:
            Formatted escalation summary
        """
        summary = f"ESCALATION REQUEST\n"
        summary += f"Time: {datetime.now().isoformat()}\n"
        summary += f"Reason: {reason}\n"
        summary += f"User Query: {user_query}\n"
        
        if claim_info:
            summary += f"Claim ID: {claim_info.get('claim_id')}\n"
            summary += f"Claim Status: {claim_info.get('status')}\n"
            summary += f"Claim Amount: ${claim_info.get('total_amount', 0)}\n"
        
        return summary


# Global memory instance
_memory = None


def init_memory(max_messages: int = 20) -> ConversationMemory:
    """Initialize global memory instance."""
    global _memory
    if _memory is None:
        _memory = ConversationMemory(max_messages=max_messages)
    return _memory


def add_to_memory(user_id: str, role: str, content: str, metadata: dict = None):
    """Add message to memory."""
    memory = init_memory()
    memory.add_message(user_id, role, content, metadata)


def get_memory_context(user_id: str, last_n: int = 10) -> str:
    """Get conversation context from memory."""
    memory = init_memory()
    return memory.get_context_string(user_id, last_n=last_n)


def get_conversation_history(user_id: str) -> List[Dict]:
    """Get full conversation history."""
    memory = init_memory()
    return memory.get_history(user_id)


if __name__ == "__main__":
    # Test memory
    memory = init_memory()
    
    # Add some test messages
    memory.add_message("user_123", "user", "What's the status of my claim?", {"claim_id": "CLM-001"})
    memory.add_message("user_123", "assistant", "Your claim CLM-001 is approved for $5000.")
    memory.add_message("user_123", "user", "When will I receive the payment?")
    
    # Get history
    history = memory.get_history("user_123")
    print(f"Messages: {len(history)}")
    for msg in history:
        print(f"  {msg['role']}: {msg['content']}")
    
    # Get context string
    context = memory.get_context_string("user_123")
    print(f"\n{context}")
