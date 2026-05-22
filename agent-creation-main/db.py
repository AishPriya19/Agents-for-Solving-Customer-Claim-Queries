"""
Database module for claims and tickets management.
Handles SQLite operations for storing and retrieving claims and escalation tickets.
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = "claims.db"


def init_database():
    """Initialize SQLite database with claims and tickets tables."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Create claims table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS claims (
        claim_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        status TEXT NOT NULL,
        total_amount INTEGER,
        approved_amount INTEGER,
        reason TEXT,
        created_at TEXT,
        description TEXT
    )
    """)

    # Create tickets table for escalations
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tickets (
        ticket_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        claim_id TEXT,
        user_query TEXT,
        summary TEXT,
        status TEXT DEFAULT 'open',
        created_at TEXT
    )
    """)

    # Create conversation history table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT,
        role TEXT,
        message TEXT,
        timestamp TEXT
    )
    """)

    conn.commit()
    conn.close()
    print("✓ Database initialized successfully")


def insert_dummy_claims():
    """Insert dummy claim data for testing."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Check if data already exists
    cursor.execute("SELECT COUNT(*) FROM claims")
    if cursor.fetchone()[0] > 0:
        print("✓ Dummy data already exists")
        conn.close()
        return

    dummy_claims = [
        {
            "claim_id": "CLM-001",
            "user_id": "user_123",
            "status": "approved",
            "total_amount": 5000,
            "approved_amount": 5000,
            "reason": "Car accident - comprehensive coverage",
            "created_at": "2024-01-15",
            "description": "Claim for vehicle damage from collision"
        },
        {
            "claim_id": "CLM-002",
            "user_id": "user_456",
            "status": "pending",
            "total_amount": 8000,
            "approved_amount": 0,
            "reason": "Medical expenses - health insurance",
            "created_at": "2024-02-20",
            "description": "Hospital bills and treatment costs"
        },
        {
            "claim_id": "CLM-003",
            "user_id": "user_123",
            "status": "partially_approved",
            "total_amount": 3000,
            "approved_amount": 2000,
            "reason": "Property damage - homeowners insurance",
            "created_at": "2024-01-10",
            "description": "Water damage from burst pipe"
        },
        {
            "claim_id": "CLM-004",
            "user_id": "user_789",
            "status": "denied",
            "total_amount": 2500,
            "approved_amount": 0,
            "reason": "Not covered under policy",
            "created_at": "2024-02-05",
            "description": "Claim for wear and tear damage"
        },
        {
            "claim_id": "CLM-005",
            "user_id": "user_456",
            "status": "approved",
            "total_amount": 1500,
            "approved_amount": 1500,
            "reason": "Dental treatment - health insurance",
            "created_at": "2024-02-15",
            "description": "Root canal and crown procedure"
        },
        {
            "claim_id": "CLM-006",
            "user_id": "user_123",
            "status": "pending",
            "total_amount": 6000,
            "approved_amount": 0,
            "reason": "Life insurance death benefit",
            "created_at": "2024-03-01",
            "description": "Claim pending family documentation"
        }
    ]

    for claim in dummy_claims:
        cursor.execute("""
        INSERT INTO claims 
        (claim_id, user_id, status, total_amount, approved_amount, reason, created_at, description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            claim["claim_id"], claim["user_id"], claim["status"], 
            claim["total_amount"], claim["approved_amount"], 
            claim["reason"], claim["created_at"], claim["description"]
        ))

    conn.commit()
    conn.close()
    print(f"✓ Inserted {len(dummy_claims)} dummy claims")


def get_claim_by_id(claim_id: str) -> dict:
    """Retrieve a claim by ID."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM claims WHERE claim_id = ?", (claim_id,))
    claim = cursor.fetchone()
    conn.close()
    
    return dict(claim) if claim else None


def get_user_claims(user_id: str) -> list:
    """Retrieve all claims for a user."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM claims WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
    claims = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return claims


def get_recent_claims(limit: int = 10) -> list:
    """Retrieve most recent claims across all users."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM claims ORDER BY created_at DESC LIMIT ?",
        (limit,)
    )
    claims = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return claims


def search_claims(query: str) -> list:
    """Search claims by reason or description."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    search_pattern = f"%{query}%"
    cursor.execute("""
    SELECT * FROM claims 
    WHERE reason LIKE ? OR description LIKE ?
    LIMIT 10
    """, (search_pattern, search_pattern))
    
    claims = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return claims


def create_escalation_ticket(user_id: str, user_query: str, claim_id: str = None, summary: str = None) -> str:
    """Create an escalation ticket and return ticket ID."""
    ticket_id = f"TKT-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
    INSERT INTO tickets (ticket_id, user_id, claim_id, user_query, summary, status, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        ticket_id, user_id, claim_id, user_query, summary, 
        "open", datetime.now().isoformat()
    ))
    
    conn.commit()
    conn.close()
    
    return ticket_id


def save_conversation(user_id: str, role: str, message: str):
    """Save a message to conversation history."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
    INSERT INTO conversations (user_id, role, message, timestamp)
    VALUES (?, ?, ?, ?)
    """, (user_id, role, message, datetime.now().isoformat()))
    
    conn.commit()
    conn.close()


def get_conversation_history(user_id: str, limit: int = 10) -> list:
    """Retrieve conversation history for a user."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("""
    SELECT role, message, timestamp FROM conversations 
    WHERE user_id = ? 
    ORDER BY timestamp DESC LIMIT ?
    """, (user_id, limit))
    
    history = [dict(row) for row in reversed(cursor.fetchall())]
    conn.close()
    
    return history


if __name__ == "__main__":
    # Initialize database and insert dummy data
    init_database()
    insert_dummy_claims()
