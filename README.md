# CreatorOps Copilot

A chatbot for social media agencies. I work as a social media manager, and the same questions come back every day:
is this allowed on TikTok, what does this contract say, which creator performs best? The chatbot answers them
and shows its sources. It says so when it doesn't know.

The policies and laws are real public documents. The creators, brands, numbers and influencer contracts are
simulated ([data card](docs/data_card.md)).

| Course requirement | Where |
|---|---|
| RAG, metadata, citations | `src/creatorops/ingestion`, `indexing`, `retrieval`, `agent/citations.py` |
| Tool calling / MCP | `src/creatorops/tools`, `src/creatorops/mcp_server`, `examples/mcp_client_demo.py` |
| LangGraph | `src/creatorops/agent/graph.py` |
| Benchmark (retrieval and answers) | `eval/`, results in [docs/evaluation.md](docs/evaluation.md) |
| Web interface | `app.py` (Streamlit) |
| Fine-tuning (optional) | `finetuning/`, results in [docs/finetuning.md](docs/finetuning.md) |

## Run it

You need [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com/).

```bash
make install
ollama pull qwen3:8b
make data     # first time only: database, documents, search index
make user     # create your account for the login page
make run      # http://localhost:8501
```

Other commands: `make test`, `make eval` (about 40 minutes), and the MCP demo:

```bash
uv run python examples/mcp_client_demo.py
```

To use the tools in Claude Desktop, add this to `claude_desktop_config.json`:

```json
{"mcpServers": {"creatorops": {"command": "uv", "args": ["--directory", "/path/to/CreatorOps-Copilot",
  "run", "python", "-m", "creatorops.mcp_server.server"]}}}
```

How it works: [docs/architecture.md](docs/architecture.md). Project documents:
[specification](docs/CreatorOps_Copilot_Specification.pdf) and [technical report](docs/CreatorOps_Copilot_Technical_Report.pdf).
