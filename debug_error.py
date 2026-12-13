"""
Prints the real error text Google/OpenAI sends back on a 400 error.
Run from the project root:  python debug_error.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from agent import build_graph  # noqa: E402

print("Model:", os.getenv("OPENAI_MODEL"))
print("Base URL:", os.getenv("OPENAI_BASE_URL"))

try:
    result = build_graph().invoke({"messages": [("user", "Calculate 2+2")]},
                                  config={"recursion_limit": 12})
    print("\nSUCCESS:", result["messages"][-1].content)
except Exception as exc:
    err = exc
    text = None
    while err is not None and text is None:  # walk the exception chain
        resp = getattr(err, "response", None)
        if resp is not None:
            try:
                text = resp.text
            except Exception:
                text = None
        err = err.__cause__
    print("\nFAILED:", type(exc).__name__)
    print("SERVER SAYS:", text if text else repr(exc))
