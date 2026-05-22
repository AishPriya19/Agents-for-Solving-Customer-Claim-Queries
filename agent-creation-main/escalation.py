"""
Escalation module for handling complex issues and creating support tickets.
Detects customer frustration and complex queries that need human review.
"""

import re
from datetime import datetime
from typing import Tuple, Dict


# Keywords indicating frustration/negative sentiment
FRUSTRATION_KEYWORDS = [
    "angry", "frustrated", "upset", "unacceptable", "terrible",
    "horrible", "disgusted", "unfair", "ridiculous", "incompetent",
    "useless", "waste of time", "disappointed", "dissatisfied",
    "demanding", "need to speak", "manager", "supervisor", "complaint"
]

# Keywords indicating complexity requiring specialist
COMPLEX_KEYWORDS = [
    "disputed", "disagree", "appeal", "legal", "lawyer",
    "lawsuit", "investigation", "fraud", "investigation",
    "multiple claims", "complex situation", "unusual",
    "special circumstances", "exception", "special handling"
]

# Query types that may need escalation
ESCALATION_TRIGGERS = {
    "high_value": 5000,  # Claims over $5000 might need review
    "disputed": True,
    "denied_with_frustration": True
}


class SentimentAnalyzer:
    """Analyzes customer sentiment from messages."""
    
    SENTIMENT_SCORES = {
        "positive": {
            "thank", "appreciate", "great", "excellent", "satisfied",
            "happy", "pleased", "helpful", "wonderful", "perfect"
        },
        "negative": set(FRUSTRATION_KEYWORDS),
        "neutral": {
            "claim", "status", "information", "how", "what",
            "when", "coverage", "policy", "amount"
        }
    }
    
    @staticmethod
    def analyze(text: str) -> Tuple[str, float]:
        """
        Analyze sentiment of text.
        
        Args:
            text: Input text to analyze
        
        Returns:
            Tuple of (sentiment, confidence_score)
            sentiment: 'positive', 'negative', 'neutral'
            confidence_score: 0.0 to 1.0
        """
        text_lower = text.lower()
        
        # Count keyword matches
        positive_count = sum(1 for keyword in SentimentAnalyzer.SENTIMENT_SCORES["positive"]
                           if keyword in text_lower)
        negative_count = sum(1 for keyword in SentimentAnalyzer.SENTIMENT_SCORES["negative"]
                           if keyword in text_lower)
        
        # Determine sentiment
        if negative_count > positive_count:
            sentiment = "negative"
            score = min(negative_count / (negative_count + 1), 1.0)
        elif positive_count > negative_count:
            sentiment = "positive"
            score = min(positive_count / (positive_count + 1), 1.0)
        else:
            sentiment = "neutral"
            score = 0.5
        
        return sentiment, score
    
    @staticmethod
    def is_frustrated(text: str, threshold: float = 0.6) -> bool:
        """Check if customer is frustrated."""
        sentiment, score = SentimentAnalyzer.analyze(text)
        return sentiment == "negative" and score >= threshold


class ComplexityDetector:
    """Detects if a query requires specialist handling."""
    
    @staticmethod
    def is_complex(query: str, claim_data: Dict = None) -> Tuple[bool, str]:
        """
        Determine if query requires escalation.
        
        Args:
            query: User query
            claim_data: Current claim information
        
        Returns:
            Tuple of (is_complex, reason)
        """
        query_lower = query.lower()
        reasons = []
        
        # Check for complex keywords
        if any(keyword in query_lower for keyword in COMPLEX_KEYWORDS):
            reasons.append("Complex or disputed query")
        
        # Check claim value
        if claim_data:
            approved_amount = claim_data.get("approved_amount", 0)
            if approved_amount > ESCALATION_TRIGGERS["high_value"]:
                reasons.append(f"High claim value (${approved_amount})")
            
            # Denied claims with frustration
            status = claim_data.get("status", "").lower()
            if status == "denied" and len(reasons) > 0:
                reasons.append("Denied claim with additional concerns")
        
        # Query length indicates need for explanation
        if len(query) > 200:
            reasons.append("Detailed/complex explanation needed")
        
        is_complex = len(reasons) > 0
        reason_text = " | ".join(reasons) if reasons else ""
        
        return is_complex, reason_text
    
    @staticmethod
    def should_escalate(
        query: str,
        sentiment: str,
        claim_data: Dict = None,
        sensitivity_level: str = "medium"
    ) -> Tuple[bool, str]:
        """
        Determine if conversation should be escalated.
        
        Args:
            query: User query
            sentiment: Detected sentiment ('positive', 'negative', 'neutral')
            claim_data: Current claim information
            sensitivity_level: 'low', 'medium', 'high'
        
        Returns:
            Tuple of (should_escalate, reason)
        """
        reasons = []
        
        # Escalate if customer is frustrated
        if sentiment == "negative":
            reasons.append("Customer frustration detected")
        
        # Check query complexity
        is_complex, complexity_reason = ComplexityDetector.is_complex(query, claim_data)
        if is_complex:
            reasons.append(complexity_reason)
        
        # Escalate denied claims
        if claim_data and claim_data.get("status") == "denied":
            reasons.append("Denied claim requires review")
        
        # Sensitivity level affects threshold
        threshold_map = {
            "low": 0,  # Always escalate if any reason
            "medium": 1,  # Escalate if 1+ reasons
            "high": 2  # Escalate only if 2+ reasons
        }
        
        threshold = threshold_map.get(sensitivity_level, 1)
        should_escalate = len(reasons) > threshold
        
        reason_text = " | ".join(reasons) if reasons else "No escalation needed"
        
        return should_escalate, reason_text


class TicketManager:
    """Manages creation and formatting of escalation tickets."""
    
    @staticmethod
    def generate_ticket_summary(
        user_query: str,
        claim_data: Dict = None,
        sentiment: str = "neutral",
        escalation_reason: str = ""
    ) -> str:
        """
        Generate a summary for an escalation ticket.
        
        Args:
            user_query: Original user query
            claim_data: Claim information
            sentiment: Customer sentiment
            escalation_reason: Why escalation was triggered
        
        Returns:
            Formatted ticket summary
        """
        summary = f"""ESCALATION TICKET SUMMARY
{'=' * 60}

TIMESTAMP: {datetime.now().isoformat()}
PRIORITY: {'HIGH' if sentiment == 'negative' else 'MEDIUM'}
SENTIMENT: {sentiment.upper()}

USER QUERY:
{user_query}

ESCALATION REASON:
{escalation_reason}

"""
        
        if claim_data:
            summary += f"""CLAIM DETAILS:
Claim ID: {claim_data.get('claim_id', 'N/A')}
Status: {claim_data.get('status', 'N/A')}
Total Amount: ${claim_data.get('total_amount', 0):,}
Approved Amount: ${claim_data.get('approved_amount', 0):,}
Created Date: {claim_data.get('created_at', 'N/A')}
Description: {claim_data.get('description', 'N/A')}

"""
        
        summary += """RECOMMENDED ACTION:
1. Review claim and current decision
2. Contact customer to understand concerns
3. Determine if reversal, adjustment, or appeal is appropriate
4. Document decision and communicate to customer

"""
        
        return summary
    
    @staticmethod
    def format_escalation_response(ticket_id: str, priority: str = "normal") -> str:
        """
        Format the response message for user when escalated.
        
        Args:
            ticket_id: Generated ticket ID
            priority: 'low', 'normal', 'high'
        
        Returns:
            Formatted response message
        """
        priority_msg = {
            "low": "within 24 hours",
            "normal": "within 24-48 hours",
            "high": "within 4 hours"
        }
        
        response = f"""
🎯 **Your issue has been escalated**

Thank you for reaching out. I understand this is important to you.

Your escalation has been created:
**Ticket ID: {ticket_id}**

A specialist will review your case {priority_msg.get(priority, 'within 24 hours')} and contact you with an update.

In the meantime, if you have any additional information to provide, please share it now or reference this ticket ID in future communications.

We appreciate your patience! 🙏
"""
        return response.strip()


class EscalationHandler:
    """Main handler for escalation workflow."""
    
    def __init__(self):
        self.sentiment_analyzer = SentimentAnalyzer()
        self.complexity_detector = ComplexityDetector()
        self.ticket_manager = TicketManager()
    
    def evaluate_for_escalation(
        self,
        user_query: str,
        claim_data: Dict = None,
        previous_interactions: int = 0,
        sensitivity_level: str = "medium"
    ) -> Dict:
        """
        Comprehensive evaluation for escalation.
        
        Args:
            user_query: Current user query
            claim_data: Current claim information
            previous_interactions: Number of previous messages with customer
            sensitivity_level: Escalation sensitivity
        
        Returns:
            Dict with escalation decision and details
        """
        sentiment, sentiment_score = self.sentiment_analyzer.analyze(user_query)
        is_complex, complexity_reason = self.complexity_detector.is_complex(user_query, claim_data)
        should_escalate, escalation_reason = self.complexity_detector.should_escalate(
            user_query, sentiment, claim_data, sensitivity_level
        )
        
        # Increase escalation likelihood after multiple interactions
        if previous_interactions > 3 and should_escalate:
            should_escalate = True
            escalation_reason += " | Multiple previous interactions"
        
        return {
            "should_escalate": should_escalate,
            "sentiment": sentiment,
            "sentiment_score": sentiment_score,
            "is_complex": is_complex,
            "complexity_reason": complexity_reason,
            "escalation_reason": escalation_reason,
            "priority": "high" if sentiment == "negative" else "normal"
        }


# Global escalation handler
_escalation_handler = None


def init_escalation() -> EscalationHandler:
    """Initialize global escalation handler."""
    global _escalation_handler
    if _escalation_handler is None:
        _escalation_handler = EscalationHandler()
    return _escalation_handler


def evaluate_escalation(
    query: str,
    claim_data: Dict = None,
    sensitivity: str = "medium"
) -> Dict:
    """Evaluate if query should be escalated."""
    handler = init_escalation()
    return handler.evaluate_for_escalation(query, claim_data, sensitivity_level=sensitivity)


if __name__ == "__main__":
    # Test escalation logic
    handler = init_escalation()
    
    # Test cases
    test_cases = [
        {
            "query": "Thank you for your help! Everything is clear now.",
            "claim": {"claim_id": "CLM-001", "status": "approved", "total_amount": 2000}
        },
        {
            "query": "I'm very frustrated! This claim denial is completely unfair and I demand to speak with a manager!",
            "claim": {"claim_id": "CLM-002", "status": "denied", "total_amount": 5000}
        },
        {
            "query": "What's the status of my claim CLM-003?",
            "claim": {"claim_id": "CLM-003", "status": "pending", "total_amount": 3000}
        }
    ]
    
    for i, test in enumerate(test_cases, 1):
        print(f"\n{'='*60}")
        print(f"TEST CASE {i}")
        print(f"Query: {test['query']}")
        result = evaluate_escalation(test['query'], test['claim'])
        print(f"\nResults:")
        print(f"  Should Escalate: {result['should_escalate']}")
        print(f"  Sentiment: {result['sentiment']} (score: {result['sentiment_score']:.2f})")
        print(f"  Reason: {result['escalation_reason']}")
