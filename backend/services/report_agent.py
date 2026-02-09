from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from backend.database import get_db_connection
import os


class ReportService:
    """
    서비스 운영 리포트 생성 서비스
    - DB 통계 수집: Python Service Layer
    - 분석/서술: LLM
    """

    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            api_key=os.getenv("OPENAI_API_KEY"),
            temperature=0.3
        )

        self.prompt = ChatPromptTemplate.from_template("""
        당신은 고객센터 운영 분석 전문가입니다.
        아래는 실제 데이터베이스에서 수집한 서비스 운영 통계입니다.

        이 통계를 기반으로
        POC 발표용 서비스 운영 리포트를 작성하세요.

        반드시 포함할 항목:
        - 전체 상담 건수
        - 상담 완료율
        - 평균 상담 시간
        - AI Agent 사용 비율
        - 주요 상담 유형 분석
        - 운영 관점에서의 개선 효과 요약

        작성 조건:
        - 한국어
        - 수치를 명확히 언급
        - 객관적이고 전문적인 보고서 톤
        - 불필요한 서론 없이 핵심 위주

        ==============================
        {stats}
        ==============================

        출력은 문단형 리포트로 작성하세요.
        """)

    # -------------------------
    # ✅ 핵심: DB 통계 수집
    # -------------------------
    def _collect_report_stats(self) -> dict:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 1. 전체 세션 수
        cursor.execute("SELECT COUNT(*) AS total FROM sessions")
        total_sessions = cursor.fetchone()["total"]

        # 2. 완료된 세션 수
        cursor.execute("""
            SELECT COUNT(*) AS closed
            FROM sessions
            WHERE status = 'closed'
        """)
        closed_sessions = cursor.fetchone()["closed"]

        # 3. 평균 상담 시간 (초)
        cursor.execute("""
            SELECT AVG(TIMESTAMPDIFF(SECOND, started_at, ended_at)) AS avg_duration
            FROM sessions
            WHERE ended_at IS NOT NULL
        """)
        avg_duration = cursor.fetchone()["avg_duration"] or 0

        # 4. Agent 사용 세션 수
        cursor.execute("""
            SELECT COUNT(DISTINCT session_id) AS agent_used
            FROM agent_outputs
        """)
        agent_used_sessions = cursor.fetchone()["agent_used"]

        # 5. 상담 유형 분포
        cursor.execute("""
            SELECT
                CASE
                    WHEN content LIKE '%반품%' THEN '반품'
                    WHEN content LIKE '%배송%' THEN '배송'
                    WHEN content LIKE '%환불%' THEN '환불'
                    WHEN content LIKE '%AS%' THEN 'AS'
                    ELSE '기타'
                END AS issue_type,
                COUNT(*) AS cnt
            FROM utterances
            WHERE speaker = 'customer'
            GROUP BY issue_type
            ORDER BY cnt DESC
        """)
        issue_stats = cursor.fetchall()

        conn.close()

        return {
            "total_sessions": total_sessions,
            "closed_sessions": closed_sessions,
            "completion_rate": round(
                closed_sessions / total_sessions * 100, 2
            ) if total_sessions else 0,
            "avg_duration_sec": round(avg_duration, 2),
            "agent_used_sessions": agent_used_sessions,
            "agent_usage_rate": round(
                agent_used_sessions / total_sessions * 100, 2
            ) if total_sessions else 0,
            "issue_distribution": issue_stats
        }

    # -------------------------
    # LLM 입력용 포맷
    # -------------------------
    def _format_stats(self, stats: dict) -> str:
        lines = [
            f"- 전체 상담 건수: {stats['total_sessions']}",
            f"- 상담 완료율: {stats['completion_rate']}%",
            f"- 평균 상담 시간(초): {stats['avg_duration_sec']}",
            f"- AI Agent 사용 비율: {stats['agent_usage_rate']}%",
            "- 상담 유형 분포:"
        ]

        for row in stats["issue_distribution"]:
            lines.append(f"  • {row['issue_type']}: {row['cnt']}건")

        return "\n".join(lines)

    # -------------------------
    # 외부 호출 메서드
    # -------------------------
    def generate_report(self) -> str:
        stats = self._collect_report_stats()
        stats_text = self._format_stats(stats)

        messages = self.prompt.format_messages(stats=stats_text)
        response = self.llm.invoke(messages)

        return response.content
