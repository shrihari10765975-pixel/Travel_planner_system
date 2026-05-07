"""
Tools - Agent Tool Definitions
================================
All tools used by the 4 agents, wrapped as CrewAI @tool functions.

Agent-1 (Triage): classify_query, extract_keywords, check_alerts
Agent-2 (Weather): get_current_weather, get_best_travel_season, get_forecast
Agent-3 (Places): search_knowledge_base
Agent-4 (Itinerary): No tools (pure LLM reasoning)
"""

import os
import json
import re
import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from crewai.tools import tool

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ALERTS_PATH = os.path.join(BASE_DIR, "data", "alerts.json")

# ═══════════════════════════════════════════════════════════════
# AGENT-1 (TRIAGE) TOOLS
# ═══════════════════════════════════════════════════════════════

@tool
def classify_query(query: str) -> str:
    """
    Classify a travel query into categories to determine which agents should handle it.
    Categories: weather, places, itinerary, budget, food, adventure, general.
    A query can belong to multiple categories.

    Args:
        query: The user's travel query text
    """
    query_lower = query.lower()

    categories = []

    # Weather keywords
    weather_words = ["weather", "temperature", "rain", "snow", "climate", "season", "monsoon", "hot", "cold", "humid", "when to visit", "best time"]
    if any(w in query_lower for w in weather_words):
        categories.append("weather")

    # Places/destination keywords
    places_words = ["places", "see", "attractions", "things to do", "sightseeing", "beach", "fort", "temple", "museum", "market"]
    if any(w in query_lower for w in places_words):
        categories.append("places")

    # Itinerary keywords
    itinerary_words = ["itinerary", "plan", "days", "schedule", "trip", "tour", "route", "day 1", "day 2", "weekend", "week"]
    if any(w in query_lower for w in itinerary_words):
        categories.append("itinerary")

    # Budget keywords
    budget_words = ["budget", "cost", "cheap", "expensive", "price", "rs", "money", "afford", "per day", "spend"]
    if any(w in query_lower for w in budget_words):
        categories.append("budget")

    # Food keywords (use word boundaries to avoid "eat" matching inside "weather")
    food_words = ["food", "restaurant", "cafe", "cuisine", "street food", "dish", "meal"]
    if any(w in query_lower for w in food_words) or re.search(r'\beat\b', query_lower):
        categories.append("food")

    # Adventure keywords
    adventure_words = ["adventure", "trek", "rafting", "bungee", "scuba", "dive", "hike", "climb", "sport", "camping"]
    if any(w in query_lower for w in adventure_words):
        categories.append("adventure")

    # Default
    if not categories:
        categories.append("general")

    result = {
        "query": query,
        "categories": categories,
        "needs_weather_agent": "weather" in categories,
        "needs_places_agent": any(c in categories for c in ["places", "food", "adventure", "budget"]),
        "needs_itinerary_agent": "itinerary" in categories
    }
    return json.dumps(result)


@tool
def extract_keywords(query: str) -> str:
    """
    Extract key travel parameters from a user query.
    Extracts: destination, duration, budget, interests, travel_dates, group_type.

    Args:
        query: The user's travel query text
    """
    query_lower = query.lower()

    # Known Indian destinations to detect
    destinations = [
        "goa", "manali", "jaipur", "kerala", "udaipur", "delhi", "mumbai",
        "rishikesh", "varanasi", "gokarna", "ladakh", "hampi", "ooty",
        "mysore", "coorg", "andaman", "meghalaya", "shimla", "agra",
        "darjeeling", "amritsar", "jaisalmer", "pondicherry", "kasol",
        "munnar", "alleppey", "pushkar", "ranthambore", "nainital",
        "mussoorie", "gangtok", "shillong", "kodaikanal", "wayanad"
    ]

    # Detect destination
    found_destinations = [d for d in destinations if d in query_lower]

    # Detect duration
    duration = None
    duration_match = re.search(r"(\d+)\s*(day|days|night|nights|week|weeks)", query_lower)
    if duration_match:
        num = int(duration_match.group(1))
        unit = duration_match.group(2)
        if "week" in unit:
            duration = f"{num * 7} days"
        else:
            duration = f"{num} days"

    # Detect budget
    budget = None
    budget_match = re.search(r"(?:rs|budget|spend)\s*(\d+)", query_lower)
    if budget_match:
        budget = f"Rs {budget_match.group(1)}"
    elif "budget" in query_lower or "cheap" in query_lower:
        budget = "budget-friendly"
    elif "luxury" in query_lower:
        budget = "luxury"

    # Detect interests
    interest_map = {
        "beach": "beaches", "food": "food", "adventure": "adventure",
        "trek": "trekking", "history": "heritage", "heritage": "heritage",
        "temple": "spiritual", "spiritual": "spiritual", "yoga": "yoga",
        "nightlife": "nightlife", "shopping": "shopping", "nature": "nature",
        "wildlife": "wildlife", "photography": "photography"
    }
    interests = list(set(
        interest_map[k] for k in interest_map if k in query_lower
    ))

    # Detect group type
    group_type = "not specified"
    if any(w in query_lower for w in ["solo", "alone", "myself"]):
        group_type = "solo"
    elif any(w in query_lower for w in ["couple", "honeymoon", "partner", "romantic"]):
        group_type = "couple"
    elif any(w in query_lower for w in ["family", "kids", "children", "parents"]):
        group_type = "family"
    elif any(w in query_lower for w in ["friends", "group", "gang", "squad"]):
        group_type = "friends group"

    result = {
        "destinations": found_destinations if found_destinations else ["not specified"],
        "duration": duration if duration else "not specified",
        "budget": budget if budget else "not specified",
        "interests": interests if interests else ["general sightseeing"],
        "group_type": group_type
    }
    return json.dumps(result)


@tool
def check_alerts(destination: str) -> str:
    """
    Check for active travel alerts (road closures, weather warnings, service
    suspensions) for a specific destination. Reads from alerts.json database.

    Args:
        destination: Name of the destination to check alerts for
    """
    if not os.path.exists(ALERTS_PATH):
        return json.dumps({"destination": destination, "alerts": [], "message": "No alerts database found."})

    with open(ALERTS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Filter alerts by destination (case-insensitive)
    dest_lower = destination.lower().strip()
    matching_alerts = [
        alert for alert in data.get("alerts", [])
        if alert["destination"].lower() == dest_lower
    ]

    if matching_alerts:
        # Return simplified alert info
        simplified = []
        for alert in matching_alerts:
            simplified.append({
                "id": alert["id"],
                "type": alert["type"],
                "severity": alert["severity"],
                "title": alert["title"],
                "description": alert["description"],
                "affected_routes": alert["affected_routes"],
                "alternatives": alert["alternatives"]
            })
        return json.dumps({
            "destination": destination,
            "alert_count": len(simplified),
            "alerts": simplified
        })
    else:
        return json.dumps({
            "destination": destination,
            "alert_count": 0,
            "alerts": [],
            "message": f"No active alerts for {destination}. Travel conditions appear normal."
        })


# ═══════════════════════════════════════════════════════════════
# AGENT-2 (WEATHER) TOOLS
# ═══════════════════════════════════════════════════════════════

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

# Best season data (same as MCP server for direct tool use)
BEST_SEASONS = {
    "goa": {"best_months": "November to February", "avoid": "June to September (monsoon)", "peak": "December-January"},
    "manali": {"best_months": "March to June and December to February", "avoid": "July-August (landslides)", "peak": "December-January (snow)"},
    "jaipur": {"best_months": "October to March", "avoid": "May to July (extreme heat)", "peak": "November-February"},
    "kerala": {"best_months": "September to March", "avoid": "June-August (heavy monsoon)", "peak": "December-January"},
    "udaipur": {"best_months": "September to March", "avoid": "May-June (heat)", "peak": "October-November"},
    "delhi": {"best_months": "October to March", "avoid": "May-June (heat) November (pollution)", "peak": "February-March"},
    "mumbai": {"best_months": "October to February", "avoid": "June-September (heavy rains)", "peak": "November-January"},
    "rishikesh": {"best_months": "September to June", "avoid": "July-August (monsoon)", "peak": "March-May and Oct-Nov"},
    "varanasi": {"best_months": "October to March", "avoid": "May-June (heat)", "peak": "November-February"},
    "ladakh": {"best_months": "June to September", "avoid": "October to May (roads closed)", "peak": "July-August"},
    "shimla": {"best_months": "March to June and October to December", "avoid": "July-August (landslides)", "peak": "December-January"},
    "darjeeling": {"best_months": "October to May", "avoid": "June-September (monsoon)", "peak": "October-November"},
    "andaman": {"best_months": "November to May", "avoid": "June-September (rough seas)", "peak": "January-March"},
    "meghalaya": {"best_months": "October to May", "avoid": "June-September (extreme rain)", "peak": "November-March"},
    "ooty": {"best_months": "Year round", "avoid": "Heavy monsoon weekends", "peak": "April-June"},
    "mysore": {"best_months": "October to March", "avoid": "April-May (hot)", "peak": "October (Dussehra)"},
    "coorg": {"best_months": "October to March", "avoid": "July-August (leeches rain)", "peak": "December-January"},
    "gokarna": {"best_months": "October to March", "avoid": "June-September (rough seas)", "peak": "November-February"},
    "hampi": {"best_months": "October to February", "avoid": "March-May (extreme heat)", "peak": "November-January"},
    "jaisalmer": {"best_months": "October to March", "avoid": "May-July (50C heat)", "peak": "November-February"},
    "amritsar": {"best_months": "October to March", "avoid": "May-June (heat)", "peak": "November-February"},
    "agra": {"best_months": "October to March", "avoid": "May-June (extreme heat)", "peak": "November-February"},
    "pondicherry": {"best_months": "October to March", "avoid": "June-September (cyclone risk)", "peak": "December-February"},
}


def _decode_weather_code(code):
    """Convert WMO weather code to description."""
    codes = {
        0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
        45: "Foggy", 48: "Rime fog", 51: "Light drizzle", 53: "Moderate drizzle",
        55: "Dense drizzle", 61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
        71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
        80: "Light rain showers", 81: "Moderate rain showers", 82: "Heavy rain showers",
        95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Heavy thunderstorm"
    }
    return codes.get(code, f"Unknown (code {code})")


@tool
def get_current_weather(city: str) -> str:
    """
    Get real-time current weather for a city using Open-Meteo API.
    Returns temperature, humidity, wind speed, and weather condition.
    No API key required.

    Args:
        city: Name of the city to check weather for
    """
    try:
        # Geocode
        geo_resp = requests.get(GEOCODE_URL, params={"name": city, "count": 5, "language": "en"}, timeout=10, verify=False)
        geo_data = geo_resp.json()

        if "results" not in geo_data or not geo_data["results"]:
            return json.dumps({"error": f"City '{city}' not found. Try a major city name."})

        # Prefer Indian cities
        indian_results = [r for r in geo_data["results"] if r.get("country_code") == "IN"]
        chosen = indian_results[0] if indian_results else geo_data["results"][0]

        lat = chosen["latitude"]
        lon = chosen["longitude"]
        name = chosen.get("name", city)

        # Weather
        weather_resp = requests.get(WEATHER_URL, params={
            "latitude": lat, "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
            "timezone": "Asia/Kolkata"
        }, timeout=10, verify=False)
        weather_data = weather_resp.json()
        current = weather_data["current"]

        result = {
            "city": name,
            "temperature_celsius": current["temperature_2m"],
            "humidity_percent": current["relative_humidity_2m"],
            "wind_speed_kmh": current["wind_speed_10m"],
            "condition": _decode_weather_code(current["weather_code"])
        }
        return json.dumps(result)

    except Exception as e:
        return json.dumps({"error": f"Weather fetch failed: {str(e)}"})


@tool
def get_best_travel_season(destination: str) -> str:
    """
    Get the best time/season to visit an Indian travel destination.
    Returns best months, months to avoid, and peak season information.

    Args:
        destination: Name of the Indian destination
    """
    dest_key = destination.lower().strip()

    if dest_key in BEST_SEASONS:
        result = {"destination": destination, **BEST_SEASONS[dest_key]}
    else:
        result = {
            "destination": destination,
            "best_months": "October to March (general India recommendation)",
            "avoid": "May-June (extreme heat in most places)",
            "peak": "December-January (holiday season)",
            "note": "Specific data not available. General advice provided."
        }
    return json.dumps(result)


@tool
def get_forecast(city: str, days: int = 3) -> str:
    """
    Get weather forecast for upcoming days to help plan activities.
    Returns daily max/min temperature, conditions, and rainfall.

    Args:
        city: Name of the city
        days: Number of forecast days (1-7, default 3)
    """
    days = max(1, min(7, days))

    try:
        geo_resp = requests.get(GEOCODE_URL, params={"name": city, "count": 5, "language": "en"}, timeout=10, verify=False)
        geo_data = geo_resp.json()

        if "results" not in geo_data or not geo_data["results"]:
            return json.dumps({"error": f"City '{city}' not found."})

        # Prefer Indian cities
        indian_results = [r for r in geo_data["results"] if r.get("country_code") == "IN"]
        chosen = indian_results[0] if indian_results else geo_data["results"][0]

        lat = chosen["latitude"]
        lon = chosen["longitude"]

        weather_resp = requests.get(WEATHER_URL, params={
            "latitude": lat, "longitude": lon,
            "daily": "temperature_2m_max,temperature_2m_min,weather_code,precipitation_sum",
            "timezone": "Asia/Kolkata",
            "forecast_days": days
        }, timeout=10, verify=False)
        daily = weather_resp.json()["daily"]

        forecast = []
        for i in range(len(daily["time"])):
            forecast.append({
                "date": daily["time"][i],
                "max_temp": daily["temperature_2m_max"][i],
                "min_temp": daily["temperature_2m_min"][i],
                "condition": _decode_weather_code(daily["weather_code"][i]),
                "rainfall_mm": daily["precipitation_sum"][i]
            })

        return json.dumps({"city": city, "forecast": forecast})

    except Exception as e:
        return json.dumps({"error": f"Forecast failed: {str(e)}"})


# ═══════════════════════════════════════════════════════════════
# AGENT-3 (PLACES) TOOL
# ═══════════════════════════════════════════════════════════════

@tool
def search_knowledge_base(query: str, destination: str = None) -> str:
    """
    Search the travel knowledge base for destination info, activities, food,
    stays, and practical tips using semantic similarity (RAG).
    Returns the most relevant articles from the knowledge base.

    Args:
        query: Natural language search query (e.g., 'best beaches in Goa')
        destination: Optional - filter results to a specific destination
    """
    from rag_setup import search_places
    results = search_places(query=query, destination=destination, n_results=5)

    if not results:
        return json.dumps({
            "status": "NO_DATA_FOUND",
            "message": (
                "STOP: The knowledge base has NO information about this query. "
                "You MUST respond with exactly: "
                "'No information found in our knowledge base for this destination/topic. "
                "Please try a different destination or topic.' "
                "Do NOT add any other information or use training knowledge."
            )
        })

    # Format for agent consumption
    formatted = []
    for r in results:
        formatted.append({
            "title": r["metadata"]["title"],
            "destination": r["metadata"]["destination"],
            "category": r["metadata"]["category"],
            "content": r["content"],
            "best_time": r["metadata"]["best_time"],
            "budget_per_day": f"Rs {r['metadata']['budget_per_day_inr']}",
            "relevance": r["relevance_score"]
        })

    return json.dumps({
        "query": query,
        "destination_filter": destination,
        "result_count": len(formatted),
        "results": formatted
    })
