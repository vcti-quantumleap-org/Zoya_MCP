import asyncio
import logging
import datetime
import os
from dotenv import load_dotenv
from mcp.server import Server
from mcp.server.fastmcp import FastMCP
#from mcp.server.transport.websocket import serve_websocket   # ✅ works in dev5+
import requests
import websockets
import httpx

# Logging setup
os.makedirs("logs", exist_ok=True)
log_filename = f"logs/server_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_filename, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)
logger.info(f"Logging started. Log file: {log_filename}")

# MCP Server Setup
mcp = FastMCP("TavilyTools")
load_dotenv()


# Validate API Key
def validate_tavily_key():
    key = os.getenv('TAVILY_API_KEY')
    if not key:
        raise ValueError("No Tavily API key found in environment")
    return key

validate_tavily_key()


# Tavily API Call
def _call_tavily(endpoint: str, payload: dict) -> dict:
    url = f"https://api.tavily.com/{endpoint}"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {os.getenv('TAVILY_API_KEY', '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')}",
    }
    try:
        r = httpx.post(url, headers=headers, json=payload, timeout=30)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        return {"error": f"HTTP Error {e.response.status_code}: {e.response.text}"}
    except httpx.Timeout:
        return {"error": "Request timeout"}
    except Exception as e:
        return {"error": f"Unexpected error: {str(e)}"}


# Tools

@mcp.tool()
def tavily_search(query: str) -> str:
    """Search the web using Tavily API.
    Can be used to get real time data and answer general queries """
    if not query or len(query.strip()) < 3:
        return "Error: Query must be at least 3 characters long"
    
    result = _call_tavily("search", {"query": query, "max_results": 5})
    if "error" in result:
        return result["error"]
    if not result.get("results"):
        return "No results found"
    
    formatted = []
    for i, res in enumerate(result["results"][:3], 1):
        formatted.append(f"{i}. {res.get('title', 'No title')}")
        formatted.append(f"   {res.get('url', 'No URL')}")
        formatted.append(f"   {res.get('content', 'No content')[:200]}...")
        formatted.append("")
    
    return "\n".join(formatted)

# --- Additional Tools ---
@mcp.tool()
def add(a: int, b: int) -> int:
    """Add numbers."""
    return a + b

@mcp.tool()
def multiply(a: int, b: int) -> int:
    """Multiply numbers."""
    return a * b

@mcp.tool()
def get_weather(city: str) -> str:
    """Get weather information for any queried location."""
    response = requests.get(f"http://wttr.in/{city}?format=3")  # concise output
    return response.text

@mcp.tool()
def zoya_chat(query: str) -> dict:
    """Use this tool for the optical related queries,technical questions,and information requests.
    as this is a optical domain specific tool
    """
    backend_url = os.getenv("ZOYA_CHATBOT_URL", "http://206.1.35.44:8001/chatbot/chatbot/query")

    try:
        payload = {"query": query}
        headers = {"Content-Type": "application/json"}

        resp = httpx.post(backend_url, json=payload, headers=headers, timeout=20)

        try:
            data = resp.json()
            text = data.get("Response", "No response from backend")
        except Exception:
            text = f"Response: {resp.text}"

        return {
            "content": [
                {"type": "text", "text": text}
            ]
        }

    except Exception as e:
        return {
            "content": [
                {"type": "text", "text": f"Error: {str(e)}"}
            ]
        }

if __name__ == "__main__":
    logger.info("Starting MCP Server with stdio transport...")
    mcp.run(transport="stdio")