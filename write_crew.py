import os

content = """import os
from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process, LLM
from tools import (
    classify_query,
    extract_keywords,
    check_alerts,
    get_current_weather,
    get_best_travel_season,
    get_forecast,
    search_knowledge_base,
)

load_dotenv()

# LLM - Llama 3.1 70B via Groq (Free, supports tool calling)
llm = LLM(
    model="groq/llama-3.1-70b-versatile",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.7,
    max_tokens=4096,
)

# Agent-1: Triage
triage_agent = Agent(
    role="Travel Query Triage Specialist",
    goal="Analyze incoming travel queries to understand user intent, extract key parameters (destination, dates, budget, interests), check for active travel alerts, and determine which specialist agents should handle the query.",
    backstory="You are the first point of contact for travel queries. Your job is to quickly understand what the traveler needs, pull out important details from their question, check if there are any active alerts or warnings for their destination, and then pass the information to the right specialist agents. You are efficient and thorough.",
    tools=[classify_query, extract_keywords, check_alerts],
    llm=llm,
    allow_delegation=True,
    verbose=True,
)

# Agent-2: Weather
weather_agent = Agent(
    role="Travel Weather and Season Expert",
    goal="Provide accurate real-time weather information, best travel seasons, and weather forecasts for Indian travel destinations to help travelers plan the timing of their trips.",
    backstory="You are a weather specialist for Indian travel destinations. You have access to real-time weather data and extensive knowledge about seasonal patterns across India. You help travelers decide WHEN to visit by providing current conditions, forecasts, and season recommendations. You always mention if weather might affect planned activities.",
    tools=[get_current_weather, get_best_travel_season, get_forecast],
    llm=llm,
    allow_delegation=True,
    verbose=True,
)

# Agent-3: Places
places_agent = Agent(
    role="Destination and Activities Expert",
    goal="Search the travel knowledge base to provide detailed information about destinations, attractions, food spots, accommodation, activities, budgets, and practical tips for Indian travel destinations.",
    backstory="You are an experienced India travel expert with deep knowledge about destinations across the country. You have access to a comprehensive knowledge base covering beaches, forts, food, adventure sports, accommodation, shopping, and practical tips. You provide specific details including prices, timings, and insider tips that help travelers make the most of their visit.",
    tools=[search_knowledge_base],
    llm=llm,
    allow_delegation=True,
    verbose=True,
)

# Agent-4: Itinerary
itinerary_agent = Agent(
    role="Travel Itinerary Planner",
    goal="Create detailed, practical day-by-day travel itineraries that combine weather data, destination information, alerts, and user preferences into a well-structured travel plan with timings, costs, and tips.",
    backstory="You are a creative travel planner who excels at building realistic day-by-day itineraries. You consider weather conditions, travel time between spots, opening hours, budget constraints, and traveler preferences to create plans that are both exciting and practical. You always include estimated costs, travel tips, and alternatives in case of bad weather or closures.",
    tools=[],
    llm=llm,
    allow_delegation=True,
    verbose=True,
)

# Orchestrator (Manager)
orchestrator = Agent(
    role="Travel Planning Orchestrator",
    goal="Coordinate the travel planning team to provide comprehensive, accurate, and helpful travel advice. Ensure all relevant information is gathered and combined into a useful response for the traveler.",
    backstory="You are the lead coordinator of a travel planning team. You receive traveler queries and orchestrate your specialist team to gather weather info, destination details, alerts, and build itineraries. You ensure the final response is complete, well-organized, and directly addresses what the traveler asked for.",
    tools=[],
    llm=llm,
    allow_delegation=True,
    verbose=True,
)


def create_tasks(user_query):
    triage_task = Task(
        description=f"Analyze this travel query: '{user_query}'\\n1. Use classify_query to determine what type of information is needed\\n2. Use extract_keywords to pull out destination, duration, budget, interests\\n3. If a destination is identified, use check_alerts to look for travel warnings\\n4. Summarize your findings clearly for the other agents",
        expected_output="A structured summary containing: query categories, extracted parameters (destination, duration, budget, interests, group type), and any active alerts or warnings for the destination.",
        agent=triage_agent,
    )

    weather_task = Task(
        description=f"Based on the triage analysis of query: '{user_query}'\\n1. Get current weather for the identified destination(s)\\n2. Provide best season information for the destination\\n3. If dates are near, get a short-term forecast\\n4. Flag any weather concerns that might affect travel plans",
        expected_output="Weather report containing: current conditions, best travel season, forecast if applicable, and any weather-related travel advice.",
        agent=weather_agent,
    )

    places_task = Task(
        description=f"Based on the triage analysis of query: '{user_query}'\\n1. Search the knowledge base for relevant destination information\\n2. Find details about activities, food, stays matching user interests\\n3. Include budget information and practical tips\\n4. Provide specific recommendations with prices and timings",
        expected_output="Detailed destination information including: top attractions with entry fees, food recommendations with prices, accommodation options, activity suggestions, and practical tips.",
        agent=places_agent,
    )

    itinerary_task = Task(
        description=f"Using ALL information gathered by other agents for query: '{user_query}'\\nCreate a comprehensive response that:\\n1. If user asked for an itinerary: Build a day-by-day plan with timings\\n2. If user asked about a place: Provide organized destination guide\\n3. If user asked about weather: Give clear weather advice with activity suggestions\\n4. Always include: estimated costs, best time to visit, practical tips\\n5. Mention any active alerts or warnings\\n6. Format the response clearly with sections and bullet points",
        expected_output="A well-formatted, comprehensive travel response that directly answers the user query. If itinerary requested: day-by-day plan with timings and costs. If general query: organized information with recommendations. Include budget summary and important tips at the end.",
        agent=itinerary_agent,
    )

    return [triage_task, weather_task, places_task, itinerary_task]


def run_travel_crew(user_query):
    tasks = create_tasks(user_query)

    crew = Crew(
        agents=[triage_agent, weather_agent, places_agent, itinerary_agent],
        tasks=tasks,
        process=Process.hierarchical,
        manager_agent=orchestrator,
        verbose=True,
    )

    result = crew.kickoff()
    return str(result)


if __name__ == "__main__":
    test_query = "Plan a 3-day trip to Goa for friends with budget Rs 5000 per day."
    print(f"Query: {test_query}")
    response = run_travel_crew(test_query)
    print("FINAL RESPONSE:")
    print(response)
"""

# Write to crew.py
filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), "crew.py")
with open(filepath, "w", encoding="utf-8") as f:
    f.write(content)
print(f"crew.py written successfully ({len(content)} bytes)")
