from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import shutil
import os
from openai import OpenAI
from dotenv import load_dotenv
import logging
import json

from backend.database import get_db_connection, init_db
from backend.rag_service import seed_manual_data

# Crews
from backend.services.summary_agent import SummaryService
from backend.services.report_agent import ReportService

#from backend.crews.summary_crew import SummaryCrew
from backend.crews.advisor_crew import AdvisorCrew
#from backend.crews.report_crew import ReportCrew

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# OpenAI
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup
@app.on_event("startup")
async def startup_event():
    init_db()
    seed_manual_data()

# --------------------
# Models
# --------------------
class SummaryRequest(BaseModel):
    customer_id: str

class EndSessionRequest(BaseModel):
    session_id: int

# --------------------
# Endpoints
# --------------------

@app.post("/api/agent/summary")
async def get_customer_summary(req: SummaryRequest):
    try:
        customer_id = req.customer_id

        # ✅ LangChain 요약 서비스 호출
        summary_service = SummaryService()
        summary_text = summary_service.summarize(customer_id)

        # ✅ 고객 메타 정보 조회 (기존 그대로)
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                c.customer_id,
                c.name,
                COUNT(s.session_id) AS total_sessions,
                MAX(s.started_at) AS last_session_at
            FROM customers c
            LEFT JOIN sessions s ON c.customer_id = s.customer_id
            WHERE c.customer_id = %s
            GROUP BY c.customer_id, c.name
        """, (customer_id,))

        meta = cursor.fetchone()
        conn.close()

        return {
            "customer": {
                "id": meta["customer_id"],
                "name": meta["name"] or "이름 없음",
                "total_sessions": meta["total_sessions"],
                "last_session_at": (
                    str(meta["last_session_at"])
                    if meta["last_session_at"] else None
                )
            },
            "raw_summary": summary_text  # ✅ 이미 문자열
        }

    except Exception as e:
        logger.exception("Summary Service Error")
        return {"error": "요약 정보를 가져올 수 없습니다."}





# --------------------
# STT + Advisor
# --------------------
@app.post("/api/stt")
async def stt(
    file: UploadFile = File(...),
    customer_id: str = Form(...),
    session_id: int | None = Form(None)
):
    os.makedirs("uploads", exist_ok=True)
    path = f"uploads/{file.filename}"
    with open(path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    transcription = "반품하고 싶은데 절차가 어떻게 되나요?"
    if os.getenv("OPENAI_API_KEY"):
        with open(path, "rb") as audio:
            transcription = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio,
                language="ko"
            ).text

    conn = get_db_connection()
    cursor = conn.cursor()

    # 고객
    cursor.execute("""
        INSERT INTO customers (customer_id)
        VALUES (%s)
        ON DUPLICATE KEY UPDATE customer_id = customer_id
    """, (customer_id,))

    # 세션
    if session_id is None:
        cursor.execute("""
            INSERT INTO sessions (customer_id, counselor_id, status)
            VALUES (%s, %s, 'ongoing')
        """, (customer_id, 1))  # 김상담 = 1
        session_id = cursor.lastrowid




    # 고객 발화만 저장
    cursor.execute("""
        INSERT INTO utterances (session_id, speaker, content)
        VALUES (%s, 'customer', %s)
    """, (session_id, transcription))
    conn.close()

    # Agent2
    advisor = AdvisorCrew()
    advice_output = advisor.kickoff({"query": transcription})

    # AI 응답 저장 (agent utterance)
    conn2 = get_db_connection()
    cursor2 = conn2.cursor()

    # Agent 출력 메타데이터 저장
    cursor2.execute("""
        INSERT INTO agent_outputs (session_id, agent_type, output_json)
        VALUES (%s, 'advisor', %s)
    """, (session_id, json.dumps({
        "advice": advice_output.advice,
        "manual_refs": advice_output.manual_refs,
        "web_refs": [{"title": w.title, "body": w.body, "url": w.url} for w in advice_output.web_refs]
    }, ensure_ascii=False)))
    
    conn2.close()


    return {
        "session_id": session_id,
        "text": transcription,
        "recommendation": advice_output.advice,
        "manual_refs": advice_output.manual_refs,
        "web_refs": [
            {"title": w.title, "body": w.body, "url": w.url}
            for w in advice_output.web_refs
        ]
    }


@app.get("/api/agent/report")
async def get_report():
    try:
        report_service = ReportService()
        report_text = report_service.generate_report()

        return {
            "report": report_text
        }

    except Exception as e:
        logger.exception("Report Service Error")
        return {"error": "리포트를 생성할 수 없습니다."}


@app.post("/api/session/end")
async def end_session(req: EndSessionRequest):
    logger.info(f"[END SESSION] session_id={req.session_id}")

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE sessions
        SET status='closed',
            ended_at=NOW(),
            counselor_id = 1 
        WHERE session_id=%s
    """, (req.session_id,)) #김상담 고정

    logger.info(f"[END SESSION] affected rows={cursor.rowcount}")
    conn.close()

    return {"ok": True}


# Frontend
app.mount("/", StaticFiles(directory="frontend", html=True), name="static_root")
