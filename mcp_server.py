"""
MCP Server - Weather Tools
===========================
Exposes 3 tools via MCP (Model Context Protocol) using stdio transport:
  1. get_weather(city) - Current weather from Open-Meteo API
  2. get_best_season(destination) - Best travel season lookup
  3. get_weather_alerts(destination) - Weather-based travel alerts

Run standalone: python mcp_server.py
Used by: Weather Agent (Agent-2) via MCP client in CrewAI
"""

from mcp.server.fastmcp import FastMCP
import httpx
import ssl
import json

# Disable SSL verification for corporate proxy environments
ssl_context = ssl.create_default_context()
ssl_context.check_hostname = False
ssl_context.verify_mode = ssl.CERT_NONE

# Initialize MCP server
mcp = FastMCP("TravelWeatherServer")

# ─── Geocoding helper (Open-Meteo Geocoding API) ───
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

# Best season data for Indian destinations
BEST_SEASONS = {
    "goa": {"best_months": "November to February", "avoid": "June to September (monsoon)", "peak": "December-January (New Year rush)"},
    "manali": {"best_months": "March to June (summer) and December to February (snow)", "avoid": "July-August (landslides)", "peak": "December-January (snow seekers)"},
    "jaipur": {"best_months": "October to March", "avoid": "May to July (extreme heat 45C+)", "peak": "November-February (pleasant weather)"},
    "kerala": {"best_months": "September to March", "avoid": "June-August (heavy monsoon)", "peak": "December-January (backwaters best)"},
    "udaipur": {"best_months": "September to March", "avoid": "May-June (heat)", "peak": "October-November (post monsoon lakes full)"},
    "delhi": {"best_months": "October to March", "avoid": "May-June (heat) November (pollution)", "peak": "February-March (pleasant)"},
    "mumbai": {"best_months": "October to February", "avoid": "June-September (heavy rains flooding)", "peak": "November-January (dry and cool)"},
    "rishikesh": {"best_months": "September to June", "avoid": "July-August (monsoon rafting closed)", "peak": "March-May and October-November"},
    "varanasi": {"best_months": "October to March", "avoid": "May-June (heat) August (flooding)", "peak": "November-February (Ganga Aarti best)"},
    "ladakh": {"best_months": "June to September", "avoid": "October to May (roads closed)", "peak": "July-August (all roads open)"},
    "shimla": {"best_months": "March to June and October to December", "avoid": "July-August (landslides)", "peak": "December-January (snow)"},
    "darjeeling": {"best_months": "October to May", "avoid": "June-September (monsoon no views)", "peak": "October-November (clearest Kanchenjunga views)"},
    "andaman": {"best_months": "November to May", "avoid": "June-September (rough seas)", "peak": "January-March (best diving visibility)"},
    "meghalaya": {"best_months": "October to May", "avoid": "June-September (extreme rain)", "peak": "November-March (waterfalls flowing roads safe)"},
    "ooty": {"best_months": "Year round (always pleasant)", "avoid": "Heavy monsoon weekends", "peak": "April-June (summer escape)"},
    "mysore": {"best_months": "October to March", "avoid": "April-May (hot)", "peak": "October (Dussehra festival)"},
    "coorg": {"best_months": "October to March", "avoid": "July-August (leeches heavy rain)", "peak": "December-January (coffee season)"},
    "gokarna": {"best_months": "October to March", "avoid": "June-September (rough seas)", "peak": "November-February"},
    "hampi": {"best_months": "October to February", "avoid": "March-May (extreme heat)", "peak": "November-January (cool mornings)"},
    "jaisalmer": {"best_months": "October to March", "avoid": "May-July (50C heat)", "peak": "November-February (desert festival Feb)"},
    "amritsar": {"best_months": "October to March", "avoid": "May-June (heat)", "peak": "November-February (Golden Temple beautiful in winter)"},
    "agra": {"best_months": "October to March", "avoid": "May-June (extreme heat)", "peak": "November-February (Taj best in morning mist)"},
    "pondicherry": {"best_months": "October to March", "avoid": "June-September (cyclone risk)", "peak": "December-February (French Quarter best)"},
}


# Region/state to city mapping for geocoding
CITY_MAP = {
    "goa": "Panaji",
    "ladakh": "Leh",
    "andaman": "Port Blair",
    "kerala": "Kochi",
    "meghalaya": "Shillong",
    "rajasthan": "Jaipur",
    "sikkim": "Gangtok",
    "himachal": "Shimla",
}


@mcp.tool()
async def get_weather(city: str) -> str:
    """
    Get current weather for a city using Open-Meteo API (free, no key needed).
    Returns temperature, humidity, wind speed, and weather condition.
    """
    # Map regions/states to their main city
    lookup_city = CITY_MAP.get(city.lower().strip(), city)

    try:
        async with httpx.AsyncClient(verify=False) as client:
            # Step 1: Geocode the city (prefer Indian results)
            geo_response = await client.get(
                GEOCODE_URL,
                params={"name": lookup_city, "count": 5, "language": "en"}
            )
            geo_data = geo_response.json()

            if "results" not in geo_data or len(geo_data["results"]) == 0:
                return json.dumps({"error": f"City '{city}' not found. Try a major city name."})

            # Prefer Indian cities for travel planner
            indian_results = [r for r in geo_data["results"] if r.get("country_code") == "IN"]
            chosen = indian_results[0] if indian_results else geo_data["results"][0]

            lat = chosen["latitude"]
            lon = chosen["longitude"]
            location_name = chosen.get("name", city)

            # Step 2: Get weather
            weather_response = await client.get(
                WEATHER_URL,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
                    "timezone": "Asia/Kolkata"
                }
            )
            weather_data = weather_response.json()
            current = weather_data["current"]

            # Decode weather code to description
            weather_desc = _decode_weather_code(current["weather_code"])

            result = {
                "city": location_name,
                "temperature_celsius": current["temperature_2m"],
                "humidity_percent": current["relative_humidity_2m"],
                "wind_speed_kmh": current["wind_speed_10m"],
                "condition": weather_desc,
                "note": "Data from Open-Meteo API (real-time)"
            }
            return json.dumps(result)

    except Exception as e:
        return json.dumps({"error": f"Weather fetch failed: {str(e)}"})


@mcp.tool()
async def get_best_season(destination: str) -> str:
    """
    Get the best travel season for an Indian destination.
    Returns best months, months to avoid, and peak season info.
    """
    dest_key = destination.lower().strip()

    if dest_key in BEST_SEASONS:
        result = {
            "destination": destination,
            **BEST_SEASONS[dest_key]
        }
    else:
        result = {
            "destination": destination,
            "best_months": "October to March (general recommendation for most Indian destinations)",
            "avoid": "May-June (extreme heat in most places)",
            "peak": "December-January (holiday season)",
            "note": "Specific data not available for this destination. General India travel advice provided."
        }

    return json.dumps(result)


@mcp.tool()
async def get_weather_forecast(city: str, days: int = 3) -> str:
    """
    Get weather forecast for next few days (1-7 days).
    Helps travelers plan activities based on upcoming weather.
    """
    # Map regions/states to their main city
    lookup_city = CITY_MAP.get(city.lower().strip(), city)

    if days < 1:
        days = 1
    if days > 7:
        days = 7

    try:
        async with httpx.AsyncClient(verify=False) as client:
            # Geocode (prefer Indian cities)
            geo_response = await client.get(
                GEOCODE_URL,
                params={"name": lookup_city, "count": 5, "language": "en"}
            )
            geo_data = geo_response.json()

            if "results" not in geo_data or len(geo_data["results"]) == 0:
                return json.dumps({"error": f"City '{city}' not found."})

            indian_results = [r for r in geo_data["results"] if r.get("country_code") == "IN"]
            chosen = indian_results[0] if indian_results else geo_data["results"][0]
            lat = chosen["latitude"]
            lon = chosen["longitude"]

            # Get forecast
            weather_response = await client.get(
                WEATHER_URL,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "daily": "temperature_2m_max,temperature_2m_min,weather_code,precipitation_sum",
                    "timezone": "Asia/Kolkata",
                    "forecast_days": days
                }
            )
            weather_data = weather_response.json()
            daily = weather_data["daily"]

            forecast = []
            for i in range(len(daily["time"])):
                forecast.append({
                    "date": daily["time"][i],
                    "max_temp_celsius": daily["temperature_2m_max"][i],
                    "min_temp_celsius": daily["temperature_2m_min"][i],
                    "condition": _decode_weather_code(daily["weather_code"][i]),
                    "rainfall_mm": daily["precipitation_sum"][i]
                })

            result = {
                "city": city,
                "forecast_days": days,
                "forecast": forecast
            }
            return json.dumps(result)

    except Exception as e:
        return json.dumps({"error": f"Forecast fetch failed: {str(e)}"})


def _decode_weather_code(code: int) -> str:
    """Convert WMO weather code to human-readable description."""
    codes = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Foggy",
        48: "Depositing rime fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        61: "Slight rain",
        63: "Moderate rain",
        65: "Heavy rain",
        71: "Slight snow",
        73: "Moderate snow",
        75: "Heavy snow",
        80: "Slight rain showers",
        81: "Moderate rain showers",
        82: "Violent rain showers",
        95: "Thunderstorm",
        96: "Thunderstorm with slight hail",
        99: "Thunderstorm with heavy hail",
    }
    return codes.get(code, f"Unknown (code {code})")


# Run the MCP server (stdio transport)
if __name__ == "__main__":
    mcp.run(transport="stdio")
