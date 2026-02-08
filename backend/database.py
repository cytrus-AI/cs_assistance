import os
import pymysql
from dotenv import load_dotenv
import logging
import time
import json

load_dotenv()

DB_USER = os.getenv("DB_USER", "cs_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "cs_password")
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", 3306))
DB_NAME = os.getenv("DB_NAME", "cs_db")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_db_connection_with_retry(retries=10, delay=2):
    for i in range(retries):
        try:
            return get_db_connection()
        except Exception as e:
            logger.warning(f"DB not ready ({i+1}/{retries}), retrying...")
            time.sleep(delay)
    raise RuntimeError("❌ DB connection failed after retries")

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
        conn = get_db_connection_with_retry()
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

        # PoC 더미 데이터 삽입
        seed_poc_data()

    except Exception as e:
        logger.error(f"❌ Failed to initialize DB: {e}")


def seed_poc_data():
    """
    Insert PoC dummy data that is 100% aligned with
    actual runtime DB schema & main.py behavior.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 이미 세션이 있으면 skip
        cursor.execute("SELECT COUNT(*) AS cnt FROM sessions;")
        if cursor.fetchone()["cnt"] > 0:
            logger.info("ℹ️ PoC seed skipped (existing sessions found).")
            conn.close()
            return

        logger.info("🌱 Seeding PoC dummy data (IMPLEMENTATION-ALIGNED)...")

        # -------------------------------------------------
        # 1. Customers
        # -------------------------------------------------
        customers = [
            ("CUST-001", "홍길동"),   # 반복 반품
            ("CUST-002", "김민수"),   # 배송 지연
            ("CUST-003", "이영희"),   # AS
            ("CUST-004", "박지은"),   # 회원 혜택
        ]
        cursor.executemany("""
            INSERT INTO customers (customer_id, name)
            VALUES (%s, %s)
        """, customers)

        # -------------------------------------------------
        # 2. Counselor
        # -------------------------------------------------
        cursor.execute("""
            INSERT INTO counselors (name, role)
            VALUES ('김상담', 'senior')
        """)
        counselor_id = cursor.lastrowid

        # -------------------------------------------------
        # Helper
        # -------------------------------------------------
        def create_session(
            customer_id,
            started_at,
            ended_at,
            utterances,
            advisor_output=None,
            metrics=None,
            review=None
        ):
            # session
            cursor.execute("""
                INSERT INTO sessions (customer_id, counselor_id, status, started_at, ended_at)
                VALUES (%s, %s, 'closed', %s, %s)
            """, (customer_id, counselor_id, started_at, ended_at))
            session_id = cursor.lastrowid

            # utterances
            for speaker, content in utterances:
                cursor.execute("""
                    INSERT INTO utterances (session_id, speaker, content)
                    VALUES (%s, %s, %s)
                """, (session_id, speaker, content))

            # agent_outputs (advisor only)
            if advisor_output:
                cursor.execute("""
                    INSERT INTO agent_outputs (session_id, agent_type, output_json)
                    VALUES (%s, 'advisor', %s)
                """, (session_id, advisor_output))

            # session_metrics (dummy only)
            if metrics:
                cursor.execute("""
                    INSERT INTO session_metrics
                    (session_id, total_duration_sec, avg_response_time_sec, resolved)
                    VALUES (%s, %s, %s, %s)
                """, (
                    session_id,
                    metrics["duration"],
                    metrics["avg_response"],
                    metrics["resolved"]
                ))

            # customer_reviews (dummy only)
            if review:
                cursor.execute("""
                    INSERT INTO customer_reviews (session_id, rating, comment)
                    VALUES (%s, %s, %s)
                """, (
                    session_id,
                    review["rating"],
                    review["comment"]
                ))

        # -------------------------------------------------
        # 3. Sessions
        # -------------------------------------------------

        # Session 1: 반품 (정상)
        create_session(
            "CUST-001",
            "2026-02-07 09:00:00", "2026-02-07 09:05:00",
            [
                ("customer", "반품하고 싶은데 절차가 어떻게 되나요?"),
                ("counselor", "구매 후 7일 이내 반품이 가능합니다."),
            ],
            advisor_output=json.dumps({
                "advice": "구매 후 7일 이내 반품 가능함을 안내하세요.",
                "manual_refs": [
                    "반품 규정: 구매 후 7일 이내에는 무조건 반품이 가능합니다."
                ],
                "web_refs": []
            }, ensure_ascii=False),
            metrics={"duration": 300, "avg_response": 4.8, "resolved": True},
            review={"rating": 4, "comment": "빠른 안내 감사합니다."}
        )

        # Session 2: 반품 반복
        create_session(
            "CUST-001",
            "2026-02-07 10:30:00", "2026-02-07 10:50:00",
            [
                ("customer", "어제도 문의했는데 아직 반품 처리가 안 됐어요."),
                ("counselor", "처리 상태를 다시 확인해드리겠습니다."),
                ("agent", "반품 처리 상태 확인 후 고객에게 안내하세요.")
            ],
            advisor_output=json.dumps({
                "advice": "기존 반품 요청 상태를 확인 후 진행 상황을 안내하세요.",
                "manual_refs": [
                    "환불 절차: 환불은 영수증 지참 시 3영업일 이내 처리됩니다."
                ],
                "web_refs": []
            }, ensure_ascii=False),
            metrics={"duration": 1200, "avg_response": 7.1, "resolved": False},
            review={"rating": 2, "comment": "처리가 늦어요."}
        )

        # Session 3: 배송 지연
        create_session(
            "CUST-002",
            "2026-02-07 11:00:00", "2026-02-07 11:05:00",
            [
                ("customer", "배송이 4일째 안 와요."),
                ("counselor", "배송 지연 보상 여부를 확인해드리겠습니다."),
            ],
            advisor_output=json.dumps({
                "advice": "3일 이상 배송 지연 시 보상 정책을 안내하세요.",
                "manual_refs": [
                    "배송 지연 보상: 3일 이상 지연 시 3000원 포인트 지급."
                ],
                "web_refs": []
            }, ensure_ascii=False),
            metrics={"duration": 280, "avg_response": 3.9, "resolved": True},
            review={"rating": 5, "comment": "친절했어요."}
        )

        # Session 4: AS
        create_session(
            "CUST-003",
            "2026-02-07 11:30:00", "2026-02-07 11:40:00",
            [
                ("customer", "제품이 고장났는데 AS 되나요?"),
                ("counselor", "구매일 기준 1년 이내 무상 AS가 가능합니다."),
            ],
            advisor_output=None,
            metrics={"duration": 600, "avg_response": 5.0, "resolved": True},
            review={"rating": 4, "comment": "설명이 명확했어요."}
        )

        # Session 5: 회원 혜택
        create_session(
            "CUST-004",
            "2026-02-07 13:00:00", "2026-02-07 13:03:00",
            [
                ("customer", "신규 회원 혜택이 뭐가 있나요?"),
                ("counselor", "10% 할인 쿠폰이 즉시 지급됩니다."),
            ],
            advisor_output=None,
            metrics={"duration": 180, "avg_response": 2.5, "resolved": True},
            review={"rating": 5, "comment": "짧고 좋았어요."}
        )

        conn.close()
        logger.info("✅ PoC dummy data seeded (implementation-aligned).")

    except Exception as e:
        logger.error(f"❌ Failed to seed PoC data: {e}")






if __name__ == "__main__":
    init_db()
