from crewai import Agent, Task, Crew, Process
from backend.tools.custom_tools import CSTools
from langchain_openai import ChatOpenAI
import os

class ReportCrew:
    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            api_key=os.getenv("OPENAI_API_KEY")
        )

    def kickoff(self):
        analyst = Agent(
            role="Service Analytics Expert",
            goal="Analyze real customer service performance using database statistics.",
            backstory="""
            당신은 고객센터 운영 분석 전문가입니다.
            수치 기반으로 서비스 효율을 평가하고,
            AI 상담 도입 효과를 명확히 설명해야 합니다.
            """,
            tools=[CSTools().get_report_stats],
            allow_delegation=False,
            verbose=True,
            llm=self.llm
        )

        report_task = Task(
            description="""
            1. Get Service Report Stats tool을 사용하여 실제 DB 통계를 수집하세요.
            2. 아래 항목을 반드시 포함한 리포트를 작성하세요.

            - 전체 상담 건수
            - 상담 완료율
            - 평균 상담 시간
            - AI Agent 사용 비율
            - 주요 상담 유형 분석
            - 운영 관점에서의 개선 효과 요약

            조건:
            - 한국어로 작성
            - 수치를 반드시 명시
            - POC 발표용 보고서 톤
            """,
            expected_output="A professional Korean service performance report.",
            agent=analyst
        )

        crew = Crew(
            agents=[analyst],
            tasks=[report_task],
            process=Process.sequential,
            verbose=2
        )

        return crew.kickoff()
