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
