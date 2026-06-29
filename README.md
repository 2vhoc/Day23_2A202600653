# Day 08 Lab — LangGraph Agentic Orchestration

Support-ticket agent xây bằng **LangGraph**: state management, conditional routing, retry loop, human-in-the-loop (HITL), persistence, metrics và report.

Lab này đã implement đầy đủ graph, nodes, routing, metrics và report. Chạy `make run-scenarios` để sinh `outputs/metrics.json` và `reports/lab_report.md`.

---

## Kiến trúc

```text
START → intake → classify → [route_after_classify]
  simple       → answer → finalize → END
  tool         → tool → evaluate → [route_after_evaluate]
                                    success → answer → finalize → END
                                    needs_retry → retry → [route_after_retry]
                                                          tool (loop) | dead_letter → finalize → END
  missing_info → clarify → finalize → END
  risky        → risky_action → approval → [route_after_approval]
                                            approved → tool → evaluate → answer → finalize → END
                                            rejected → clarify → finalize → END
  error        → retry → tool → evaluate → ... (retry loop)
```

| Node | Vai trò |
|---|---|
| `intake` | Chuẩn hóa query |
| `classify` | LLM structured output → chọn route |
| `tool` | Mock tool, simulate lỗi transient cho route `error` |
| `evaluate` | Kiểm tra kết quả tool → `success` / `needs_retry` |
| `answer` | LLM sinh câu trả lời dựa trên context |
| `clarify` | Hỏi lại khi thiếu thông tin |
| `risky_action` | Mô tả hành động cần approval |
| `approval` | Mock HITL (auto-approve) |
| `retry` | Tăng `attempt`, ghi lỗi |
| `dead_letter` | Escalate khi hết retry |
| `finalize` | Audit event cuối — mọi path đều đi qua đây |

**LLM bắt buộc:** `classify_node` (structured output), `answer_node` (grounded generation).

---

## Cấu trúc project

```text
src/langgraph_agent_lab/
  state.py        # AgentState, Scenario, initial_state
  nodes.py        # 11 node functions
  routing.py      # 4 conditional routing functions
  graph.py        # StateGraph wiring + compile
  llm.py          # LLM factory (tự load .env)
  persistence.py  # MemorySaver + SQLite checkpointer
  metrics.py      # Metrics schema, validation, summarize
  report.py       # Sinh lab_report.md
  cli.py          # run-scenarios, validate-metrics
data/sample/scenarios.jsonl   # 7 test scenarios
configs/lab.yaml              # lab config
outputs/metrics.json          # metrics output (generated)
reports/lab_report.md         # report output (generated)
tests/                        # unit + smoke tests
```

---

## Cài đặt & chạy

```bash
cd phase2-track3-day8-langgraph-agent

python -m venv .venv
source .venv/bin/activate

pip install -e '.[dev,openai,sqlite]'
# hoặc: pip install langchain-anthropic / langchain-google-genai

cp .env.example .env
# Sửa .env — xem mục LLM bên dưới

make test            # unit tests (smoke tests cần API key)
make run-scenarios   # chạy 7 scenarios → metrics + report
make grade-local     # validate metrics.json
```

---

## Cấu hình LLM (`.env`)

`llm.py` tự đọc file `.env` trong thư mục project. Chọn **một** provider:

```bash
# OpenAI
OPENAI_API_KEY=sk-...
LLM_MODEL=gpt-4o-mini

# Groq (OpenAI-compatible)
OPENAI_API_KEY=gsk_...
BASE_URL=https://api.groq.com/openai/v1/
LLM_MODEL=openai/gpt-oss-120b

# Gemini
GEMINI_API_KEY=AIza...
LLM_MODEL=gemini-2.5-flash

# Anthropic
ANTHROPIC_API_KEY=sk-ant-...
```

Nếu gặp `No LLM API key found`:
1. Kiểm tra `.env` có key chưa
2. Chạy từ đúng thư mục project
3. `unset OPENAI_API_KEY` nếu trước đó export key rỗng trong shell

---

## Scenarios

File `data/sample/scenarios.jsonl` — 7 kịch bản:

| ID | Route | Đặc biệt |
|---|---|---|
| S01_simple | `simple` | Câu hỏi chung |
| S02_tool | `tool` | Lookup order |
| S03_missing | `missing_info` | Query mơ hồ |
| S04_risky | `risky` | `requires_approval=true` |
| S05_error | `error` | Retry loop (max 3) |
| S06_delete | `risky` | `requires_approval=true` |
| S07_dead_letter | `error` | `max_attempts=1` → dead letter ngay |

**Quy tắc classify (priority):** `risky` > `tool` > `missing_info` > `error` > `simple`

> Không hard-code theo `scenario_id`. Route phải dựa trên LLM classification.

---

## Metrics & Report

### Metrics bắt buộc (`outputs/metrics.json`)

| Field | Mô tả |
|---|---|
| `success_rate` | Tỷ lệ scenario pass |
| `avg_nodes_visited` | Trung bình số node/event mỗi run |
| `total_retries` | Tổng lần vào node `retry` |
| `total_interrupts` | Tổng lần vào node `approval` |
| `total_state_validation_errors` | Lỗi validate state sau run |
| `avg_latency_ms` | Latency trung bình mỗi scenario |
| `resume_success` | Có state history từ checkpointer |

Mỗi scenario có: `nodes_visited`, `retry_count`, `interrupt_count`, `latency_ms`, `errors`, `state_validation_errors`.

### Report bắt buộc (`reports/lab_report.md`)

Tự sinh khi chạy `make run-scenarios`, gồm:
- Architecture diagram (Mermaid)
- State schema
- Test cases
- Metrics table
- Failure analysis
- Improvement plan

Điền **tên** ở section 1 trước khi nộp.

---

## Make commands

| Command | Mô tả |
|---|---|
| `make install` | Cài project + dev dependencies |
| `make test` | Chạy pytest |
| `make lint` | Ruff linter |
| `make typecheck` | Mypy |
| `make run-scenarios` | Chạy scenarios → `outputs/metrics.json` + `reports/lab_report.md` |
| `make grade-local` | Validate schema metrics |
| `make clean` | Xóa cache và output |

---

## Persistence

Mặc định dùng `MemorySaver`. SQLite:

```yaml
# configs/lab.yaml
checkpointer: sqlite
database_url: outputs/checkpoints.db
```

Mỗi scenario dùng `thread_id = thread-{scenario_id}`. CLI set `resume_success=true` khi `get_state_history()` trả về checkpoint.

---

## Tiêu chí chấm điểm

| Hạng mục | Điểm |
|---|---:|
| Architecture & state schema | 15 |
| Graph construction & wiring | 15 |
| LLM integration | 15 |
| Graph behavior | 20 |
| Persistence & recovery | 10 |
| Metrics & tests | 15 |
| Report & demo | 10 |

**Checkpoint:** code chạy được + `outputs/metrics.json` + `reports/lab_report.md`.

---

## Checklist nộp bài

- [x] Graph, nodes, routing implement xong
- [x] `classify_node` + `answer_node` dùng LLM thật
- [x] `make test` pass
- [x] `make run-scenarios` → metrics + report
- [x] `make grade-local` pass
- [ ] Điền tên trong `reports/lab_report.md`
- [ ] Demo: giải thích được 1 route + 1 failure mode

---

## Extensions đã có

- SQLite checkpointer (`persistence.py`)
- Mermaid diagram trong report
- State validation sau mỗi run
- Latency measurement per scenario
- Mock HITL (`approval_node`); bật `LANGGRAPH_INTERRUPT=true` cho real interrupt

**Có thể thêm:** Streamlit UI, LLM-as-judge trong `evaluate_node`, parallel fan-out với `Send()`, crash recovery demo.

---

## Troubleshooting

| Lỗi | Cách fix |
|---|---|
| `No LLM API key found` | Kiểm tra `.env`, chạy từ đúng thư mục |
| `NameError: route` trong classify | Dùng `response.route`, không phải `route` |
| Graph treo | Thiếu edge tới `finalize → END` |
| Retry vô hạn | Check `attempt < max_attempts` trong `route_after_retry` |
| S07 fail | `max_attempts=1` → phải vào `dead_letter` sau 1 retry |
| Smoke tests skip | Cần API key trong `.env` khi chạy `test_graph_smoke.py` |
