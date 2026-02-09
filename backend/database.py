import os
import pymysql
from dotenv import load_dotenv
import logging
import time
import json

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", 3306))
DB_NAME = os.getenv("DB_NAME", "cs_assistance")
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "cs_password")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# -------------------------------------------------
# DB CONNECTION
# -------------------------------------------------
def get_db_connection():
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True
    )


def get_db_connection_with_retry(retries=10, delay=2):
    for i in range(retries):
        try:
            return get_db_connection()
        except Exception:
            logger.warning(f"DB not ready ({i+1}/{retries}), retrying...")
            time.sleep(delay)
    raise RuntimeError("❌ DB connection failed after retries")


# -------------------------------------------------
# INIT DB
# -------------------------------------------------
def init_db():
    try:
        conn = get_db_connection_with_retry()
        cursor = conn.cursor()

        cursor.execute("SET FOREIGN_KEY_CHECKS = 0;")

        # -------------------------------------------------
        # 0. users (AUTH SERVER)
        # -------------------------------------------------
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
            username VARCHAR(100) NOT NULL,
            password VARCHAR(255) NOT NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                ON UPDATE CURRENT_TIMESTAMP,
            PRIMARY KEY (id),
            UNIQUE KEY uk_users_username (username)
        ) ENGINE=InnoDB
        DEFAULT CHARSET=utf8mb4
        COLLATE=utf8mb4_unicode_ci;
        """)

        # -------------------------------------------------
        # 1. customers
        # -------------------------------------------------
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id VARCHAR(50) PRIMARY KEY,
            name VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB;
        """)

        # -------------------------------------------------
        # 2. counselors (↔ users)
        # -------------------------------------------------
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS counselors (
            counselor_id INT AUTO_INCREMENT PRIMARY KEY,
            user_id BIGINT UNSIGNED NULL,
            name VARCHAR(100),
            role VARCHAR(50),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            CONSTRAINT fk_counselors_user
                FOREIGN KEY (user_id)
                REFERENCES users(id)
                ON DELETE SET NULL
        ) ENGINE=InnoDB;
        """)

        # -------------------------------------------------
        # 3. sessions
        # -------------------------------------------------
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

        # -------------------------------------------------
        # 4. utterances
        # -------------------------------------------------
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

        # -------------------------------------------------
        # 5. session_metrics (REPORT용)
        # -------------------------------------------------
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

        # -------------------------------------------------
        # 6. customer_reviews (REPORT용)
        # -------------------------------------------------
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

        # -------------------------------------------------
        # 7. agent_outputs (AI 개입 기록)
        # -------------------------------------------------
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
        conn.close()

        logger.info("✅ Database schema initialized.")
        seed_poc_data()

    except Exception as e:
        logger.error(f"❌ Failed to initialize DB: {e}")


# -------------------------------------------------
# SEED POC DATA (REPORT READY)
# -------------------------------------------------
def seed_poc_data():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) AS cnt FROM sessions;")
        if cursor.fetchone()["cnt"] > 0:
            logger.info("ℹ️ PoC seed skipped (existing data found).")
            conn.close()
            return

        logger.info("🌱 Seeding PoC dummy data...")

        # users (AUTH)
        #id : counselor1
        #pw : kimsangdam123!
        cursor.execute("""
        INSERT INTO users (username, password)
        VALUES ('counselor1', '$2a$12$u31K.10nM5f9k4jH30L7N.gA48LWojmDb3a4rKk2XpvpqjhG3uyjO')
        """)
        user_id = cursor.lastrowid

        # counselor
        cursor.execute("""
        INSERT INTO counselors (user_id, name, role)
        VALUES (%s, '김상담', 'senior')
        """, (user_id,))
        counselor_id = cursor.lastrowid

        # customers
        customers = [
            ("CUST-001", "홍길동"),   # 반복 반품
            ("CUST-002", "김민수"),   # 배송 지연
            ("CUST-003", "이영희"),   # AS
            ("CUST-004", "박지은"),   # 회원 혜택
            ("CUST-005", "최지훈"),   # 냉장고 고장 점검/AS
        ]
        cursor.executemany("""
        INSERT INTO customers (customer_id, name)
        VALUES (%s, %s)
        """, customers)

        # helper
        def create_session(customer_id, utterances, advice_json, duration, rating):
            cursor.execute("""
            INSERT INTO sessions (customer_id, counselor_id, status, started_at, ended_at)
            VALUES (%s, %s, 'closed', NOW() - INTERVAL %s SECOND, NOW())
            """, (customer_id, counselor_id, duration))
            sid = cursor.lastrowid

            for speaker, content in utterances:
                cursor.execute("""
                INSERT INTO utterances (session_id, speaker, content)
                VALUES (%s, %s, %s)
                """, (sid, speaker, content))

            cursor.execute("""
            INSERT INTO agent_outputs (session_id, agent_type, output_json)
            VALUES (%s, 'advisor', %s)
            """, (sid, json.dumps(advice_json, ensure_ascii=False)))

            cursor.execute("""
            INSERT INTO session_metrics (session_id, total_duration_sec, avg_response_time_sec, resolved)
            VALUES (%s, %s, %s, %s)
            """, (sid, duration, 4.5, True))

            cursor.execute("""
            INSERT INTO customer_reviews (session_id, rating, comment)
            VALUES (%s, %s, %s)
            """, (sid, rating, "전반적으로 만족"))

        # sessions
        # Session 1: 반품 (정상)
        create_session(
            "CUST-001",
            [
                ("customer", "반품하고 싶은데 절차가 어떻게 되나요?"),
                ("counselor", "구매 후 7일 이내 반품이 가능합니다."),
                ("agent", "구매 후 7일 이내 반품 가능함을 안내하세요.")
            ],
            {
                "advice": "구매 후 7일 이내 반품 가능함을 안내하세요.",
                "manual_refs": [
                    "반품 규정: 구매 후 7일 이내에는 무조건 반품이 가능합니다."
                ],
                "web_refs": []
            },
            300,
            4
        )

        # Session 2: 반품 반복 민원
        create_session(
            "CUST-001",
            [
                ("customer", "어제도 문의했는데 아직 반품 처리가 안 됐어요."),
                ("counselor", "처리 상태를 다시 확인해드리겠습니다."),
                ("agent", "기존 반품 요청 상태를 확인 후 고객에게 안내하세요.")
            ],
            {
                "advice": "기존 반품 요청 상태를 확인 후 진행 상황을 안내하세요.",
                "manual_refs": [
                    "환불 절차: 환불은 영수증 지참 시 3영업일 이내 처리됩니다."
                ],
                "web_refs": []
            },
            1200,
            2
        )

        # Session 3: 배송 지연
        create_session(
            "CUST-002",
            [
                ("customer", "배송이 4일째 안 와요."),
                ("counselor", "배송 지연 보상 여부를 확인해드리겠습니다."),
                ("agent", "배송 지연 보상 정책을 안내하세요.")
            ],
            {
                "advice": "3일 이상 배송 지연 시 보상 정책을 안내하세요.",
                "manual_refs": [
                    "배송 지연 보상: 3일 이상 지연 시 3000원 포인트 지급."
                ],
                "web_refs": []
            },
            280,
            5
        )

        # Session 4: AS 문의
        create_session(
            "CUST-003",
            [
                ("customer", "제품이 고장났는데 AS 되나요?"),
                ("counselor", "구매일 기준 1년 이내 무상 AS가 가능합니다.")
            ],
            None,
            600,
            4
        )

        # Session 5: 회원 혜택
        create_session(
            "CUST-004",
            [
                ("customer", "신규 회원 혜택이 뭐가 있나요?"),
                ("counselor", "10% 할인 쿠폰이 즉시 지급됩니다.")
            ],
            None,
            180,
            5
        )

        # Session 6: 냉장고 고장 (점검 절차 안내)
        create_session(
            "CUST-005",
            [
                ("customer", "냉장고가 갑자기 안 시원하고 소음도 커졌어요. 고장인가요?"),
                ("counselor", "기본 점검을 먼저 안내드리고, 지속되면 AS 접수를 도와드리겠습니다."),
                ("agent", "온도 설정, 문 패킹, 수평/환기 공간 확인을 안내하고 지속 시 AS 접수를 유도하세요.")
            ],
            {
                "advice": "온도 설정, 문 밀폐, 수평 및 환기 공간을 우선 점검하도록 안내하고 지속 시 AS 접수를 진행하세요.",
                "manual_refs": [
                    "냉장고 온도 점검: 온도 설정과 문 밀폐 상태를 확인하세요.",
                    "냉장고 소음 점검: 수평 및 환기 공간을 확인하세요.",
                    "AS 접수 안내: 점검 후에도 증상이 지속되면 AS 접수를 진행하세요."
                ],
                "web_refs": []
            },
            600,
            5
        )


        conn.close()
        logger.info("✅ PoC dummy data seeded.")

    except Exception as e:
        logger.error(f"❌ Failed to seed PoC data: {e}")


if __name__ == "__main__":
    init_db()
