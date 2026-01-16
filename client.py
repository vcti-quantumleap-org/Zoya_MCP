import asyncio
import os
import logging
import datetime
from langchain_ollama import ChatOllama
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.prebuilt import create_react_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_core.callbacks import AsyncCallbackHandler
 
# =========================
# Logging Configuration
# =========================
os.makedirs("logs", exist_ok=True)
log_filename = f"logs/agent_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
 
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(log_filename, encoding="utf-8"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)
logger.info(f"LangGraph Agent started. Log file: {log_filename}")
 
 
# =========================
# Callback Handler
# =========================
class ToolLogger(AsyncCallbackHandler):
    """Tracks which tool is selected and logs tool activity."""
    def __init__(self):
        super().__init__()
        self.last_tool = None
 
    async def on_tool_start(self, serialized, input_str, **kwargs):
        self.last_tool = serialized.get("name", "Unknown Tool")
        logger.info(f" Tool selected: {self.last_tool}")
        logger.info(f"Input: {input_str}")
 
    async def on_tool_end(self, output, **kwargs):
        logger.info(f" Tool finished. Output preview: {str(output)[:200]}...\n")
 
 
# =========================
# LangGraph Agent
# =========================
class LangGraphAgent:
    def __init__(self, model="gemini-2.5-flash", temperature=0): #"gemini-2.0-flash"
        """Initialize the LangGraph Agent with the chosen model."""
        if not os.environ.get("GOOGLE_API_KEY"):
            os.environ["GOOGLE_API_KEY"] = "AIzaSyCrPs-ScuzH6ilZInpPVm7OFca5tUipDkg"
 
        # Use Gemini model (default)
        self.llm = ChatGoogleGenerativeAI(model=model, temperature=temperature)
 
        # (Optional) Uncomment below to use Ollama model instead
        #self.llm = ChatOllama(model="qwen2.5:7b", temperature=0)
 
        self.agent = None
        self.client = None
        self.tool_logger = ToolLogger()
 
    async def build(self):
        """Build the LangGraph agent with MCP tools."""
        logger.info(" Building LangGraph Agent with MCP tools...")
 
        # Connect to MCP server
        self.client = MultiServerMCPClient({
            "tavily_tools": {
                "command": "python",
                "args": ["MCP/server.py"],
                "transport": "stdio",
            }
        })
 
        mcp_tools = await self.client.get_tools()
        self.agent = create_react_agent(self.llm, mcp_tools)
 
        logger.info(" Agent built successfully with all MCP tools.")
        return self.agent
 
    async def ask(self, query: str) -> dict:
        """Ask a query and get both selected tool and response."""
        if not self.agent:
            raise RuntimeError("Agent not built yet. Call build() first.")
 
        logger.info(f" Received query: '{query}'")
 
        result = await self.agent.ainvoke(
            {"messages": [("user", query)]},
            config={"callbacks": [self.tool_logger]}
        )
 
        response = result["messages"][-1].content
        selected_tool = self.tool_logger.last_tool or "No tool selected"
 
        logger.info(f"Response generated successfully using tool: {selected_tool}")
        return {"tool": selected_tool, "response": response}
 
    async def close(self):
        """Close the MCP client gracefully."""
        logger.info(" Closing LangGraph Agent...")
        if self.client and hasattr(self.client, "aclose"):
            await self.client.aclose()
        logger.info(" Agent closed successfully.")
 
 
# =========================
# Runtime Function
# =========================
async def run_agent():
    """Run the agent interactively and show selected tool + response."""
    print("\n LangGraph Agent Interface")
    print("Type your query below (or type 'exit' to quit).")
 
    agent = LangGraphAgent()
    await agent.build()
 
    try:
        while True:
            query = input("\n Enter your query: ").strip()
            if not query or query.lower() == "exit":
                print("\n Exiting LangGraph Agent. Goodbye!")
                break
 
            print("\nThinking...\n")
            result = await agent.ask(query)
 
            print(f" Tool Used: {result['tool']}")
            print(f" Response:\n{result['response']}\n")
 
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
    finally:
        await agent.close()
 
 
# =========================
# Main Entry
# =========================
if __name__ == "__main__":
    asyncio.run(run_agent())