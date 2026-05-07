"""
Crew - Multi-Agent Travel Planner (Azure Mistral Large 3)
============================================================
Architecture:
  - Triage Agent: Classifies query, extracts keywords, checks alerts
  - Weather Agent: Uses MCP server tools for weather data
  - Places Agent: RAG search on knowledge base
  - Itinerary Agent: Builds day-by-day plans from context
  - Orchestrator decides which agents to activate based on query

LLM: Mistral Large 3 via Azure AI Foundry (OpenAI-compatible endpoint)
Tools: Agents call tools directly via LLM function calling
MCP: Weather tools served by MCP server (mcp_server.py via stdio)
"""

import os
import sys
import json
sys.path.insert(0, r"C:\lm")

from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process, LLM

# Tool imports - Triage & Places (direct tools)
from tools import (
    classify_query,
    extract_keywords,
    check_alerts,
    search_knowledge_base,
)

# MCP-based weather tools (calls mcp_server.py via stdio protocol)
from mcp_tools import (
    get_weather_mcp,
    get_best_season_mcp,
    get_forecast_mcp,
)

load_dotenv()

# ═══════════════════════════════════════════════════════════════
# LLM Configuration - Azure AI Foundry Mistral Large 3
# ═══════════════════════════════════════════════════════════════

llm = LLM(
    model="openai/Mistral-Large-3",
    base_url="https://cistraining.services.ai.azure.com/openai/v1/",
    api_key=os.getenv("AZURE_MISTRAL_API_KEY"),
    temperature=0.7,
    max_tokens=2048,
)


# ═══════════════════════════════════════════════════════════════
# AGENT DEFINITIONS (with tools for autonomous operation)
# ═══════════════════════════════════════════════════════════════

def _create_triage_agent():
    """Agent-1: Triage - Classifies query and routes to other agents."""
    return Agent(
        role="Triage Agent",
        goal=(
            "Analyze the user's travel query to determine what information is needed. "
            "Classify the query, extract key parameters (destination, dates, budget), "
            "and check for any active travel alerts."
        ),
        backstory=(
            "You are the first responder in a travel planning system. You analyze "
            "incoming queries, extract structured information, and check for safety "
            "alerts. Your classification determines which specialist agents get activated."
        ),
        tools=[classify_query, extract_keywords, check_alerts],
        llm=llm,
        allow_delegation=False,
        verbose=True,
    )


def _create_weather_agent():
    """Agent-2: Weather - Uses MCP server for real-time weather data."""
    return Agent(
        role="Weather Agent",
        goal=(
            "Provide comprehensive weather information for travel destinations. "
            "Get current conditions, best travel seasons, and multi-day forecasts "
            "to help travelers plan their trips."
        ),
        backstory=(
            "You are a weather specialist connected to the MCP Weather Server. "
            "You fetch real-time weather data, seasonal recommendations, and forecasts. "
            "Always provide actionable advice: what to pack, best time to visit, "
            "and any weather-related travel warnings."
        ),
        tools=[get_weather_mcp, get_best_season_mcp, get_forecast_mcp],
        llm=llm,
        allow_delegation=False,
        verbose=True,
        max_iter=15,
    )


def _create_places_agent():
    """Agent-3: Places - RAG search on travel knowledge base."""
    return Agent(
        role="Places Agent",
        goal=(
            "Find and present detailed information about travel destinations, "
            "attractions, food spots, activities, and local tips from the knowledge base."
        ),
        backstory=(
            "You are an India travel expert with access to a rich knowledge base "
            "covering 23+ destinations. You search for relevant information and "
            "present specific place names, timings, costs, and practical details. "
            "Never give generic advice — always cite specific places from your search results."
        ),
        tools=[search_knowledge_base],
        llm=llm,
        allow_delegation=False,
        verbose=True,
    )


def _create_itinerary_agent():
    """Agent-4: Itinerary - Builds day-by-day travel plans."""
    return Agent(
        role="Itinerary Agent",
        goal=(
            "Create detailed, practical day-by-day travel itineraries with timings, "
            "estimated costs, transport options, and tips."
        ),
        backstory=(
            "You are a travel itinerary specialist. You take destination info, "
            "weather data, and user preferences to create well-structured plans. "
            "Include morning/afternoon/evening activities, estimated costs in INR, "
            "travel time between spots, and local tips."
        ),
        tools=[],
        llm=llm,
        allow_delegation=False,
        verbose=True,
    )


# ═══════════════════════════════════════════════════════════════
# MAIN ENTRY POINT - Dynamic Agent Routing
# ═══════════════════════════════════════════════════════════════

def run_travel_crew(user_query: str) -> str:
    """
    Dynamic multi-agent travel planner.
    
    Flow:
    1. Python-level triage (fast classification, no LLM cost)
    2. Activate only relevant agents based on query type
    3. Each agent autonomously calls its tools via Mistral's function calling
    4. Results are combined into a comprehensive response
    
    This is NON-SEQUENTIAL: only relevant agents run, and they use tools independently.
    """

    # ─── Step 1: Fast Python-level classification (no LLM needed) ───
    classification_raw = classify_query.run(user_query)
    keywords_raw = extract_keywords.run(user_query)

    try:
        class_data = json.loads(classification_raw)
    except (json.JSONDecodeError, TypeError):
        class_data = {
            "categories": ["general"],
            "needs_weather_agent": False,
            "needs_places_agent": True,
            "needs_itinerary_agent": False,
        }

    try:
        kw_data = json.loads(keywords_raw)
    except (json.JSONDecodeError, TypeError):
        kw_data = {"destinations": ["not specified"], "duration": "not specified"}

    needs_weather = class_data.get("needs_weather_agent", False)
    needs_places = class_data.get("needs_places_agent", False)
    needs_itinerary = class_data.get("needs_itinerary_agent", False)

    # Additional keyword-based routing for edge cases
    query_lower = user_query.lower()
    if any(w in query_lower for w in ["weather", "climate", "temperature", "forecast"]):
        needs_weather = True
    if "best time" in query_lower or "when to visit" in query_lower or "season" in query_lower:
        needs_weather = True
    if any(w in query_lower for w in ["plan", "itinerary", "day-by-day", "schedule"]):
        needs_itinerary = True
    if any(w in query_lower for w in ["places", "things to do", "attractions", "food", "restaurants"]):
        needs_places = True

    # Default fallback: at least one agent should run
    if not needs_weather and not needs_places and not needs_itinerary:
        needs_places = True

    # Itinerary needs grounded KB data — ensure Places Agent runs first to retrieve it
    if needs_itinerary and not needs_places:
        needs_places = True

    destinations = kw_data.get("destinations", ["not specified"])
    destination = destinations[0] if destinations and destinations[0] != "not specified" else "India"
    duration = kw_data.get("duration", "not specified")

    # Map regions/states to main cities for weather lookups
    CITY_MAP = {
        "goa": "Panaji", "ladakh": "Leh", "andaman": "Port Blair",
        "kerala": "Kochi", "meghalaya": "Shillong", "rajasthan": "Jaipur",
        "sikkim": "Gangtok", "himachal": "Shimla",
    }
    weather_city = CITY_MAP.get(destination.lower(), destination)

    # ─── Triage Summary (visible in UI) ───
    categories = class_data.get("categories", ["general"])
    triage_summary = (
        "**Triage Agent Analysis:**\n"
        f"- **Query classified as:** {', '.join(categories)}\n"
        f"- **Destination detected:** {destination}\n"
        f"- **Duration:** {kw_data.get('duration', 'not specified')}\n"
        f"- **Budget:** {kw_data.get('budget', 'not specified')}\n"
        f"- **Group type:** {kw_data.get('group_type', 'not specified')}\n"
        f"- **Interests:** {', '.join(kw_data.get('interests', ['general sightseeing']))}\n"
        f"- **Agents to activate:** "
        f"{'Weather ' if needs_weather else ''}"
        f"{'Places ' if needs_places else ''}"
        f"{'Itinerary' if needs_itinerary else ''}"
        "\n"
    )

    # Track activated agents
    agents_activated = ["Triage Agent (classification + keywords)"]

    # ─── Step 2: Create agents and tasks dynamically ───
    agents = []
    tasks = []

    # --- Weather Agent (tools from MCP server) ---
    if needs_weather:
        weather_agent = _create_weather_agent()
        weather_task = Task(
            description=(
                f"User query: '{user_query}'\n"
                f"Destination: {destination}\n"
                f"City for weather lookup: {weather_city}\n\n"
                "INSTRUCTIONS (call tools ONE AT A TIME, sequentially):\n"
                f"Step 1: Call get_weather_mcp with city='{weather_city}'\n"
                "Step 2: After getting the result, call get_best_season_mcp with "
                f"destination='{destination}'\n"
                "Step 3: After getting the result, call get_forecast_mcp with "
                f"city='{weather_city}' and days=3\n"
                "Step 4: Combine all results into a clear weather advisory\n\n"
                "IMPORTANT: Call only ONE tool per step. Do NOT call multiple tools at once.\n"
                "Include: current temperature, conditions, best months to visit, "
                "months to avoid, and upcoming forecast."
            ),
            expected_output=(
                "Weather report with: current conditions, best season recommendation, "
                "3-day forecast, and packing advice."
            ),
            agent=weather_agent,
        )
        agents.append(weather_agent)
        tasks.append(weather_task)
        agents_activated.append("Weather Agent (MCP: weather + season + forecast)")

    # --- Places Agent (LLM calls search_knowledge_base tool autonomously) ---
    places_task = None
    if needs_places:
        places_agent = _create_places_agent()
        places_task = Task(
            description=(
                f"User query: '{user_query}'\n"
                f"Destination: {destination}\n\n"
                "INSTRUCTIONS:\n"
                f"1. Call search_knowledge_base with query='{user_query}' and destination='{destination}'\n"
                "2. If the tool returns status='NO_DATA_FOUND', output the exact message from the tool and stop.\n"
                "3. Otherwise, present ONLY information returned by the tool — do NOT add training knowledge.\n"
                "4. For any field not in the tool result, write: 'Not available in knowledge base'\n\n"
                "FORMAT (one entry per result):\n"
                "**<Title>** (from knowledge base)\n"
                "- What: <from content only>\n"
                "- Cost: <from content, or 'Not available in knowledge base'>\n"
                "- Timings: <from content, or 'Not available in knowledge base'>\n"
                "- Best time: <from content, or 'Not available in knowledge base'>\n"
                "- Tip: <from content, or 'Not available in knowledge base'>"
            ),
            expected_output=(
                "Places/food items with details drawn strictly from the knowledge base tool result. "
                "Missing fields shown as 'Not available in knowledge base'. "
                "If tool returns NO_DATA_FOUND, output the exact message from the tool."
            ),
            agent=places_agent,
        )
        agents.append(places_agent)
        tasks.append(places_task)
        agents_activated.append("Places Agent (RAG: search_knowledge_base tool)")

    # --- Itinerary Agent (pure planner — no tools, uses Places Agent output as context) ---
    if needs_itinerary:
        itinerary_agent = _create_itinerary_agent()
        itinerary_task = Task(
            description=(
                f"User query: '{user_query}'\n"
                f"Destination: {destination}\n"
                f"Duration: {duration}\n"
                f"Budget: {kw_data.get('budget', 'not specified')}\n"
                f"Group: {kw_data.get('group_type', 'not specified')}\n"
                f"Interests: {', '.join(kw_data.get('interests', ['general']))}\n\n"
                "INSTRUCTIONS:\n"
                "1. Use the place names and details from the Places Agent output (provided as context) "
                "to build a day-by-day itinerary\n"
                "2. Include morning/afternoon/evening slots\n"
                "3. Add estimated costs in INR and travel time between spots\n"
                "4. For any detail not in the context, clearly note it as an estimate"
            ),
            expected_output=(
                "Day-by-day itinerary with timings, places grounded in the KB data, "
                "estimated costs (INR), and practical tips."
            ),
            agent=itinerary_agent,
            context=[places_task] if places_task else [],
        )
        agents.append(itinerary_agent)
        tasks.append(itinerary_task)
        agents_activated.append("Itinerary Agent (day-by-day planning)")

    # ─── Step 3: Check alerts (Python-level, fast) ───
    alerts_info = ""
    if destination != "India":
        alerts_raw = check_alerts.run(destination)
        try:
            alerts_data = json.loads(alerts_raw)
            if alerts_data.get("alert_count", 0) > 0:
                alerts_info = "\n\n---\n⚠️ **Travel Alerts for " + destination + ":**\n"
                for alert in alerts_data["alerts"]:
                    alerts_info += f"- **{alert['type']}** ({alert['severity']}): {alert['title']}\n"
                    alerts_info += f"  {alert['description']}\n"
        except (json.JSONDecodeError, TypeError):
            pass

    # ─── Step 4: Execute Crew (agents call tools autonomously) ───
    if tasks:
        crew = Crew(
            agents=agents,
            tasks=tasks,
            process=Process.sequential,
            verbose=True,
        )
        crew_result = str(crew.kickoff())
    else:
        crew_result = f"Query classified as: {class_data.get('categories', ['general'])}\nNo specific agent needed."

    # ─── Step 5: Build final response with attribution ───
    header = triage_summary + "\n---\n\n"
    header += "**Agents Activated:**\n"
    for a in agents_activated:
        header += f"- {a}\n"
    header += "\n---\n\n"

    return header + crew_result + alerts_info


if __name__ == "__main__":
    test_query = "What is the best time to visit Ladakh? How is the weather now?"
    print(f"Query: {test_query}")
    print("=" * 60)
    response = run_travel_crew(test_query)
    print("\nFINAL RESPONSE:")
    print(response)
