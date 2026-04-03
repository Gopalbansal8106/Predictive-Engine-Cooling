"""
Database layer for telemetry storage and retrieval.
Handles SQLite connection, table creation, and data operations.
"""

import sqlite3
from contextlib import contextmanager
from typing import Dict, List, Optional

DB_FILE = 'database.db'

# Database schema definition
SCHEMA = """
CREATE TABLE IF NOT EXISTS telemetry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL,
    T_env REAL NOT NULL,
    T_block REAL NOT NULL,
    T_in REAL NOT NULL,
    T_out REAL NOT NULL,
    flow REAL NOT NULL,
    heater_pwm INTEGER NOT NULL,
    predicted_T_out REAL NOT NULL,
    pump_pwm INTEGER NOT NULL
)
"""

@contextmanager
def get_db_connection():
    """Context manager for database connections."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row  # Access columns by name
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def init_database():
    """Initialize database and create tables if they don't exist."""
    with get_db_connection() as conn:
        conn.execute(SCHEMA)
        print("✓ Database initialized")


def insert_telemetry(data: Dict) -> int:
    """
    Insert a telemetry record into the database.
    
    Args:
        data: Dictionary containing all telemetry fields
    
    Returns:
        ID of inserted record
    """
    with get_db_connection() as conn:
        cursor = conn.execute("""
            INSERT INTO telemetry (
                timestamp, T_env, T_block, T_in, T_out,
                flow, heater_pwm, predicted_T_out, pump_pwm
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data['timestamp'],
            data['T_env'],
            data['T_block'],
            data['T_in'],
            data['T_out'],
            data['flow'],
            data['heater_pwm'],
            data['predicted_T_out'],
            data['pump_pwm']
        ))
        return cursor.lastrowid


def get_latest_telemetry() -> Optional[Dict]:
    """
    Retrieve the most recent telemetry record.
    
    Returns:
        Dictionary with telemetry data or None if no data exists
    """
    with get_db_connection() as conn:
        row = conn.execute("""
            SELECT * FROM telemetry 
            ORDER BY id DESC 
            LIMIT 1
        """).fetchone()
        
        if row:
            return dict(row)
        return None


def get_recent_history(limit: int = 100) -> List[Dict]:
    """
    Retrieve recent telemetry history for charting.
    
    Args:
        limit: Maximum number of records to retrieve
    
    Returns:
        List of telemetry dictionaries, oldest first
    """
    with get_db_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM telemetry 
            ORDER BY id DESC 
            LIMIT ?
        """, (limit,)).fetchall()
        
        # Reverse to get chronological order
        return [dict(row) for row in reversed(rows)]