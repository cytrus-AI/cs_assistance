from langchain_core.tools import tool
from backend.database import get_db_connection
from backend.rag_service import search_manual
from duckduckgo_search import DDGS
import logging

logger = logging.getLogger(__name__)

class CSTools:
    
    @tool("Search Internal Manual")
    def search_manual_tool(query: str):
        """Useful for searching company internal manuals and regulations. Input should be a search query string."""
        try:
            results = search_manual(query)
            return "\n".join(results) if results else "No manual found."
        except Exception as e:
            return f"Error searching manual: {e}"

    @tool("Search Web")
    def search_web_tool(query: str):
        """Useful for searching the internet for broader information, trends, or laws. Input should be a search query string."""
        web_refs = []
        
        # 1. Try DuckDuckGo
        try:
            for backend in ['api', 'html', 'lite']:
                try:
                    with DDGS() as ddgs:
                        results = list(ddgs.text(query, region='kr-kr', safesearch='on', max_results=2, backend=backend))
                        if results:
                            return "\n".join([f"Title: {r['title']}\nUrl: {r['href']}\nBody: {r['body']}" for r in results])
                except Exception:
                    continue
        except Exception as e:
            logger.error(f"DDG Search Error: {e}")

        # 2. Try Google Search (Fallback)
        try:
            from googlesearch import search
            results = list(search(query, num_results=2, advanced=True))
            if results:
                return "\n".join([f"Title: {r.title}\nUrl: {r.url}\nBody: {r.description}" for r in results])
        except Exception as e:
            logger.error(f"Google Search Error: {e}")
        
        
        # 3. Final Fallback (If all real searches fail)
        logger.warning("All Web Searches Failed.")
        return "Web search failed. Please try again later."

    @tool("Fetch Customer History")
    def fetch_customer_history(customer_id: str):
        """Fetches the last 3 consultation logs for a given customer ID."""
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM consultation_logs WHERE customer_id = %s ORDER BY created_at DESC LIMIT 3", 
                (customer_id,)
            )
            logs = cursor.fetchall()
            conn.close()
            if not logs:
                return "No previous consultation history found."
            
            history_text = "\n".join([f"- Date: {log['created_at']}, Summary: {log['summary']}" for log in logs])
            return history_text
        except Exception as e:
            return f"Error fetching history: {e}"

    @tool("Get Service Report Stats")
    def get_report_stats(dummy: str = ""):
        """Calculates average consultation time and satisfaction score from the database. Input is ignored."""
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT AVG(consultation_time) as avg_time, AVG(satisfaction_score) as avg_sat, COUNT(*) as total_count FROM consultation_logs")
            stats = cursor.fetchone()
            conn.close()
            return f"Total Consultations: {stats['total_count']}, Avg Time: {stats['avg_time']}, Avg Satisfaction: {stats['avg_sat']}"
        except Exception as e:
            return f"Error calculating stats: {e}"
