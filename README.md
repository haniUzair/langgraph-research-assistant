# AI Research Assistant Using LangGraph

## 1. Project overview
This project is a small research assistant that can retrieve topic summaries, find academic papers,
look up publication metadata and perform basic calculations. LangGraph controls the tool-calling loop.

## 2. Tools
1. **Wikipedia Search** — introductory topic background.
2. **arXiv Search** — recent research papers and abstracts.
3. **Crossref Search** — scholarly metadata and DOI links.
4. **Calculator** — safe arithmetic evaluation.

## 3. Architecture
```mermaid
flowchart TD
    A([START]) --> B[LLM Assistant]
    B --> C{Tool calls present?}
    C -- Yes --> D[ToolNode: 4 tools]
    D --> B
    C -- No --> E([END])
```

## 4. Setup
Use Python 3.10 or later.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env`, add your OpenAI API key, and load it into the environment.
For example, on macOS/Linux:
```bash
export OPENAI_API_KEY="your_api_key"
export OPENAI_MODEL="gpt-4o-mini"
```
On Windows PowerShell:
```powershell
$env:OPENAI_API_KEY="your_api_key"
$env:OPENAI_MODEL="gpt-4o-mini"
```

## 5. Run
```bash
python src/agent.py
```
Enter a question and type `exit` to stop. Internet access is required for Wikipedia, arXiv and Crossref.
An OpenAI API key is required for the language model.

## 6. Sample evaluation queries
Run these individually and save the actual outputs/screenshots for the report:
1. "Explain vector databases in simple terms." (Wikipedia/background retrieval)
2. "Find recent arXiv papers about retrieval augmented generation." (arXiv search)
3. "Find Crossref publication records about graph neural networks." (Crossref metadata)
4. "Calculate (125 * 4) + 350 / 2." (calculator)
5. "Give me a short research overview of vector databases, find a relevant paper, and explain two possible research gaps." (multi-step tool use)

**Note:** The five queries are test cases, not pre-recorded execution results. Run them with your API key to capture genuine outputs.

## 7. Repository structure
```text
langgraph_research_assistant/
├── src/
│   └── agent.py
├── docs/
│   ├── architecture.mmd
│   └── technical_report.docx
├── .env.example
├── .gitignore
├── README.md
└── requirements.txt
```

## 8. Limitations and improvements
The quality depends on the language model and the coverage of external indexes. Wikipedia is useful for
background but is not a substitute for peer-reviewed sources. Future work can add PDF retrieval,
a persistent conversation store, more scholarly databases, citation-style selection and automated
evaluation of answer relevance.
