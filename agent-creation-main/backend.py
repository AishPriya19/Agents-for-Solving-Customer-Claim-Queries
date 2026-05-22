"""
Backend logic for the AI claim assistant.
Orchestrates database, RAG, memory, escalation, and AI model integration.
"""

import os
import re
from typing import Dict, Tuple, List
import requests
import json

# Import custom modules
from db import (
    get_user_claims, get_claim_by_id, search_claims,
    create_escalation_ticket, save_conversation, get_conversation_history,
    get_recent_claims
)
from rag import get_rag_context, retrieve_relevant_policies
from memory import (
    init_memory, add_to_memory, get_memory_context, get_conversation_history as get_mem_history
)
from escalation import (
    init_escalation, evaluate_escalation, TicketManager
)

# OpenRouter API configuration
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_API_URL = "https://openrouter.io/api/v1/chat/completions"
MODEL = "openrouter/free"  # Free model from OpenRouter
OPENROUTER_ENABLED = os.getenv("OPENROUTER_ENABLED", "true").lower() == "true"

# Initialize modules
memory = init_memory()
escalation_handler = init_escalation()


class ClaimAssistant:
    """Main AI assistant for claim support."""
    
    def __init__(self, user_id: str):
        """Initialize assistant for a specific user."""
        self.user_id = user_id
        self.current_claim = None
        self.interaction_count = 0
    
    def detect_intent(self, query: str) -> str:
        """
        Detect the intent of user query.
        
        Returns: 'status', 'coverage', 'explanation', 'escalation', 'general'
        """
        query_lower = query.lower()
        
        # Status check keywords
        if any(word in query_lower for word in ["status", "where is", "when will", "how long", "update", "progress"]):
            return "status"
        
        # Coverage keywords
        if any(word in query_lower for word in ["covered", "coverage", "policy", "included", "does it cover", "will it cover"]):
            return "coverage"
        
        # Explanation keywords
        if any(word in query_lower for word in ["why", "explain", "reason", "partial", "denied", "rejected", "approved"]):
            return "explanation"
        
        # Escalation keywords
        if any(word in query_lower for word in ["speak", "manager", "supervisor", "complaint", "appeal", "dispute"]):
            return "escalation"
        
        return "general"
    
    def extract_claim_reference(self, query: str) -> str:
        """Extract claim ID from query."""
        # Support formats like CLM-001, CLM001, clm 001, clm-1
        match = re.search(r'\bCLM[\s-]?(\d{1,4})\b', query, re.IGNORECASE)
        if match:
            claim_num = int(match.group(1))
            return f"CLM-{claim_num:03d}"
        
        # If no explicit reference, try to find from conversation history
        memory_context = memory.get_history(self.user_id)
        for msg in reversed(memory_context):
            metadata = msg.get("metadata", {})
            if "claim_id" in metadata:
                return metadata["claim_id"]
        
        return None
    
    def get_relevant_claim(self, query: str) -> Dict:
        """Get the most relevant claim for a query."""
        claim_id = self.extract_claim_reference(query)
        
        if claim_id:
            claim = get_claim_by_id(claim_id)
            if claim:
                return claim

        # If no explicit reference, prefer this user's most recent claim.
        user_claims = get_user_claims(self.user_id)
        if user_claims:
            # Time-hint phrases map to most recent claim.
            query_lower = query.lower()
            if any(hint in query_lower for hint in ["last week", "yesterday", "recent", "latest", "filed"]):
                return user_claims[0]

            return user_claims[0]  # Return most recent

        # For demo users without linked claims, try keyword-based matching across claims.
        query_lower = query.lower()
        expanded_terms = []

        if any(term in query_lower for term in ["motor", "car", "vehicle", "auto"]):
            expanded_terms.extend(["car", "vehicle", "collision", "comprehensive"])
        if any(term in query_lower for term in ["health", "medical", "hospital"]):
            expanded_terms.extend(["health", "medical", "hospital"])
        if any(term in query_lower for term in ["home", "property", "water"]):
            expanded_terms.extend(["property", "water", "homeowners"])
        if any(term in query_lower for term in ["life", "benefit"]):
            expanded_terms.extend(["life", "benefit"])

        words = [w for w in re.findall(r"[a-zA-Z]+", query_lower) if len(w) > 3]
        expanded_terms.extend(words[:5])

        scored = {}
        for term in dict.fromkeys(expanded_terms):
            for claim in search_claims(term):
                cid = claim.get("claim_id")
                scored[cid] = scored.get(cid, {"score": 0, "claim": claim})
                scored[cid]["score"] += 1

        if scored:
            best = max(scored.values(), key=lambda x: x["score"])
            return best["claim"]

        # Final fallback: recent claim in database.
        recent_claims = get_recent_claims(limit=1)
        if recent_claims:
            return recent_claims[0]
        
        return None
    
    def build_ai_prompt(
        self,
        query: str,
        intent: str,
        claim_data: Dict = None,
        rag_context: str = None
    ) -> str:
        """Build the final prompt for the AI model."""
        from memory import ContextBuilder
        
        # Build system context
        system_prompt = ContextBuilder.build_system_prompt()
        
        # Detect sentiment
        sentiment, _ = escalation_handler.sentiment_analyzer.analyze(query)
        
        # Build full context
        context = ContextBuilder.build_context(
            claim_data=claim_data,
            rag_context=rag_context,
            conversation_history=get_memory_context(self.user_id, last_n=5),
            user_sentiment=sentiment
        )
        
        # Build intent-specific prompt
        intent_prompts = {
            "status": "The user is asking about claim status. Provide a clear status update with timeline information.",
            "coverage": "The user is asking about coverage. Refer to the provided policy documents to explain what's covered.",
            "explanation": "The user is asking for explanation of a decision. Be clear about why the claim was approved/denied/partially approved.",
            "general": "The user has a general question about their claim or our services.",
            "escalation": "This query requires special attention. Provide empathetic response and be prepared for escalation."
        }
        
        intent_instruction = intent_prompts.get(intent, "")
        
        # Construct final prompt
        final_prompt = f"""{system_prompt}

{context}

INTENT: {intent.upper()}
{intent_instruction}

USER QUERY: {query}

Respond naturally and helpfully. Keep response concise unless more detail is needed."""
        
        return final_prompt
    
    def call_openrouter_api(self, messages: List[Dict]) -> Tuple[str, bool]:
        """
        Call OpenRouter API for AI response.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
        
        Returns:
            Tuple of (response_text, success_flag)
        """
        if not OPENROUTER_ENABLED:
            return ("⚠️ OpenRouter disabled (offline mode).", False)

        if not OPENROUTER_API_KEY:
            return (
                "⚠️ API key not configured. Please set OPENROUTER_API_KEY environment variable.",
                False
            )
        
        try:
            headers = {
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json"
            }
            
            data = {
                "model": MODEL,
                "messages": messages,
                "temperature": 0.7,
                "max_tokens": 500,
                "top_p": 0.9
            }
            
            response = requests.post(
                OPENROUTER_API_URL,
                headers=headers,
                json=data,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                if "choices" in result and len(result["choices"]) > 0:
                    return result["choices"][0]["message"]["content"], True
                else:
                    return "Error: Unexpected API response format", False
            else:
                error_msg = f"API Error {response.status_code}: {response.text}"
                return error_msg, False
        
        except requests.exceptions.Timeout:
            return "⚠️ API request timed out. Please try again.", False
        except requests.exceptions.ConnectionError:
            return "⚠️ Connection error. Please check your internet connection.", False
        except Exception as e:
            return f"⚠️ Error calling AI model: {str(e)}", False
    
    def process_query(self, user_query: str) -> Tuple[str, Dict]:
        """
        Process user query and generate response.
        
        Args:
            user_query: User's input query
        
        Returns:
            Tuple of (response_text, metadata_dict)
        """
        metadata = {
            "intent": None,
            "claim_id": None,
            "escalated": False,
            "ticket_id": None,
            "error": None
        }
        
        self.interaction_count += 1
        
        try:
            # Step 1: Detect intent
            intent = self.detect_intent(user_query)
            metadata["intent"] = intent
            
            # Step 2: Get relevant claim
            claim_data = self.get_relevant_claim(user_query)
            if claim_data:
                metadata["claim_id"] = claim_data.get("claim_id")
                self.current_claim = claim_data

            # For status queries, return deterministic DB response first.
            if intent == "status":
                if claim_data:
                    response = (
                        f"Your claim {claim_data.get('claim_id')} is currently "
                        f"{claim_data.get('status')}. Total amount: ${claim_data.get('total_amount', 0):,}. "
                        f"Approved amount: ${claim_data.get('approved_amount', 0):,}."
                    )

                    add_to_memory(self.user_id, "user", user_query, {"claim_id": metadata["claim_id"]})
                    add_to_memory(self.user_id, "assistant", response)
                    save_conversation(self.user_id, "user", user_query)
                    save_conversation(self.user_id, "assistant", response)
                    return response, metadata

                response = (
                    "I could not find that claim ID. Please share it as CLM-001 "
                    "(formats like 'clm 001' also work)."
                )
                add_to_memory(self.user_id, "user", user_query, {"claim_id": metadata["claim_id"]})
                add_to_memory(self.user_id, "assistant", response)
                save_conversation(self.user_id, "user", user_query)
                save_conversation(self.user_id, "assistant", response)
                return response, metadata
            
            # Step 3: Evaluate for escalation
            escalation_eval = evaluate_escalation(
                user_query,
                claim_data,
                sensitivity="medium"
            )
            
            # Step 4: Check if should escalate
            if escalation_eval["should_escalate"]:
                ticket_id = create_escalation_ticket(
                    user_id=self.user_id,
                    user_query=user_query,
                    claim_id=metadata["claim_id"],
                    summary=escalation_eval["escalation_reason"]
                )
                
                metadata["escalated"] = True
                metadata["ticket_id"] = ticket_id
                
                response = TicketManager.format_escalation_response(
                    ticket_id,
                    priority=escalation_eval["priority"]
                )
            
            else:
                # Step 5: Get RAG context for coverage questions
                rag_context = None
                if intent in ["coverage", "explanation"]:
                    rag_context = get_rag_context(user_query)
                
                # Step 6: Build AI prompt
                ai_prompt = self.build_ai_prompt(
                    user_query,
                    intent,
                    claim_data,
                    rag_context
                )
                
                # Step 7: Call OpenRouter API
                messages = [
                    {"role": "user", "content": ai_prompt}
                ]
                
                response, success = self.call_openrouter_api(messages)
                
                if not success:
                    metadata["error"] = response
                    response = self._build_offline_response(intent, user_query, claim_data, rag_context)
            
            # Step 8: Save to memory and database
            add_to_memory(self.user_id, "user", user_query, {"claim_id": metadata["claim_id"]})
            add_to_memory(self.user_id, "assistant", response)
            save_conversation(self.user_id, "user", user_query)
            save_conversation(self.user_id, "assistant", response)
            
            return response, metadata
        
        except Exception as e:
            metadata["error"] = str(e)
            fallback_response = f"I encountered an error processing your request: {str(e)}. Please try again or escalate for support."
            return fallback_response, metadata
    
    def _generate_fallback_response(self, intent: str, claim_data: Dict = None) -> str:
        """Generate fallback response if AI model fails."""
        if claim_data is None:
            return "I'm having trouble processing your request. A specialist will be assigned to help you shortly."
        
        fallback_responses = {
            "status": f"Your claim {claim_data.get('claim_id')} is currently {claim_data.get('status')}. "
                     f"Approved amount: ${claim_data.get('approved_amount', 0)}. "
                     f"A specialist will contact you for more details.",
            "coverage": "Please refer to your policy document or contact our support team for detailed coverage information.",
            "explanation": f"Your claim status is {claim_data.get('status')}. {claim_data.get('reason', 'Please contact us for details')}. "
                          f"Our team is ready to discuss this further.",
            "general": "Thank you for your question. Our support team is reviewing your inquiry and will respond shortly.",
            "escalation": "Your concern has been noted. A specialist will contact you shortly to discuss this matter."
        }
        
        return fallback_responses.get(intent, "Thank you for contacting us. Our team will assist you shortly.")

    def _build_explanation_fallback(self, claim_data: Dict = None, rag_context: str = None) -> str:
        """Build deterministic explanation from claim data and retrieved policy context."""
        if claim_data is None:
            if rag_context:
                context_lines = [line.strip() for line in rag_context.splitlines() if line.strip()]
                policy_summary = ""
                if len(context_lines) > 2:
                    policy_summary = " ".join(context_lines[2:5])
                return (
                    "I could not access the AI model right now, but here is what I found from policy data: "
                    f"{policy_summary if policy_summary else 'Please share your claim ID so I can explain your specific decision.'}"
                )
            return "I could not access the AI model right now. Please share your claim ID so I can explain your specific decision."

        status = (claim_data.get("status") or "unknown").replace("_", " ")
        claim_id = claim_data.get("claim_id", "N/A")
        total_amount = claim_data.get("total_amount", 0)
        approved_amount = claim_data.get("approved_amount", 0)
        reason = claim_data.get("reason", "No reason provided")

        explanation = (
            f"Here is the explanation for claim {claim_id}: status is {status}. "
            f"Claimed amount: ${total_amount:,}. Approved amount: ${approved_amount:,}. "
            f"Recorded reason: {reason}. "
        )

        if claim_data.get("status") == "partially_approved":
            uncovered_amount = max(total_amount - approved_amount, 0)
            explanation += (
                f"This is a partial approval, so ${uncovered_amount:,} was not covered under current policy terms. "
            )
        elif claim_data.get("status") == "denied":
            explanation += "This claim was denied based on policy terms and exclusions tied to the recorded reason. "
        elif claim_data.get("status") == "approved":
            explanation += "This claim was fully approved under the applicable policy coverage. "

        if rag_context:
            context_lines = [line.strip() for line in rag_context.splitlines() if line.strip()]
            policy_summary = ""
            if len(context_lines) > 2:
                policy_summary = " ".join(context_lines[2:5])
            if policy_summary:
                explanation += f"Relevant policy context: {policy_summary}"

        return explanation.strip()

    def _build_coverage_fallback(self, rag_context: str = None) -> str:
        """Build deterministic coverage response from policy retrieval context."""
        if not rag_context:
            return "I could not access the AI model right now. Based on available data, please share what specific coverage you want to check (for example: water damage, dental, motor, or life)."

        context_lines = [line.strip() for line in rag_context.splitlines() if line.strip()]
        bullets = []
        for line in context_lines:
            if line.startswith("1.") or line.startswith("2.") or line.startswith("3."):
                bullets.append(line)
            if len(bullets) == 2:
                break

        policy_hint = " ".join(context_lines[2:6]) if len(context_lines) > 3 else ""
        if bullets:
            return (
                "I could not access the AI model right now, but here are the most relevant policy matches: "
                f"{'; '.join(bullets)}. "
                f"Summary: {policy_hint}"
            ).strip()

        return f"I could not access the AI model right now, but policy context suggests: {policy_hint}".strip()

    def _build_general_fallback(self, query: str, claim_data: Dict = None, rag_context: str = None) -> str:
        """Build deterministic general response from available claim/policy data."""
        if claim_data:
            return (
                f"I could not access the AI model right now. I can still help with your claim {claim_data.get('claim_id')}: "
                f"status is {claim_data.get('status')}, total amount is ${claim_data.get('total_amount', 0):,}, "
                f"approved amount is ${claim_data.get('approved_amount', 0):,}. "
                "Ask me for status, coverage, or explanation and I will use local claim and policy data."
            )

        if rag_context:
            context_lines = [line.strip() for line in rag_context.splitlines() if line.strip()]
            summary = " ".join(context_lines[2:5]) if len(context_lines) > 3 else ""
            return (
                "I could not access the AI model right now, but I found related policy information locally. "
                f"{summary}"
            ).strip()

        return (
            "I could not access the AI model right now, but I can still answer from local data. "
            "Please provide a claim ID (for example CLM-001) or ask a coverage question."
        )

    def _build_offline_response(
        self,
        intent: str,
        query: str,
        claim_data: Dict = None,
        rag_context: str = None
    ) -> str:
        """Route deterministic offline responses by intent."""
        if intent == "explanation":
            return self._build_explanation_fallback(claim_data, rag_context)
        if intent == "coverage":
            return self._build_coverage_fallback(rag_context)
        if intent == "general":
            return self._build_general_fallback(query, claim_data, rag_context)

        return self._generate_fallback_response(intent, claim_data)


def create_assistant(user_id: str) -> ClaimAssistant:
    """Factory function to create an assistant instance."""
    return ClaimAssistant(user_id)


if __name__ == "__main__":
    # Test backend
    assistant = create_assistant("user_123")
    
    test_queries = [
        "What's the status of my CLM-001 claim?",
        "Can I claim for water damage in my home?",
        "I'm very frustrated with the denial of my claim CLM-002!",
        "What's covered under health insurance?"
    ]
    
    print("Testing Backend Logic\n" + "=" * 60)
    
    for query in test_queries:
        print(f"\n👤 User: {query}")
        response, metadata = assistant.process_query(query)
        print(f"🤖 Assistant: {response}")
        print(f"📊 Intent: {metadata['intent']}, Escalated: {metadata['escalated']}")
