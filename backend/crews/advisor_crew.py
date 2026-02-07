from crewai import Agent, Task, Crew, Process
from backend.tools.custom_tools import CSTools
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field
from typing import List
import os

class WebRef(BaseModel):
    title: str
    body: str
    url: str

class AdvisorOutput(BaseModel):
    advice: str = Field(description="The actual consultation advice script for the counselor.")
    manual_refs: List[str] = Field(description="List of internal manual text chunks used.")
    web_refs: List[WebRef] = Field(description="List of web search results used.")

class AdvisorCrew:
    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            api_key=os.getenv("OPENAI_API_KEY")
        )

    def kickoff(self, inputs):
        # 1. Agent
        advisor = Agent(
            role='Consultation Advisor',
            goal='Provide correct and helpful advice based on manuals and web search, keeping track of sources. Answer must be in Korean.',
            backstory='You are a veteran CS advisor. You ALWAYS cite your sources explicitly.',
            tools=[CSTools().search_manual_tool, CSTools().search_web_tool],
            verbose=True,
            allow_delegation=False,
            llm=self.llm
        )

        # 2. Task
        advice_task = Task(
            description=f"""
            User Query: {inputs['query']}
            
            1. Search the Internal Manual first.
            2. Search the Web.
            3. Generate a helpful advice script **in KOREAN**.
            4. COLLECT all the used manual chunks and web search results to populate the output fields.
            """,
            expected_output="A JSON object with advice (in Korean), manual_refs, and web_refs.",
            agent=advisor,
            output_pydantic=AdvisorOutput # Enforce structural output
        )

        # 3. Crew
        crew = Crew(
            agents=[advisor],
            tasks=[advice_task],
            verbose=2,
            process=Process.sequential
        )

        result = crew.kickoff()
        # Result is a CrewOutput object. The pydantic output is in result.pydantic
        return result

