# Adaptive Workflow Synthesizer (AWFS)

**Learn browser workflows from examples and automatically generate reusable agents.**

## What It Does

1. **Record**: Demonstrate a task (fill a form, scrape data, etc.)
2. **Normalize**: Extract patterns from your actions
3. **Synthesize**: LLM generalizes with variables and conditions
4. **Compile**: Generate production-ready Python agent code
5. **Run**: Execute the agent on new instances
6. **Analyze**: Automatically fix failures using LLM feedback

## Quick Start

```bash
# 1. Record a workflow
python main.py record --task_name="job_application" --url="https://example.com/apply"

# 2. Synthesize a generalized workflow
python main.py synthesize --task_name="job_application"

# 3. Compile to executable agent
python main.py compile

# 4. Run with variables
python main.py run --variables='{"name":"John","email":"john@example.com"}'

# 5. Auto-fix failures
python main.py analyze
```

## Commands

- `record` - Record a workflow demonstration
- `list` - List all recorded traces
- `normalize` - Normalize traces into common schema
- `synthesize` - Generate generalized workflow from traces
- `compile` - Compile workflow to executable agent
- `run` - Execute a generated agent
- `analyze` - Analyze failures and auto-fix
- `status` - Show configuration

Run `python main.py <command> --help` for details.

## Architecture

```
Record → Normalize → Synthesize → Compile → Run → Analyze
   ↑                                              │
   └──────────── Auto-Fix & Improve ─────────────┘
```

## Project Structure

```
awfs/
├── traces/         # Recorded workflow traces
├── workflow/       # Workflow synthesis & models
├── agents/         # Generated agents & runtime
│   ├── runtime.py  # Runtime support
│   ├── compiler.py # Workflow → Python compiler
│   ├── runner.py   # Agent executor
│   └── analyzer.py # Failure analyzer
├── workflows/      # Synthesized workflows (JSON)
└── logs/          # Execution logs & results
```

## Configuration

Create `.env` with:

```bash
LLM_API_KEY=your_openai_api_key
LLM_MODEL=gpt-4o-mini
BROWSER_TYPE=chromium
HEADLESS=true
```

## Example: Job Application

```bash
# Record 2 examples
python main.py record --task_name="job_app" --url="https://company1.com/careers"
python main.py record --task_name="job_app" --url="https://company2.com/careers"

# Synthesize & compile
python main.py synthesize --task_name="job_app"
python main.py compile

# Apply to new company
python main.py run --variables='{"name":"Alice","position":"Engineer"}'

# If it fails, auto-fix
python main.py analyze
```

## How It Works

1. **Record**: Capture browser interactions as traces
2. **Normalize**: Standardize actions across traces
3. **Synthesize**: LLM identifies patterns, variables, conditions
4. **Compile**: Generate Python agent with error handling
5. **Run**: Execute with runtime variables
6. **Analyze**: LLM analyzes failures, updates workflow, recompiles

Each failure makes the system smarter through automatic improvement.

## Built With

- [browser-use](https://github.com/browser-use/browser-use) - Browser automation
- OpenAI GPT-4o-mini - Workflow synthesis and failure analysis
- Python 3.11+ - Implementation language
- Pydantic - Data validation

---

**Made with ❤️ by developers who hate repetitive tasks**
