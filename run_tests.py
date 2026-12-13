"""
Runs the 5 evaluation queries against the LangGraph research assistant and saves
the results (answer, tools called, number of steps, time) for the technical report.

Usage (from the project root, with the virtual environment active):
    python run_tests.py

Output:
    sample_outputs/results.md    - readable results for the report
    sample_outputs/results.json  - raw results
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from agent import build_graph  # noqa: E402  (loads .env via agent.py)

QUERIES = [
    ("Q1", "Wikipedia", "Explain vector databases in simple terms."),
    ("Q2", "arXiv", "Find recent arXiv papers about retrieval augmented generation."),
    ("Q3", "Crossref", "Find Crossref publication records about graph neural networks."),
    ("Q4", "Calculator", "Calculate (125 * 4) + 350 / 2."),
    ("Q5", "Multi-tool",
     "Give me a short research overview of vector databases, find a relevant paper, "
     "and explain two possible research gaps."),
]

OUT_DIR = "sample_outputs"


def text_of(content):
    """Message content can be a string or a list of parts; return plain text."""
    if isinstance(content, str):
        return content
    return " ".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)


def run_query(graph, question):
    start = time.time()
    result = graph.invoke({"messages": [("user", question)]}, config={"recursion_limit": 12})
    elapsed = time.time() - start

    trace, tools_called, llm_steps = [], [], 0
    for msg in result["messages"]:
        kind = msg.type
        if kind == "ai":
            llm_steps += 1
            for call in getattr(msg, "tool_calls", []) or []:
                tools_called.append(call["name"])
                trace.append(f"LLM -> tool call: {call['name']}({call['args']})")
        elif kind == "tool":
            trace.append(f"Tool result [{msg.name}]: {text_of(msg.content)[:300]}...")
    answer = text_of(result["messages"][-1].content)
    return {
        "answer": answer,
        "tools_called": tools_called,
        "llm_steps": llm_steps,
        "tool_steps": len(tools_called),
        "seconds": round(elapsed, 2),
        "trace": trace,
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    graph = build_graph()
    results = []
    for qid, expected_tool, question in QUERIES:
        print(f"\n=== {qid}: {question}")
        try:
            r = run_query(graph, question)
        except Exception as exc:  # keep going so one failure does not lose the others
            r = {"answer": f"ERROR: {exc}", "tools_called": [], "llm_steps": 0,
                 "tool_steps": 0, "seconds": 0, "trace": []}
        r.update({"id": qid, "expected_tool": expected_tool, "question": question})
        results.append(r)
        print("Tools called:", r["tools_called"] or "none")
        print(f"Time: {r['seconds']}s")
        print("Answer:\n", r["answer"])

    with open(os.path.join(OUT_DIR, "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    with open(os.path.join(OUT_DIR, "results.md"), "w", encoding="utf-8") as f:
        f.write("# Sample outputs\n\n")
        f.write("| Query | Expected | Tools actually called | LLM steps | Tool calls | Time (s) |\n")
        f.write("|---|---|---|---|---|---|\n")
        for r in results:
            f.write(f"| {r['id']} | {r['expected_tool']} | {', '.join(r['tools_called']) or 'none'} "
                    f"| {r['llm_steps']} | {r['tool_steps']} | {r['seconds']} |\n")
        for r in results:
            f.write(f"\n## {r['id']}: {r['question']}\n\n**Trace**\n\n")
            for line in r["trace"]:
                f.write(f"- {line}\n")
            f.write(f"\n**Final answer**\n\n{r['answer']}\n")
    print(f"\nSaved to {OUT_DIR}/results.md and results.json")


if __name__ == "__main__":
    main()
