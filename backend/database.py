import os
import pymysql
from dotenv import load_dotenv
import logging

load_dotenv()

DB_USER = os.getenv("DB_USER", "cs_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "cs_password")
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", 3306))
DB_NAME = os.getenv("DB_NAME", "cs_db")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_db_connection():
    try:
        conn = pymysql.connect(
            user=DB_USER,
            password=DB_PASSWORD,
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True
        )
        return conn
    except pymysql.MySQLError as e:
        logger.error(f"Database connection failed: {e}")
        raise

def init_db():
    """Initialize database tables if they don't exist."""
    # Note: This assumes the database DB_NAME already exists (created by docker-compose)
    # If not, we might need to connect to 'mysql' db and create it.
    
    # Check if we can connect, if not try to create DB (only works if user has root implementation or similar, 
    # but here we assume DB exists or we connect to create tables)
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 1. Customers Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id VARCHAR(50) PRIMARY KEY,
            name VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        
        # 2. Consultation Logs Table
        # columns: id, customer_id, counselor_id, audio_path, stt_text, summary, created_at
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS consultation_logs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            customer_id VARCHAR(50),
            counselor_id VARCHAR(50),
            stt_text TEXT,
            summary TEXT,
            consultation_time INT DEFAULT 0,
            satisfaction_score INT DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        )
        """)
        
        logger.info("Database tables initialized successfully.")
        conn.close()
    except Exception as e:
        logger.error(f"Failed to initialize DB: {e}")

if __name__ == "__main__":
    init_db()
