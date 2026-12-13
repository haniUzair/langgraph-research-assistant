"""
AI Research Assistant using LangGraph.
Tools: Wikipedia, arXiv, Crossref and a safe calculator.
Requires OPENAI_API_KEY. External search tools require an internet connection.
"""
import ast
import operator
import os
import requests
import xml.etree.ElementTree as ET
from typing import Annotated, TypedDict
 
from dotenv import load_dotenv
 
from langchain_core.messages import SystemMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
 
 
class GeminiCompatChat(ChatOpenAI):
    """ChatOpenAI that also works with Gemini 3 models through Google's OpenAI-compatible API.
 
    Gemini 3 requires a 'thought_signature' on every tool call that is sent back to it.
    LangChain does not keep that field, so a placeholder value is added to outgoing
    tool calls. It is only applied when the base URL points to Google.
    """
 
    def _get_request_payload(self, *args, **kwargs):
        payload = super()._get_request_payload(*args, **kwargs)
        if "googleapis.com" in (os.getenv("OPENAI_BASE_URL") or ""):
            for message in payload.get("messages", []):
                for tool_call in message.get("tool_calls") or []:
                    tool_call.setdefault(
                        "extra_content",
                        {"google": {"thought_signature": "skip_thought_signature_validator"}},
                    )
        return payload
from langgraph.graph import START, END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
 
load_dotenv()  # read OPENAI_API_KEY etc. from the .env file
 
HEADERS = {"User-Agent": "LangGraphResearchAssistant/1.0 (student project)"}
 
 
@tool
def wikipedia_search(topic: str) -> str:
    """Find a short introductory summary of a topic from Wikipedia."""
    url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + requests.utils.quote(topic)
    response = requests.get(url, headers=HEADERS, timeout=15)
    if response.status_code == 404:
        return f"No Wikipedia page found for: {topic}"
    response.raise_for_status()
    data = response.json()
    return (
        f"Title: {data.get('title', topic)}\n"
        f"Summary: {data.get('extract', 'No summary available.')}\n"
        f"Source: {data.get('content_urls', {}).get('desktop', {}).get('page', url)}"
    )
 
 
@tool
def arxiv_search(query: str) -> str:
    """Search arXiv for recent academic papers matching a research query."""
    url = "https://export.arxiv.org/api/query"
    response = requests.get(
        url,
        params={"search_query": f"all:{query}", "start": 0, "max_results": 5,
                "sortBy": "submittedDate", "sortOrder": "descending"},
        headers=HEADERS, timeout=25
    )
    response.raise_for_status()
    root = ET.fromstring(response.text)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    papers = []
    for entry in root.findall("a:entry", ns):
        title = " ".join((entry.findtext("a:title", default="", namespaces=ns)).split())
        summary = " ".join((entry.findtext("a:summary", default="", namespaces=ns)).split())
        link = entry.find("a:id", ns)
        published = entry.findtext("a:published", default="", namespaces=ns)[:10]
        papers.append(f"- {title} ({published})\n  {summary[:650]}\n  {link.text if link is not None else ''}")
    return "\n".join(papers) if papers else f"No arXiv papers found for: {query}"
 
 
@tool
def crossref_search(query: str) -> str:
    """Find scholarly publication metadata and DOI links using Crossref."""
    response = requests.get(
        "https://api.crossref.org/works",
        params={"query.bibliographic": query, "rows": 5, "select": "title,author,published,DOI,URL,container-title"},
        headers=HEADERS, timeout=20
    )
    response.raise_for_status()
    items = response.json().get("message", {}).get("items", [])
    results = []
    for item in items:
        title = (item.get("title") or ["Untitled"])[0]
        authors = item.get("author") or []
        author_text = ", ".join(
            " ".join(filter(None, [a.get("given"), a.get("family")])) for a in authors[:3]
        ) or "Author not listed"
        year_parts = item.get("published", {}).get("date-parts", [[None]])[0]
        year = year_parts[0] if year_parts else "Year not listed"
        journal = (item.get("container-title") or [""])[0]
        doi = item.get("DOI", "")
        results.append(f"- {title}. {author_text}. {journal} ({year}). DOI: https://doi.org/{doi}" if doi
                       else f"- {title}. {author_text}. {journal} ({year}).")
    return "\n".join(results) if results else f"No Crossref records found for: {query}"
 
 
_ALLOWED_BINOPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
}
_ALLOWED_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
 
 
def _safe_eval(node):
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
        return _ALLOWED_BINOPS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARY:
        return _ALLOWED_UNARY[type(node.op)](_safe_eval(node.operand))
    raise ValueError("Only basic arithmetic expressions are allowed.")
 
 
@tool
def calculate(expression: str) -> str:
    """Calculate a basic arithmetic expression. Supports +, -, *, /, //, %, and powers."""
    try:
        tree = ast.parse(expression, mode="eval")
        result = _safe_eval(tree)
        return f"{expression} = {result}"
    except Exception as exc:
        return f"Could not calculate expression: {exc}"
 
 
TOOLS = [wikipedia_search, arxiv_search, crossref_search, calculate]
 
 
class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
 
 
SYSTEM_PROMPT = """You are a careful academic research assistant.
Use the available tools when they can improve the answer. For literature questions,
search scholarly sources and distinguish paper metadata from your own explanation.
Do not invent authors, publication years, DOIs, or findings. Mention when a source
could not be verified. Summarize in clear, concise student-friendly language.
Use calculations only through the calculator tool when arithmetic is needed."""
 
 
def build_graph():
    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError("Set OPENAI_API_KEY before running the agent.")
    model = GeminiCompatChat(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        base_url=os.getenv("OPENAI_BASE_URL") or None,
        temperature=0,
    )
    model_with_tools = model.bind_tools(TOOLS)
 
    def assistant(state: AgentState):
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
        return {"messages": [model_with_tools.invoke(messages)]}
 
    builder = StateGraph(AgentState)
    builder.add_node("assistant", assistant)
    builder.add_node("tools", ToolNode(TOOLS))
    builder.add_edge(START, "assistant")
    builder.add_conditional_edges("assistant", tools_condition)
    builder.add_edge("tools", "assistant")
    return builder.compile()
 
 
def ask(question: str) -> str:
    graph = build_graph()
    result = graph.invoke({"messages": [("user", question)]}, config={"recursion_limit": 12})
    return result["messages"][-1].content
 
 
if __name__ == "__main__":
    print("AI Research Assistant (type 'exit' to stop)")
    while True:
        question = input("\nYou: ").strip()
        if question.lower() in {"exit", "quit"}:
            break
        if question:
            try:
                print("\nAssistant:", ask(question))
            except Exception as error:
                print(f"\nError: {error}")
 