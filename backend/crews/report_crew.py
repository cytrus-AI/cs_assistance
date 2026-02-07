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
        # 1. Agent
        analyst = Agent(
            role='Service Analyst',
            goal='Analyze service metrics and report utility.',
            backstory='You evaluate the efficiency of the AI service based on DB statistics.',
            tools=[CSTools().get_report_stats],
            verbose=True,
            allow_delegation=False,
            llm=self.llm
        )

        # 2. Task
        report_task = Task(
            description="Calculate the average consultation time and satisfaction score using the tool, and write a short efficiency report in Korean.",
            expected_output="A summary report of the current service metrics.",
            agent=analyst
        )

        # 3. Crew
        crew = Crew(
            agents=[analyst],
            tasks=[report_task],
            verbose=2,
            process=Process.sequential
        )

        result = crew.kickoff()
        return result
