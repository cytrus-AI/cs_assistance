from langchain_core.tools import tool
from backend.database import get_db_connection
from backend.rag_service import search_manual
from duckduckgo_search import DDGS
import logging

logger = logging.getLogger(__name__)

class CSTools:

    # -----------------------------
    # Agent2용 (기존 유지)
    # -----------------------------
    @tool("Search Internal Manual")
    def search_manual_tool(query: str):
        """Search company internal manuals."""
        try:
            results = search_manual(query)
            return "\n".join(results) if results else "No manual found."
        except Exception as e:
            return f"Error searching manual: {e}"

    @tool("Search Web")
    def search_web_tool(query: str):
        """Search the web for external information."""
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, region="kr-kr", safesearch="on", max_results=2))
                if not results:
                    return "No web results found."

                return "\n".join([
                    f"Title: {r['title']}\nUrl: {r['href']}\nBody: {r['body']}"
                    for r in results
                ])
        except Exception as e:
            return f"Web search error: {e}"

    # -----------------------------
    # ✅ Agent1 핵심 Tool (NEW)
    # -----------------------------
    @tool("Fetch Customer History")
    def fetch_customer_history(customer_id: str):
        """
        Fetch recent consultation history of a customer
        using sessions + utterances tables.
        """
        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            cursor.execute("""
                SELECT
                    s.session_id,
                    s.started_at,
                    s.status,
                    u.speaker,
                    u.content
                FROM sessions s
                JOIN utterances u
                  ON s.session_id = u.session_id
                WHERE s.customer_id = %s
                ORDER BY s.started_at DESC, u.created_at ASC
                LIMIT 50
            """, (customer_id,))

            rows = cursor.fetchall()
            conn.close()

            if not rows:
                return "No previous consultation history found."

            history = []
            current_session = None

            for r in rows:
                if current_session != r["session_id"]:
                    history.append(
                        f"\n[Session {r['session_id']} | {r['status']} | {r['started_at']}]"
                    )
                    current_session = r["session_id"]

                history.append(f"{r['speaker']}: {r['content']}")

            return "\n".join(history)

        except Exception as e:
            return f"Error fetching customer history: {e}"
        
    # @tool("Get Service Report Stats")
    # def get_report_stats():
    #     """
    #     Collect service statistics for report generation.
    #     """
    #     conn = get_db_connection()
    #     cursor = conn.cursor()

    #     # 1. 전체 세션 수
    #     cursor.execute("SELECT COUNT(*) AS total FROM sessions")
    #     total_sessions = cursor.fetchone()["total"]

    #     # 2. 완료된 세션
    #     cursor.execute("""
    #         SELECT COUNT(*) AS closed
    #         FROM sessions
    #         WHERE status='closed'
    #     """)
    #     closed_sessions = cursor.fetchone()["closed"]

    #     # 3. 평균 상담 시간 (초)
    #     cursor.execute("""
    #         SELECT AVG(TIMESTAMPDIFF(SECOND, started_at, ended_at)) AS avg_duration
    #         FROM sessions
    #         WHERE ended_at IS NOT NULL
    #     """)
    #     avg_duration = cursor.fetchone()["avg_duration"] or 0

    #     # 4. Agent 사용 세션 수
    #     cursor.execute("""
    #         SELECT COUNT(DISTINCT session_id) AS agent_used
    #         FROM agent_outputs
    #     """)
    #     agent_used_sessions = cursor.fetchone()["agent_used"]

    #     # 5. 상담 유형 분포 (customer utterance 기준 키워드)
    #     cursor.execute("""
    #         SELECT
    #             CASE
    #                 WHEN content LIKE '%반품%' THEN '반품'
    #                 WHEN content LIKE '%배송%' THEN '배송'
    #                 WHEN content LIKE '%환불%' THEN '환불'
    #                 WHEN content LIKE '%AS%' THEN 'AS'
    #                 ELSE '기타'
    #             END AS issue_type,
    #             COUNT(*) AS cnt
    #         FROM utterances
    #         WHERE speaker='customer'
    #         GROUP BY issue_type
    #         ORDER BY cnt DESC
    #     """)
    #     issue_stats = cursor.fetchall()

    #     conn.close()

    #     return {
    #         "total_sessions": total_sessions,
    #         "closed_sessions": closed_sessions,
    #         "completion_rate": round(closed_sessions / total_sessions * 100, 2) if total_sessions else 0,
    #         "avg_duration_sec": round(avg_duration, 2),
    #         "agent_used_sessions": agent_used_sessions,
    #         "agent_usage_rate": round(agent_used_sessions / total_sessions * 100, 2) if total_sessions else 0,
    #         "issue_distribution": issue_stats
    #     }
