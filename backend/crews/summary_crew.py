from crewai import Agent, Task, Crew, Process
from langchain_openai import ChatOpenAI
from backend.database import get_db_connection
import os


class SummaryCrew:
    """
    Agent 1: 고객 과거 상담 이력 요약 Agent
    - DB에서 고객의 과거 상담 세션 + 발화를 직접 조회
    - 사실 기반으로 요약 (판단 / 해결책 제안 X)
    """

    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            api_key=os.getenv("OPENAI_API_KEY"),
            temperature=0.2  # 요약은 낮은 temperature가 안정적
        )

    def _fetch_customer_history(self, customer_id: str) -> str:
        """
        고객의 과거 상담 이력을
        세션 단위로 묶어서 LLM 입력용 텍스트로 구성
        """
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

        history_lines = []
        current_session = None

        for r in rows:
            if current_session != r["session_id"]:
                history_lines.append(
                    f"\n[세션 {r['session_id']} | 상태: {r['status']} | 시작: {r['started_at']}]"
                )
                current_session = r["session_id"]

            history_lines.append(
                f"- {r['speaker']}: {r['content']}"
            )

        return "\n".join(history_lines)

    def kickoff(self, inputs):
        customer_id = inputs["customer_id"]

        # 1️⃣ DB에서 고객 과거 이력 조회
        history_text = self._fetch_customer_history(customer_id)

        # 2️⃣ Agent 정의
        profiler = Agent(
            role="Customer History Summarizer",
            goal="상담사가 고객의 맥락을 빠르게 파악할 수 있도록 과거 상담 이력을 요약한다.",
            backstory="""
                당신은 숙련된 상담 지원 AI입니다.
                고객의 과거 상담 기록을 분석하여
                다음 목적만을 위해 요약을 수행합니다.

                - 고객이 과거에 어떤 유형의 문의를 했는지
                - 이미 안내된 내용이 무엇인지
                - 동일하거나 유사한 문의가 반복되었는지
                - 상담 시 주의해야 할 맥락이 있는지

                 절대 하지 말 것:
                - 해결책 제안
                - 정책 해석
                - 상담 방향 제시
                - 감정적 판단

                오직 사실 기반 요약만 수행하세요.
            """,
            verbose=True,
            allow_delegation=False,
            llm=self.llm
        )

        # 3️⃣ Task 정의
        summary_task = Task(
            description=f"""
            다음은 고객 ID [{customer_id}]의 과거 상담 이력입니다.

            ==============================
            {history_text}
            ==============================

            위 상담 기록을 바탕으로,
            상담사가 바로 참고할 수 있도록 아래 항목으로 요약하세요.

            1. 주요 문의 유형
            2. 이미 안내된 내용
            3. 반복 여부 및 주의 사항

            조건:
            - 한국어로 작성
            - 사실 기반 요약만 수행
            - 해결책이나 판단은 포함하지 말 것
            - 불필요한 서론 없이 핵심 위주로 작성
                        """,
                        expected_output="""
            상담사를 위한 고객 과거 상담 이력 요약 (한국어)

            형식 예시:
            - 주요 문의 유형: ...
            - 이미 안내된 내용: ...
            - 반복 여부 / 주의 사항: ...
            """,
            agent=profiler
        )

        # 4️⃣ Crew 실행
        crew = Crew(
            agents=[profiler],
            tasks=[summary_task],
            process=Process.sequential,
            verbose=2
        )

        return crew.kickoff()
