from fastapi import FastAPI, UploadFile, File, Form, HTTPException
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

# Import Agents
# Import Crews
from backend.crews.summary_crew import SummaryCrew
from backend.crews.advisor_crew import AdvisorCrew
from backend.crews.report_crew import ReportCrew

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Dependencies ---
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

@app.on_event("startup")
async def startup_event():
    try:
        init_db()
    except Exception as e:
        logger.warning(f"DB Init failed: {e}")
    seed_manual_data()

# --- Models ---
class SummaryRequest(BaseModel):
    customer_id: str

# --- Endpoints ---

@app.post("/api/agent/summary")
async def get_customer_summary(req: SummaryRequest):
    try:
        # CrewAI Execution
        result = SummaryCrew().kickoff(inputs={'customer_id': req.customer_id})
        return {"summary": str(result)}
    except Exception as e:
        logger.error(f"Summary Crew Error: {e}")
        return {"summary": "요약 정보를 가져올 수 없습니다."}

@app.post("/api/stt")
async def upload_audio(file: UploadFile = File(...), customer_id: str = Form(...)):
    # 1. Save Audio
    os.makedirs("uploads", exist_ok=True)
    file_path = f"uploads/{file.filename}"
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # 2. STT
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

    # 3. Agent 2 Call (Advisor Crew)
    advice = "상담 추천 실패"
    manual_refs = []
    web_refs = []
    
    try:
        crew_output = AdvisorCrew().kickoff(inputs={'query': transcription_text})
        
        # Robust Parsing of Crew Output
        output_model = None
        
        # Case 1: crew_output IS the Pydantic model (Direct return)
        if hasattr(crew_output, 'advice') and hasattr(crew_output, 'web_refs'):
            output_model = crew_output
            
        # Case 2: crew_output is CrewOutput object with .pydantic field
        elif hasattr(crew_output, 'pydantic') and crew_output.pydantic:
            output_model = crew_output.pydantic

        # Case 3: crew_output is CrewOutput object with .json_dict field
        elif hasattr(crew_output, 'json_dict') and crew_output.json_dict:
            # Manually map dict to expectations if needed, or just use dict info
            # For now, let's try to assume it matched the structure
            pass 

        if output_model:
            advice = output_model.advice
            manual_refs = output_model.manual_refs
            # Convert Pydantic WebRef objects to dicts
            web_refs = [{"title": r.title, "body": r.body, "url": r.url} for r in output_model.web_refs]
        else:
            # Fallback
            advice = str(crew_output)
            
    except Exception as e:
        logger.error(f"Advisor Crew Error: {e}")

    # 4. Save Log
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO consultation_logs (customer_id, stt_text, summary, consultation_time, satisfaction_score) VALUES (%s, %s, %s, %s, %s)",
            (customer_id, transcription_text, "상담 진행 중 (CrewAI)", 120, 5) 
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

# Mount Frontend at root (Must be last)
app.mount("/", StaticFiles(directory="frontend", html=True), name="static_root")
