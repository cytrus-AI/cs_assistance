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
    return pymysql.connect(
        user=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True
    )


def init_db():
    """
    Initialize database tables using final schema
    and seed PoC dummy data if empty.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # FK 체크 잠시 OFF
        cursor.execute("SET FOREIGN_KEY_CHECKS = 0;")

        # 1. customers
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id VARCHAR(50) PRIMARY KEY,
            name VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB;
        """)

        # 2. counselors
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS counselors (
            counselor_id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100),
            role VARCHAR(50),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB;
        """)

        # 3. sessions
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            session_id INT AUTO_INCREMENT PRIMARY KEY,
            customer_id VARCHAR(50) NOT NULL,
            counselor_id INT NULL,
            status VARCHAR(20) DEFAULT 'ongoing',
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            ended_at TIMESTAMP NULL,

            CONSTRAINT fk_sessions_customer
                FOREIGN KEY (customer_id)
                REFERENCES customers(customer_id)
                ON DELETE CASCADE,

            CONSTRAINT fk_sessions_counselor
                FOREIGN KEY (counselor_id)
                REFERENCES counselors(counselor_id)
                ON DELETE SET NULL
        ) ENGINE=InnoDB;
        """)

        # 4. utterances
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS utterances (
            utterance_id INT AUTO_INCREMENT PRIMARY KEY,
            session_id INT NOT NULL,
            speaker ENUM('customer', 'counselor', 'agent') NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT fk_utterances_session
                FOREIGN KEY (session_id)
                REFERENCES sessions(session_id)
                ON DELETE CASCADE
        ) ENGINE=InnoDB;
        """)

        # 5. session_metrics
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS session_metrics (
            session_id INT PRIMARY KEY,
            total_duration_sec INT DEFAULT 0,
            avg_response_time_sec FLOAT DEFAULT 0,
            resolved BOOLEAN DEFAULT FALSE,

            CONSTRAINT fk_metrics_session
                FOREIGN KEY (session_id)
                REFERENCES sessions(session_id)
                ON DELETE CASCADE
        ) ENGINE=InnoDB;
        """)

        # 6. customer_reviews
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS customer_reviews (
            review_id INT AUTO_INCREMENT PRIMARY KEY,
            session_id INT NOT NULL,
            rating INT CHECK (rating BETWEEN 1 AND 5),
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT fk_reviews_session
                FOREIGN KEY (session_id)
                REFERENCES sessions(session_id)
                ON DELETE CASCADE
        ) ENGINE=InnoDB;
        """)

        # 7. agent_outputs
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS agent_outputs (
            output_id INT AUTO_INCREMENT PRIMARY KEY,
            session_id INT NOT NULL,
            agent_type VARCHAR(30),
            output_json JSON,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT fk_agent_outputs_session
                FOREIGN KEY (session_id)
                REFERENCES sessions(session_id)
                ON DELETE CASCADE
        ) ENGINE=InnoDB;
        """)

        cursor.execute("SET FOREIGN_KEY_CHECKS = 1;")

        logger.info("✅ Database initialized with final schema.")

        conn.close()

        # PoC 가라 데이터 삽입
        seed_poc_data()

    except Exception as e:
        logger.error(f"❌ Failed to initialize DB: {e}")


def seed_poc_data():
    """
    Insert PoC dummy data if database is empty.
    Safe to run multiple times.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 이미 데이터가 있으면 skip
        cursor.execute("SELECT COUNT(*) AS cnt FROM customers;")
        if cursor.fetchone()["cnt"] > 0:
            logger.info("ℹ️ PoC seed skipped (existing data found).")
            conn.close()
            return

        logger.info("🌱 Seeding PoC dummy data...")

        # ------------------------
        # 1. 고객
        # ------------------------
        customers = [
            ("CUST-001", "홍길동"),   # 반복 민원 고객
            ("CUST-002", "김영희"),   # 배송 지연
            ("CUST-003", "이철수"),   # AS 문의
        ]
        cursor.executemany(
            "INSERT INTO customers (customer_id, name) VALUES (%s, %s)",
            customers
        )

        # ------------------------
        # 2. 상담사
        # ------------------------
        cursor.execute("""
        INSERT INTO counselors (name, role)
        VALUES ('김상담', 'senior')
        """)
        counselor_id = cursor.lastrowid

        # =========================================================
        # 고객 1: 반복 반품 문의
        # =========================================================
        # 세션 1
        cursor.execute("""
        INSERT INTO sessions (customer_id, counselor_id, status, ended_at)
        VALUES ('CUST-001', %s, 'closed', NOW())
        """, (counselor_id,))
        s1 = cursor.lastrowid

        cursor.executemany("""
        INSERT INTO utterances (session_id, speaker, content)
        VALUES (%s, %s, %s)
        """, [
            (s1, 'customer', '반품하고 싶어요'),
            (s1, 'counselor', '구매 후 7일 이내 반품이 가능합니다.')
        ])

        cursor.execute("""
        INSERT INTO customer_reviews (session_id, rating, comment)
        VALUES (%s, 4, '응대는 친절했어요')
        """, (s1,))

        # 세션 2
        cursor.execute("""
        INSERT INTO sessions (customer_id, counselor_id, status, ended_at)
        VALUES ('CUST-001', %s, 'closed', NOW())
        """, (counselor_id,))
        s2 = cursor.lastrowid

        cursor.executemany("""
        INSERT INTO utterances (session_id, speaker, content)
        VALUES (%s, %s, %s)
        """, [
            (s2, 'customer', '아직 반품 처리가 안 됐어요'),
            (s2, 'counselor', '처리 상태를 확인 후 안내드리겠습니다.')
        ])

        # =========================================================
        # 고객 2: 배송 지연
        # =========================================================
        cursor.execute("""
        INSERT INTO sessions (customer_id, counselor_id, status, ended_at)
        VALUES ('CUST-002', %s, 'closed', NOW())
        """, (counselor_id,))
        s3 = cursor.lastrowid

        cursor.executemany("""
        INSERT INTO utterances (session_id, speaker, content)
        VALUES (%s, %s, %s)
        """, [
            (s3, 'customer', '배송이 너무 늦어요'),
            (s3, 'counselor', '3일 이상 지연 시 보상 포인트가 지급됩니다.')
        ])

        cursor.execute("""
        INSERT INTO session_metrics (session_id, total_duration_sec, resolved)
        VALUES (%s, 420, TRUE)
        """, (s3,))

        # =========================================================
        # 고객 3: AS 문의 (리뷰 없음)
        # =========================================================
        cursor.execute("""
        INSERT INTO sessions (customer_id, counselor_id, status, ended_at)
        VALUES ('CUST-003', %s, 'closed', NOW())
        """, (counselor_id,))
        s4 = cursor.lastrowid

        cursor.executemany("""
        INSERT INTO utterances (session_id, speaker, content)
        VALUES (%s, %s, %s)
        """, [
            (s4, 'customer', 'AS 기간이 아직 남아있나요?'),
            (s4, 'counselor', '구매일로부터 1년까지 무상 AS 가능합니다.')
        ])

        conn.close()
        logger.info("✅ PoC dummy data seeded successfully.")

    except Exception as e:
        logger.error(f"❌ Failed to seed PoC data: {e}")



if __name__ == "__main__":
    init_db()
