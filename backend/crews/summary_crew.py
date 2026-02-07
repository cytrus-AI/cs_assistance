from crewai import Agent, Task, Crew, Process
from backend.tools.custom_tools import CSTools
from langchain_openai import ChatOpenAI
import os

class SummaryCrew:
    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            api_key=os.getenv("OPENAI_API_KEY")
        )

    def kickoff(self, inputs):
        # 1. Agent
        profiler = Agent(
            role='Customer Profiler',
            goal='Analyze customer history and summarize key issues',
            backstory='You are an expert in understanding customer complaint history.',
            tools=[CSTools().fetch_customer_history],
            verbose=True,
            allow_delegation=False,
            llm=self.llm
        )

        # 2. Task
        summary_task = Task(
            description=f"Fetch consultation logs for customer {inputs['customer_id']} and summarize the recent issues in Korean.",
            expected_output="A concise summary of the customer's recent complaints and their status in Korean.",
            agent=profiler
        )

        # 3. Crew
        crew = Crew(
            agents=[profiler],
            tasks=[summary_task],
            verbose=2,
            process=Process.sequential
        )

        result = crew.kickoff()
        return result
