from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import shutil
import os
from openai import OpenAI
from dotenv import load_dotenv
import logging

from backend.database import get_db_connection, init_db
from backend.rag_service import seed_manual_data

# Crews
from backend.crews.summary_crew import SummaryCrew
from backend.crews.advisor_crew import AdvisorCrew
from backend.crews.report_crew import ReportCrew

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

# --------------------
# Endpoints
# --------------------

@app.post("/api/agent/summary")
async def get_customer_summary(req: SummaryRequest):
    try:
        customer_id = req.customer_id
        crew = SummaryCrew()

        # ✅ Crew 실행
        crew_output = crew.kickoff(inputs={"customer_id": customer_id})

        # ✅ 핵심: text만 추출
        summary_text = (
            crew_output.text
            if hasattr(crew_output, "text")
            else str(crew_output)
        )

        # 고객 메타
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
                "last_session_at": str(meta["last_session_at"])
            },
            "raw_summary": summary_text   # ✅ 이제 문자열
        }

    except Exception as e:
        logger.error(f"Summary Crew Error: {e}")
        return {"error": "요약 정보를 가져올 수 없습니다."}





@app.post("/api/stt")
async def upload_audio(
    file: UploadFile = File(...),
    customer_id: str = Form(...)
):
    # --------------------
    # 1. Audio Save
    # --------------------
    os.makedirs("uploads", exist_ok=True)
    file_path = f"uploads/{file.filename}"

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # --------------------
    # 2. STT
    # --------------------
    try:
        if not os.getenv("OPENAI_API_KEY") or "your_" in os.getenv("OPENAI_API_KEY"):
            transcription_text = "반품하고 싶은데 절차가 어떻게 되나요? 3일 정도 지났어요."
        else:
            with open(file_path, "rb") as audio_file:
                transcript = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    language="ko"
                )
            transcription_text = transcript.text
    except Exception as e:
        logger.error(f"STT Error: {e}")
        transcription_text = "STT 변환 실패"

    # --------------------
    # 3. Agent 2 (Advisor)
    # --------------------
    advice = "상담 추천 실패"
    manual_refs = []
    web_refs = []

    try:
        crew_output = AdvisorCrew().kickoff(inputs={"query": transcription_text})

        output_model = None
        if hasattr(crew_output, "advice"):
            output_model = crew_output
        elif hasattr(crew_output, "pydantic") and crew_output.pydantic:
            output_model = crew_output.pydantic

        if output_model:
            advice = output_model.advice
            manual_refs = output_model.manual_refs
            web_refs = [
                {"title": r.title, "body": r.body, "url": r.url}
                for r in output_model.web_refs
            ]
        else:
            advice = str(crew_output)

    except Exception as e:
        logger.error(f"Advisor Crew Error: {e}")

    # --------------------
    # 4. DB Save (NEW SCHEMA)
    # --------------------
    try:
        # customer_id 방어
        if not customer_id or customer_id.strip() == "":
            customer_id = "anonymous_user"

        logger.info(f"[DEBUG] customer_id = '{customer_id}'")

        conn = get_db_connection()
        cursor = conn.cursor()

        # 4-1. 고객 생성
        cursor.execute(
            """
            INSERT INTO customers (customer_id)
            VALUES (%s)
            ON DUPLICATE KEY UPDATE customer_id = customer_id
            """,
            (customer_id,)
        )

        # 4-2. 세션 생성
        cursor.execute(
            """
            INSERT INTO sessions (customer_id, status)
            VALUES (%s, %s)
            """,
            (customer_id, "ongoing")
        )
        session_id = cursor.lastrowid

        # 4-3. 발화 저장
        cursor.execute(
            """
            INSERT INTO utterances (session_id, speaker, content)
            VALUES (%s, %s, %s)
            """,
            (session_id, "customer", transcription_text)
        )

        conn.close()

    except Exception as e:
        logger.error(f"DB Save Error: {e}")

    return {
        "text": transcription_text,
        "recommendation": advice,
        "manual_refs": manual_refs,
        "web_refs": web_refs
    }


@app.get("/api/agent/report")
async def get_report():
    try:
        result = ReportCrew().kickoff()
        return {"report": str(result)}
    except Exception as e:
        logger.error(f"Report Crew Error: {e}")
        return {"report": "리포트 생성 실패"}


# Frontend
app.mount("/", StaticFiles(directory="frontend", html=True), name="static_root")
