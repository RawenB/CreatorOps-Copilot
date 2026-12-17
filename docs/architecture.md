# Architecture

```
 data/sources.csv -> download -> parse -> chunk by section -> metadata + version -> embed
                                                                  |
                        Qdrant (vectors) + SQLite registry (chunks, versions) + analytics SQLite
                                                                  |
 Streamlit chat (app.py) -> LangGraph agent -> tools -> answer with citations
 MCP client              -> MCP server      -> same tools
```

## The agent (`src/creatorops/agent/graph.py`)

1. **rewrite**: a follow-up ("and C005?") becomes a complete question, using the last exchange
2. **router**: policy, contract, sql, hybrid or out_of_scope; each route only gets the tools it needs
3. **agent <-> tools**: the LLM calls tools, every result gets a number `[n]` (max 6 LLM calls)
4. **finalize**: citations that point to nothing are removed; no evidence means "I don't know"
5. **refuse**: off-topic questions, and requests to do something (the chatbot is read-only)

| Tool | What it does |
|---|---|
| `search_policies` | search rules, laws and agency procedures; `as_of` = the rules valid at a date |
| `compare_policy_versions` | what changed between the two latest versions of a policy |
| `find_clause` | find a type of clause in the contracts |
| `run_sql` | one read-only SELECT on the analytics database |
| `check_post_compliance` | check a caption (#ad, paid label, prohibited products), with the rules it comes from |

The MCP server exposes the same tools, plus `explain_schema` (the chatbot has the schema in its prompt).

## Login (`src/creatorops/auth.py`)

The chat is only shown after a login. `make user` creates an account. Only a salted scrypt hash of the password is
saved, in `data/users.json`, which is not committed. All users have the same access: there are no roles. The login
protects the web page only, the MCP server runs on the computer of the person who starts it.

## Document management

- **Chunks** follow headings and numbered clauses (max 1200 characters). Metadata: document, type, platform,
  section, version, snapshot date, validity dates, source URL, position in the text.
- **Updates**: `make data` can be run again. A document whose text changed (SHA-256) becomes a new version and the old
  one gets an end date, so it can still be found with `as_of`.
- **Search**: BM25 + embeddings (`bge-base-en-v1.5`), merged with Reciprocal Rank Fusion, then
  `bge-reranker-v2-m3`.

## Main choices

- **Local LLM** (`qwen3:8b`, Ollama): free and private, but slower and weaker than a big model.
- **SQL safety**: a single SELECT, read-only connection, table allowlist checked by SQLite, 5 s timeout, 200 rows.
- **The ids of creators, platforms and brands are in the prompt**: without them the model compared an id with a
  name, got 0 rows and no error, and answered "0".
- **The caption check is plain rules, not the LLM**: same caption, same verdict, and each rule has its source.
