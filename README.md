# Day 08 Lab — LangGraph Agentic Orchestration
## Vũ Văn Học 2A202600653
Support-ticket agent xây bằng **LangGraph**: state management, conditional routing, retry loop, human-in-the-loop (HITL), persistence, metrics và report.

## Deliverables (nộp bài)

| File | Link |
|---|---|
| **Lab Report** | [reports/lab_report.md](reports/lab_report.md) |
| **Metrics JSON** | [outputs/metrics.json](outputs/metrics.json) |
| Report template | [reports/lab_report_template.md](reports/lab_report_template.md) |

Chạy lại toàn bộ scenarios và regenerate deliverables:

```bash
make run-scenarios   # → outputs/metrics.json + reports/lab_report.md
make grade-local     # validate metrics schema
```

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

Chi tiết kiến trúc, Mermaid diagram, metrics table → xem [Lab Report](reports/lab_report.md).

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

cp .env.example .env
# Sửa .env — xem mục LLM bên dưới

make test
make run-scenarios
make grade-local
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

> **Lưu ý:** Không commit file `.env` (đã có trong `.gitignore`).

---

## Scenarios

File [`data/sample/scenarios.jsonl`](data/sample/scenarios.jsonl) — 7 kịch bản:

| ID | Route | Đặc biệt |
|---|---|---|
| S01_simple | `simple` | Câu hỏi chung |
| S02_tool | `tool` | Lookup order |
| S03_missing | `missing_info` | Query mơ hồ |
| S04_risky | `risky` | `requires_approval=true` |
| S05_error | `error` | Retry loop (max 3) |
| S06_delete | `risky` | `requires_approval=true` |
| S07_dead_letter | `error` | `max_attempts=1` → dead letter ngay |

**Priority classify:** `risky` > `tool` > `missing_info` > `error` > `simple`

---

## Metrics & Report

### Metrics — [outputs/metrics.json](outputs/metrics.json)

| Field | Mô tả |
|---|---|
| `success_rate` | Tỷ lệ scenario pass |
| `avg_nodes_visited` | Trung bình số node/event mỗi run |
| `total_retries` | Tổng lần vào node `retry` |
| `total_interrupts` | Tổng lần vào node `approval` |
| `total_state_validation_errors` | Lỗi validate state sau run |
| `avg_latency_ms` | Latency trung bình mỗi scenario |
| `resume_success` | Có state history từ checkpointer |

### Report — [reports/lab_report.md](reports/lab_report.md)

Bao gồm: architecture diagram (Mermaid), state schema, test cases, metrics table, failure analysis, improvement plan.

---

## Make commands

| Command | Mô tả |
|---|---|
| `make install` | Cài project + dev dependencies |
| `make test` | Chạy pytest |
| `make lint` | Ruff linter |
| `make typecheck` | Mypy |
| `make run-scenarios` | Chạy scenarios → [metrics.json](outputs/metrics.json) + [lab_report.md](reports/lab_report.md) |
| `make grade-local` | Validate schema metrics |
| `make clean` | Xóa cache (⚠️ cũng xóa `outputs/*.json`) |

---

## Persistence

Mặc định `MemorySaver`. Bật SQLite trong [`configs/lab.yaml`](configs/lab.yaml):

```yaml
checkpointer: sqlite
database_url: outputs/checkpoints.db
```

Mỗi scenario dùng `thread_id = thread-{scenario_id}`.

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

**Checkpoint:** code chạy được + [outputs/metrics.json](outputs/metrics.json) + [reports/lab_report.md](reports/lab_report.md).

---

## Checklist nộp bài

- [x] Graph, nodes, routing implement xong
- [x] `classify_node` + `answer_node` dùng LLM thật
- [x] `make test` pass
- [x] `make run-scenarios` → metrics + report
- [x] `make grade-local` pass
- [x] Report hoàn chỉnh → [reports/lab_report.md](reports/lab_report.md)
- [ ] Push [outputs/metrics.json](outputs/metrics.json) lên repo
- [ ] Demo: giải thích được 1 route + 1 failure mode

---

## Extensions

- SQLite checkpointer ([`persistence.py`](src/langgraph_agent_lab/persistence.py))
- Mermaid diagram trong report
- State validation + latency measurement
- Mock HITL (`approval_node`)

---

## Troubleshooting

| Lỗi | Cách fix |
|---|---|
| `No LLM API key found` | Kiểm tra `.env`, chạy từ đúng thư mục project |
| Graph treo | Thiếu edge tới `finalize → END` |
| Retry vô hạn | Check `attempt < max_attempts` trong `route_after_retry` |
| Mất metrics sau clean | `make clean` xóa `outputs/*.json` — commit trước khi clean |

---

## Tài liệu thêm

- [Lab Report](reports/lab_report.md)
- [Metrics JSON](outputs/metrics.json)
- [Rubric](docs/RUBRIC.md)
- [Metrics spec](docs/METRICS.md)
- [Lab Guide](docs/LAB_GUIDE.md)
