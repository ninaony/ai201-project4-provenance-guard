import sqlite3
from datetime import datetime, timezone



DB_PATH = "audit_log.db"
def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                timestamp  TEXT,
                submission_id TEXT,
                submission_text TEXT,
                creator_id TEXT,
                punctuation_score REAL,
                llm_score REAL,     
                confidence REAL,
                attribution TEXT,
                status TEXT,
                appeal_reason TEXT
            )
        """)

def create_log_entry(submission_id: str, text: str, creator_id: str, 
                     score_details: dict | None, attribution: str):
    
    init_db()

    new_log = {'timestamp': datetime.now(timezone.utc).isoformat(), 
               'submission_id': submission_id, 
               'submission_text': text,
               'creator_id':creator_id,
               'punctuation_score': score_details['punc_score'],
               'llm_score': score_details['llm_score'],
               'confidence': score_details['weighted_score'] ,
               'attribution': attribution,
               'status': 'scored',
               'appeal_reason': None
               }
    
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO audit_log VALUES (:timestamp, :submission_id, :submission_text, :creator_id,  " \
            ":punctuation_score, :llm_score, :confidence, :attribution, :status, :appeal_reason)",
            {**new_log},
        )


def update_log_entry(submission_id: str, appeal_reason: str):
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
        "UPDATE audit_log SET status = ?, appeal_reason = ? WHERE submission_id = ?",
        ('pending review', appeal_reason, submission_id) 
        )
    print(f"Rows updated: {cursor.rowcount}")
   

    return None

def read_log(limit=20):
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM audit_log ORDER BY timestamp DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]

