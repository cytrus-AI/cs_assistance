from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from backend.database import get_db_connection
import os


class SummaryService:


    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            api_key=os.getenv("OPENAI_API_KEY"),
            temperature=0.2
        )

        self.prompt = ChatPromptTemplate.from_template("""
            당신은 상담 지원 AI입니다.
            아래 고객의 과거 상담 이력을 사실 기반으로 요약하세요.

            목적:
            - 상담사가 고객 맥락을 빠르게 파악하도록 돕기 위함

            절대 하지 말 것:
            - 해결책 제안
            - 정책 해석
            - 판단 또는 감정적 평가

            요약 항목:
            1. 주요 문의 유형
            2. 이미 안내된 내용
            3. 반복 여부 및 주의 사항

            조건:
            - 한국어로 작성
            - 핵심 위주
            - 불필요한 서론 제거

            ==============================
            {history}
            ==============================

            출력 형식:
            - 주요 문의 유형: ...
            - 이미 안내된 내용: ...
            - 반복 여부 / 주의 사항: ...
            """)

    def _fetch_customer_history(self, customer_id: str) -> str:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                s.session_id,
                s.started_at,
                s.status,
                u.speaker,
                u.content,
                u.created_at
            FROM sessions s
            JOIN utterances u
                ON s.session_id = u.session_id
            WHERE s.customer_id = %s
            ORDER BY s.started_at DESC, u.created_at ASC
            """,
            (customer_id,)
        )

        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return "과거 상담 이력이 없습니다."

        lines = []
        current_session = None

        for r in rows:
            if current_session != r["session_id"]:
                lines.append(
                    f"\n[세션 {r['session_id']} | 상태: {r['status']} | 시작: {r['started_at']}]"
                )
                current_session = r["session_id"]

            lines.append(f"- {r['speaker']}: {r['content']}")

        return "\n".join(lines)

    def summarize(self, customer_id: str) -> str:
        history = self._fetch_customer_history(customer_id)

        messages = self.prompt.format_messages(history=history)

        response = self.llm.invoke(messages)

        return response.content
