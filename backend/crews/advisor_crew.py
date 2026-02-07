from crewai import Agent, Task, Crew, Process
from backend.tools.custom_tools import CSTools
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field
from typing import List
import os


# -----------------------------
# Output Schemas
# -----------------------------
class WebRef(BaseModel):
    title: str
    body: str
    url: str


class AdvisorOutput(BaseModel):
    advice: str = Field(
        description="상담사가 그대로 읽을 수 있는 상담 가이드 문구 (한국어)"
    )
    manual_refs: List[str] = Field(
        description="답변에 사용한 사내 매뉴얼 문구 리스트"
    )
    web_refs: List[WebRef] = Field(
        description="답변에 참고한 웹 검색 결과 리스트"
    )


# -----------------------------
# Advisor Crew
# -----------------------------
class AdvisorCrew:
    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            api_key=os.getenv("OPENAI_API_KEY")
        )
        self.tools = CSTools()

    def kickoff(self, inputs):
        user_query = inputs["query"]

        # 1️⃣ 사내 매뉴얼을 먼저 직접 조회 (LLM 이전 단계)
        manual_context = self.tools.search_manual_tool(user_query)

        # 2️⃣ Agent 정의
        advisor = Agent(
            role="Consultation Advisor",
            goal="""
            고객 발화를 바탕으로,
            사내 매뉴얼과 신뢰 가능한 정보를 근거로
            상담사가 바로 사용할 수 있는 안내 문구를 작성한다.
            """,
            backstory="""
            당신은 숙련된 고객센터 상담 지원 AI입니다.
            사내 매뉴얼을 최우선 근거로 삼으며,
            추측이나 과장 없이 사실만 전달합니다.
            """,
            tools=[
                self.tools.search_manual_tool,
                self.tools.search_web_tool
            ],
            verbose=True,
            allow_delegation=False,
            llm=self.llm
        )

        # 3️⃣ Task (🔥 매뉴얼 직접 주입)
        advice_task = Task(
            description=f"""
            고객 발화:
            "{user_query}"

            ===============================
            [사내 매뉴얼 검색 결과]
            {manual_context}
            ===============================

            지침:
            1. 위 사내 매뉴얼 내용을 **최우선 근거**로 사용하세요.
            2. 매뉴얼에 없는 내용만 웹 검색으로 보완하세요.
            3. 상담사가 그대로 읽어도 되는 말투로 작성하세요.
            4. 한국어로 작성하세요.
            5. 해결책을 단정하지 말고, 안내 위주로 작성하세요.

            출력 형식:
            - advice: 상담 가이드 문구
            - manual_refs: 실제로 참고한 매뉴얼 문구 원문
            - web_refs: 참고한 웹 검색 결과 (있을 경우)
            """,
            expected_output="""
            advice, manual_refs, web_refs를 포함한 JSON 객체
            """,
            agent=advisor,
            output_pydantic=AdvisorOutput
        )

        # 4️⃣ Crew 실행
        crew = Crew(
            agents=[advisor],
            tasks=[advice_task],
            process=Process.sequential,
            verbose=2
        )

        result = crew.kickoff()
        return result
