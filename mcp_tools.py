"""
MCP Tools - CrewAI Tool Wrappers for MCP Server
=================================================
Connects to the MCP weather server (mcp_server.py) via stdio transport
and exposes its tools as CrewAI-compatible @tool functions.

Weather Agent uses these MCP-sourced tools for:
  1. get_weather_mcp(city) - Current weather
  2. get_best_season_mcp(destination) - Best travel season
  3. get_forecast_mcp(city, days) - Multi-day forecast
"""

import os
import sys
import json
import asyncio
import threading
from crewai.tools import tool

# MCP client imports
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MCP_SERVER_PATH = os.path.join(BASE_DIR, "mcp_server.py")

# Use the same Python executable (from venv)
PYTHON_EXE = sys.executable


async def _call_mcp_tool_async(tool_name: str, arguments: dict) -> str:
    """Connect to MCP server via stdio and call a tool."""
    server_params = StdioServerParameters(
        command=PYTHON_EXE,
        args=[MCP_SERVER_PATH],
    )
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments)
            # Extract text content from result
            if result.content and len(result.content) > 0:
                return result.content[0].text
            return json.dumps({"error": "Empty response from MCP server"})


def call_mcp_tool(tool_name: str, arguments: dict) -> str:
    """
    Synchronous wrapper to call an MCP tool.
    Uses a separate thread with an explicit ProactorEventLoop on Windows
    to support subprocess creation (SelectorEventLoop does not support
    subprocesses on Windows, which causes stdio_client to fail silently).
    """
    result = [None]
    error = [None]

    def _run():
        try:
            # Windows: threads default to SelectorEventLoop which does NOT
            # support subprocesses. Explicitly use ProactorEventLoop.
            if sys.platform == "win32":
                loop = asyncio.ProactorEventLoop()
            else:
                loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result[0] = loop.run_until_complete(
                    _call_mcp_tool_async(tool_name, arguments)
                )
            finally:
                loop.close()
                asyncio.set_event_loop(None)
        except Exception as e:
            error[0] = e

    t = threading.Thread(target=_run)
    t.start()
    t.join(timeout=30)

    if error[0]:
        return json.dumps({"error": f"MCP call failed: {str(error[0])}"})
    if result[0] is None:
        return json.dumps({"error": "MCP call timed out after 30s"})
    return result[0]


# ═══════════════════════════════════════════════════════════════
# CREWAI TOOL WRAPPERS (call MCP server tools)
# ═══════════════════════════════════════════════════════════════

@tool
def get_weather_mcp(city: str) -> str:
    """
    Get real-time current weather for a city via MCP Weather Server.
    Returns temperature in Celsius, humidity, wind speed, and condition.
    Uses Open-Meteo API (free, no key needed).

    Args:
        city: Name of the city (e.g., 'Leh', 'Goa', 'Mumbai')
    """
    return call_mcp_tool("get_weather", {"city": city})


@tool
def get_best_season_mcp(destination: str) -> str:
    """
    Get the best travel season for an Indian destination via MCP Weather Server.
    Returns best months to visit, months to avoid, and peak season info.

    Args:
        destination: Indian destination name (e.g., 'Ladakh', 'Goa', 'Kerala')
    """
    return call_mcp_tool("get_best_season", {"destination": destination})


@tool
def get_forecast_mcp(city: str, days: int = 3) -> str:
    """
    Get weather forecast for upcoming days via MCP Weather Server.
    Returns daily max/min temperature, conditions, and rainfall prediction.

    Args:
        city: Name of the city (e.g., 'Jaipur', 'Manali')
        days: Number of forecast days (1-7, default 3)
    """
    return call_mcp_tool("get_weather_forecast", {"city": city, "days": days})


if __name__ == "__main__":
    # Test MCP tools
    print("Testing MCP Weather Tools...")
    print("\n1. get_weather_mcp('Leh'):")
    print(get_weather_mcp.run("Leh"))
    print("\n2. get_best_season_mcp('Ladakh'):")
    print(get_best_season_mcp.run("Ladakh"))
    print("\n3. get_forecast_mcp('Delhi'):")
    print(get_forecast_mcp.run("Delhi"))
