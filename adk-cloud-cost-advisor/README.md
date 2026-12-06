# Cloud Cost Advisor: an ADK multi-agent demo (notebook version)

Demo for the **Agent Development Kit (ADK)** paper presentation (Grupo 16),
*Cloud Computing and Big Data Ecosystems Design*, UPM, 2026-27.

All the code is in **`cloud_cost_advisor_demo.ipynb`**. Run it top to bottom.

```
START → requirements_analyst → (vm_estimator ‖ serverless_estimator) → join_costs → solution_architect → END
```

## Quick start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
jupyter notebook cloud_cost_advisor_demo.ipynb
```

VS Code or Google Colab work too.

- **Sections 1–5** run without an API key. They write the agent package, test the tools and
  run the whole agent graph with a fake LLM.
- **Section 6** runs the real agents. When the first code cell asks, paste a free Gemini key from
  <https://aistudio.google.com/apikey>.

## Why the notebook writes a `cloud_cost_advisor/` folder

`adk web`, `adk run` and `adk deploy` can only load an agent from a package folder. Sections 2–3 use
`%%writefile` to generate `cloud_cost_advisor/tools.py`, `agent.py` and, if you give a key, `.env`.
Edit the code **in the notebook** and re-run those cells. Don't edit the generated files.

## For the presentation

After running the notebook once, open a terminal in this folder:

```bash
adk web
```

Open <http://localhost:8000> and pick **cloud_cost_advisor**. Section 7 of the notebook lists what to show.

> Prices in the tools are **illustrative**, not real tariffs. Keep `.env` (your API key) out of Git.
