# Báo cáo cá nhân · Day26 Release gate — TranThanhLong-2A202603674

## 1. Thông tin

| Mục | Nội dung |
|---|---|
| Họ tên / MSSV | Trần Thành Long · `2A202603674` |
| Repository | https://github.com/Monstucture/K5-Track2-DAY26-TranThanhLong-2A202603674-LLMOps-AgentOps-Release-Observability |
| Dataset / Môi trường | `ds-262774abe3` (`n = 20`) · Windows / Python 3.11 |

---

## 2. CP1 — Trace agent ADK

1. **Example 1 (`say_hello` tool span):**
   ![cp1 example 1](../../submission/evidence/cp1-trace-example1.png)
2. **Example 2 (`hello-agent-request` · tags `google-adk`, `cookbook` · metadata `example=named-trace`):**
   ![cp1 example 2](../../submission/evidence/cp1-trace-named.png)
3. **Example 3 (`research-pipeline`: `researcher` → `writer` qua `output_key="research_notes"`):**
   ![cp1 example 3](../../submission/evidence/cp1-trace-pipeline.png)
4. **Example 4 (`adk-request` · score `user-feedback = 1`):**
   ![cp1 example 4](../../submission/evidence/cp1-trace-score.png)

- **Vì sao Example 2 cần `run_async()`:** `propagate_attributes(...)` gắn thuộc tính vào OpenTelemetry context của task/thread hiện tại. `runner.run()` chạy async loop trên một thread nền riêng nên mất OTel context; dùng `runner.run_async()` giữ nguyên context nên span nhận đủ tên, tags và metadata.

---

## 3. CP2 — Release unit và baseline

- **Digest v1:** `sha256:417e8368e80dc27a` (Langfuse version: `v1-417e8368`).
- **Digest gồm gì:** Chỉ băm `PINNED_FIELDS` (`model`, `params`, `prompt`, `tools`) sau khi chuẩn hóa JSON (`sort_keys=True`) vì chúng quyết định hành vi; bỏ qua `name`, `description`, `commit_message` vì chỉ là mô tả.
- **Baseline v1** ([`eval-v1-417e8368.json`](../../submission/reports/eval-v1-417e8368.json)): `score = 0.7500` (`category = 0.90`, **`priority = 0.60`**, `escalate = 0.75`) · `json_valid = 0.95` · `tool_error = 0.00` · `p95 = 1049.0 ms` · `cost = $0.000064`.

![cp2 langfuse filter v1](../../submission/evidence/cp2-langfuse-filter-v1.png)

- **Field yếu nhất:** **`priority` (`0.60`)** do prompt v1 không có luật phân biệt P1/P2/P3.
  - **Trace 1 (`599bb9649e8b106c9e221e7d089ebc75` · `T016`):** Sai địa chỉ, đang giữ ở kho → gán sai `priority: P3` & `escalate: true`.
  - **Trace 2 (`c53a6c50ba64598ddb3cd31c84c5706b` · `T039`):** Quá hạn 6 ngày → gán sai `priority: P2` (đúng là `P1`). *(Thêm `a942ac686ee07e783bd97ba8c67a9989` · `T044` sai `escalate`.)*
- **Sửa `v1.yaml` sau khi đăng ký:** CLI chặn ngay vì digest file lệch `registry.json`. Đúng thiết kế vì version phải **bất biến** để rollback luôn khôi phục đúng bản đã kiểm định.

---

## 4. CP3 — Eval gate

| Thử nghiệm | Lệnh / Bundle | Kết quả | Chi tiết |
|---|---|---|---|
| Thiếu mẫu | `eval --bundle v1.yaml --limit 10` → `gate` | **`INCONCLUSIVE`** | `candidate thiếu mẫu: n=10 < 15` ([log](../../submission/evidence/cp3-gate-inconclusive.txt)) |
| Đổi temperature | `scratch/v1-temp.yaml` (`temp: 0.2 → 0.8`) | **`FAIL`** | 4 check đạt; hỏng **`score_drop = 0.0333 > 0.02`** (`0.7500 → 0.7167`) ([log](../../submission/evidence/cp3-gate-scratch.txt)) |

- **`INCONCLUSIVE` ≠ `FAIL` và ≠ `PASS`:** `FAIL` = đủ bằng chứng và không đạt; `INCONCLUSIVE` = chưa đủ bằng chứng (`n < 15` hoặc `judge_coverage < 0.9`). Coi `INCONCLUSIVE` là `PASS` sẽ để lọt lỗi khi eval/judge gặp sự cố.
- **Vì sao `score_drop` so với baseline:** Ngưỡng tuyệt đối (vd `>= 0.70`) sẽ bỏ lọt `v1-temp.yaml` (`0.7167`) dù chất lượng đã tụt `3.33%` so với production.

---

## 5. CP4 — Candidate và phát hành

- **Sửa trong [`v2.yaml`](../../release/bundles/v2.yaml) (`sha256:028545f800bb3b20`):** Giữ `logix-mini` và `lookup_order`; giảm `temperature: 0.2 → 0.1`; thêm luật `P1/P2/P3`, luật `escalate`, và 1 ví dụ few-shot.

| Metric | v1 (`v1-417e8368`) | v2 (`cand-028545f8`) | So với policy |
|---|---:|---:|---|
| `score` | 0.7500 | **0.8667** | `+0.1167` (`score_drop = -0.1167 <= 0.02`) |
| `category / priority / escalate` | 0.90 / 0.60 / 0.75 | **0.90 / 0.80 / 0.90** | `priority +20%`, `escalate +15%` |
| `json_valid` / `tool_error` | 0.95 / 0.00 | **0.95 / 0.00** | Đạt (`>= 0.95`, `<= 0.05`) |
| `p95 latency` | 1049.0 ms | **1098.6 ms** | **1.047×** (`<= 1.3×`) |
| `cost / item` | $0.000064 | **$0.000083** | **1.297×** (`<= 2.0×`) |

- **Đánh đổi:** Latency tăng `+4.7%` (trần `30%`), cost tăng `+29.7%` (trần `100%`), đổi lại `score` tăng `+11.67%` (đặc biệt `priority +20%`).
- **Audit trail ([`audit_log.jsonl`](../../release/audit_log.jsonl)):**
  - `rel-66d6777205` (`--judge-timeout 0.3`) → **`PAUSED`** (`judge_coverage = 0.65 < 0.90`, production giữ `v1`).
  - `rel-d203f8f4d0` → **`PROMOTED`** (`PASS` 5/5 check, production `v1 → v2`).

![cp4 pr green](../../submission/evidence/cp4-pr-green.png)

- **So trace v1 vs v2 (`T039`):** v1 `e50d19d9edeffd1e3c22b07bef215a92` (`P2`, `field_accuracy = 0.67`) → v2 `af70aeab269f589fa6e6acb588985870` (`P1`, `field_accuracy = 1.00`).

![cp4 trace v1](../../submission/evidence/cp4-trace-v1.png)

![cp4 trace v1 vs v2](../../submission/evidence/cp4-trace-v1-vs-v2.png)

---

## 6. CP5 — Báo cáo sự cố hotfix

### Timeline (GMT+7)

| Giờ | Release ID | Hành động | Kết quả |
|---|---|---|---|
| 16:42:58 | `rel-2317551177` | `release v3-hotfix.yaml` | **`BLOCKED`** (`FAIL` — production giữ `v2`; PR check đỏ, không merge) |
| 16:43:20 | `rel-62d4f85ba0` | `release --override emergency-promotion-v1` (`INC-001`) | **`OVERRIDE-PROMOTED`** (production `v2 → v3`) |
| 16:43:35 | `eval-v3-hotfix-c4b48b38.json` | `eval --label production` | Phát hiện regression trên Langfuse (`v3-c4b48b38`) |
| 16:43:49 | `rel-bf587a9a7f` | `rollback --to-version 2` (`INC-001`) | **`ROLLED-BACK`** (production về `v2` trong < 1s) |

### Phân tích nguyên nhân gốc
- **Diff (`v2` vs `v3-hotfix`, `sha256:c4b48b389fe4bffc`):** Chỉ đổi **`params.temperature: 0.1 → 1.3`** (*"Tăng độ sáng tạo cho phần summary"*).
- **Check gate hỏng ([`rel-2317551177-gate.json`](../../submission/reports/rel-2317551177-gate.json)):**
  - `json_valid_rate = 0.80 < 0.95` (4/20 ticket vỡ JSON: `T008`, `T011`, `T026`, `T049`).
  - `score_drop = 0.25 > 0.02` (`score` tụt `0.8667 → 0.6167`; `priority 0.80 → 0.45`, `category 0.90 → 0.70`, `escalate 0.90 → 0.70`).
- **2 trace minh họa (version `v3-c4b48b38`, status `WARNING` · `json_valid = 0`):**
  - **`T011`:** `73bc81fe8f21452d05decfcd39770682` (gate: `713e545b261958863931d2d35e61c85a`) — lỗi `"priority": P2"` thiếu dấu `"` mở.
  - **`T008`:** `d09c159f07887f460061dccbf23551f2` (gate: `0e7bf7cef588a19b6d53b467e2b5e03f`) — lỗi `"priority": P2"` thiếu dấu `"` mở.

![cp5 trace hotfix 1](../../submission/evidence/cp5-trace-hotfix-1.png)

![cp5 trace hotfix 2](../../submission/evidence/cp5-trace-hotfix-2.png)

- **Nếu policy chỉ có ngưỡng tuyệt đối:** `json_valid_rate = 0.80 < 0.95` vẫn bắt được bản này, nhưng **ngưỡng tuyệt đối cho `score`** (vd `>= 0.60`) sẽ bỏ lọt cú tụt `0.25` điểm — cũng như bỏ lọt lỗi tăng nhẹ `temperature = 0.8` ở CP3 (nơi `json_valid_rate = 0.95` vẫn đạt).
- **Override (`INC-001`) & kiểm soát:** Cần whitelist trong `allowed_overrides`, bắt buộc `reason + ticket`, duyệt 2 người, đặt TTL tự rollback và cảnh báo on-call.
- **Rollback (< 1s):** Chỉ dời nhãn `production` từ `v3 → v2` trong `registry.json` — nhanh hơn rollback code vì không cần build/redeploy và khôi phục đúng digest `v2`.
- **Phòng ngừa:** Bật Branch Protection chặn merge khi `eval-gate` đỏ; giới hạn `temperature <= 0.5` cho tác vụ JSON; dùng canary + auto-rollback.

![cp5 pr red](../../submission/evidence/cp5-pr-red.png)

---

## 7. Bonus

### B1 — Canary sticky theo session ([`canary.py`](../../src/lab/canary.py) · [`test_my_canary.py`](../../tests/test_my_canary.py))
- **Các test tự viết (4 test, pass toàn bộ):**
  1. `test_sticky_cohort_does_not_flip_when_percent_ramps`: session có `bucket ∈ [5, 25)` được gán `stable` ở `5%` **vẫn giữ `stable`** khi tăng lên `25% → 50%` (sẽ fail nếu `assign` bốc thăm lại ở mỗi lượt).
  2. `test_new_sessions_follow_updated_percent`: session mới mở ở `50%` đi vào `canary` nếu `bucket < 50`.
  3. `test_abort_routes_new_to_stable_and_returns_sorted_canary_list`: khi `abort()`, `canary_percent` về `0`, session mới đi `stable`, session cũ vẫn giữ cohort để drain và trả về danh sách `canary` tăng dần.
  4. `test_end_session_releases_assignment`: đóng session xong mở lại mới áp dụng tỉ lệ hiện tại.
- **Vì sao hash ổn định theo `session_id` vẫn chưa đủ:** Nếu mỗi lượt chỉ kiểm tra `bucket(session_id) < canary_percent` mà không lưu assignment, ticket đang mở có `bucket = 12` sẽ chạy `stable` ở lượt 1 (`5%`) rồi chuyển sang `canary` ở lượt 2 (`25%`), gây lệch ngữ cảnh giữa chừng.

### B2 — Drift đầu vào ([`drift.py`](../../src/lab/drift.py))
- **Kết quả `drift` ([`b2-drift.txt`](../../submission/evidence/b2-drift.txt)):** **`PSI = 0.1438` → mức `watch`** (`giao_tre` tăng `45.0% → 57.5%`, `hang_hong` giảm `15.0% → 5.0%`, `sai_dia_chi` `20.0% → 17.5%`).
- **So sánh metric của `v2` (`v2-028545f8`, không đổi bundle) trên tập thường vs tập cao điểm ([`eval-v2-peak.json`](../../submission/reports/eval-v2-peak.json), `ds-5207a4058f`):**

| Metric | Thường (`ds-262774abe3`) | Cao điểm (`ds-5207a4058f`) | Thay đổi |
|---|---:|---:|---|
| `score` | 0.8667 | 0.8833 | `+0.0167` |
| `category / priority / escalate` | 0.90 / 0.80 / 0.90 | **0.80** / 0.90 / 0.95 | **`category -10%`**, `priority +10%`, `escalate +5%` |
| `json_valid` / `p95 latency` | 0.95 / 1098.6 ms | 1.00 / **1133.1 ms** | `p95 +34.5 ms` |

- **Nhận xét & ngưỡng cảnh báo tránh báo động giả:** Dù bundle không đổi, input drift vẫn làm `category_acc` tụt `-10%` và `p95` tăng `+34.5 ms` (nếu chỉ nhìn `score` tổng sẽ bị che khuất). Để tránh báo động giả, chỉ theo dõi khi `PSI ∈ [0.1, 0.2]` (`watch`), và chỉ bật alert khi `PSI > 0.2` kéo dài qua nhiều cửa sổ thời gian đủ mẫu (`n >= 200`) **kết hợp** suy giảm metric thành phần (như `category_acc` hoặc `json_valid_rate`).

---

## 8. Khó khăn và cách xử lý

1. **Gemini `402` / `429` ở CP1:** Đổi sang API key free-tier hợp lệ trong `.env` và thêm `asyncio.sleep(25)` giữa các ví dụ để tránh chạm giới hạn RPM.
2. **`eval --limit 10` ở CP3 ghi đè report v1:** Khôi phục `eval-v1-417e8368.json` từ git và dùng `--out submission/reports/eval-v1-limit10.json`.
3. **CI `eval-gate` ở CP4 báo thiếu `v2.yaml`:** Do chạy nhầm trên `main`; mở đúng PR `feat/v2-bundle → main` thì check xanh.

---

## 9. Tự đánh giá

- **Tự chấm (`RUBRIC.md`):** C1 `10/10` · C2 `15/15` · C3 `25/25` · C4 `20/20` · C5 `20/20` · C6 `10/10` → **100/100** | **Bonus:** B1 `5/5` · B2 `5/5` → **10/10**.
- **Bài học lớn nhất:** Tách biệt **version bất biến (có digest)** với **nhãn di động `production`**, kết hợp `INCONCLUSIVE` + kiểm tra tương đối (`score_drop`) và theo dõi drift giúp kiểm soát phát hành AI an toàn và rollback trong tích tắc.

---

## 10. Tài liệu tham khảo

- Slide bài giảng Day26 — LLMOps & AgentOps; Langfuse Cookbook (*Observability for Google ADK*).
