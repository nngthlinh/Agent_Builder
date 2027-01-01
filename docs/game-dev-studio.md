# Đọc code Game Dev Studio từ thư mục đến lỗi Stage 2

**Bắt đầu bằng một biến duy nhất, `s2`.** Nó chứa câu trả lời của team làm prototype. Đặt hai cửa sổ cạnh nhau trong VS Code. Bên trái mở [nơi tạo `s2`](../generated_agents/game_dev_prototype_nvidia/agent_team.py#L364), bên phải mở [nơi đọc `s2`](../examples/game_dev_studio.py#L193). Dự đoán giá trị của `coding_out` trước khi chạy.

Tài liệu theo cây làm việc ngày 31/12/2026, có thay đổi cục bộ so với Git `e5fa561`. Các số dòng là mốc của bản này. Nếu code đã đổi, tìm tên hàm bằng **Ctrl+F** hoặc **Ctrl+T**. Dùng **Ctrl+P** để mở file, **Ctrl+G** để nhảy tới dòng và **Ctrl+Shift+V** để đọc Markdown trong VS Code.

[1. Thư mục](#1-thu-muc) · [2. Hai luồng](#2-hai-luong) · [3. Studio](#3-studio) · [4. Stage 2](#4-stage-2) · [5. Kiểm thử](#5-kiem-thu) · [6. Tự gõ và debug](#6-tu-go) · [7. Snake](#7-snake) · [8. Tự sửa](#8-tu-sua)

<a id="1-thu-muc"></a>
## 1. Mở thư mục theo thứ tự nào?

Đây là phần cây thư mục liên quan đến Game Dev. Số bên phải là thứ tự nên đọc khi Studio báo lỗi.

```text
Agent-Builder/
├── examples/                                      ① Chạy lệnh nào?
│   ├── run_game_dev_studio.py                     Nhận ý tưởng và cờ --offline
│   ├── game_dev_studio.py                         Điều phối 5 stage, xuất file, gọi test
│   ├── parse/game_dev_prototype_nvidia.py         Sinh lại team Python của Stage 2
│   └── big/ và experiments/                       Ví dụ và thử nghiệm riêng
├── generated_agents/                              ② Studio thực sự nạp code nào?
│   ├── game_dev_design_nvidia/agent_team.py       1. Thiết kế luật và vòng chơi
│   ├── game_dev_prototype_nvidia/                 2. Làm bản chơi thử
│   │   ├── agent_team.py                          Code Studio import
│   │   └── run_artifacts.json                     Trạng thái khi Builder sinh team
│   ├── game_dev_architecture_nvidia/agent_team.py 3. Kiến trúc game
│   ├── game_dev_art_pipeline_nvidia/agent_team.py 4. Quy ước hình ảnh và tài nguyên
│   └── game_dev_qa_polish_nvidia/agent_team.py    5. QA và đề xuất hoàn thiện
├── outputs/game_dev/<tên-rút-gọn>/                ③ Lần chạy Studio đã tạo gì?
│   ├── 01_design_gdd.json                         Kết quả thiết kế
│   ├── 02_greybox_prototype.json                  Giá trị s2 của lượt cuối
│   ├── 02b_acceptance_report.json                 Kết quả test và lịch sử các lượt
│   ├── playable_greybox.html                       Game trên trình duyệt nếu xuất được
│   ├── greybox_simulation.py                       Mã Python nếu team có trả về
│   ├── 03_…json, 04_…json, 05_…json               Kết quả ba stage còn lại
│   └── STUDIO_SUMMARY.md                          Tóm tắt cuối lần chạy
├── tests/                                         ④ Điều gì được coi là đúng?
│   ├── acceptance/snake_greybox_acceptance.json    Luật có thể chạy cho Snake
│   ├── fixtures/                                  HTML mẫu lỗi, mẫu đúng, mẫu sai thể loại
│   └── test_execution_layer.py                     Test bộ chạy và luồng Studio
├── Agent_Builder/                                 ⑤ Cơ chế dùng chung và bộ sinh team
│   ├── __init__.py                                Tên được export từ package
│   ├── execution_layer.py                         Chọn và chạy test, tạo yêu cầu sửa
│   ├── execution_layer/js_harness.js               Node mô phỏng trình duyệt
│   ├── prompts/repair_prompt.md                    Mẫu yêu cầu sửa dựa trên lỗi thật
│   ├── experts.py                                  Vai trò và luồng sinh team
│   ├── core.py                                     Vòng lặp agent, bộ nhớ, checkpoint
│   ├── tools.py                                    Đọc, ghi, kiểm tra và công bố kết quả
│   └── llm.py                                      Kết nối mô hình cho Builder
└── docs/                                          Tài liệu đọc code
```

- **Mở đúng bản.** [`GAME_DEV_STAGES`](../examples/game_dev_studio.py#L42) ghi chính xác tên 5 thư mục. [`_load_stage_module`](../examples/game_dev_studio.py#L146) ghép đường dẫn tới `agent_team.py` rồi dùng `importlib` nạp file. Thư mục có hậu tố `(1)`, các team `basic` và `pixel` đều nằm ngoài danh sách.
- **Phân biệt hai loại JSON.** `generated_agents/…/run_artifacts.json` giúp Builder tiếp tục lần sinh team. Studio đọc module Python và ghi kết quả riêng vào `outputs/`. Chỉnh JSON cũ sẽ không thay đổi hàm `run_pipeline` đang chạy.
- **Bảo vệ bản đã sửa tay.** [Studio tạo tên thư mục](../examples/game_dev_studio.py#L259) từ tối đa 40 ký tự sau khi chuẩn hóa ý tưởng. Hai ý tưởng có thể trùng tên. Khi xuất lỗi, [dòng 206–215](../examples/game_dev_studio.py#L206) có thể xóa HTML cũ cùng tên. Khi thành công, Studio ghi đè file. Dùng `output_dir` riêng như ở phần 6. Chạy lại script trong `examples/parse/` cũng có thể ghi lại `agent_team.py`.
- **Để sau.** `dashboard/`, `AI-Agents-Course/`, `store_db.json`, các team CV, `.venv/` và thư mục cache không nằm trên đường đi cần lần cho lỗi này.

<a id="2-hai-luong"></a>
## 2. Hai lần “sinh code” khác nhau ở đâu?

```mermaid
flowchart TD
    P["examples/parse/game_dev_prototype_nvidia.py<br/>Mô tả team cần có"] --> B["Agent_Builder/experts.py<br/>run_linear_pipeline"]
    B -->|ghi mã Python| T["generated_agents/game_dev_prototype_nvidia/agent_team.py"]
    B -->|checkpoint| C["run_artifacts.json"]
    I["examples/run_game_dev_studio.py<br/>Ý tưởng game"] -. "import đang sai" .-> S["examples/game_dev_studio.py<br/>run_game_dev_studio"]
    S --> D["Stage 1 · Thiết kế"]
    D -->|stage1_gdd và game_idea| T
    T -->|s2| E["_export_stage2_artifacts"]
    E -->|đường dẫn hoặc thiếu file| R["execution_layer.py<br/>run_acceptance_tests"]
    A["tests/acceptance/ hoặc spec được chọn"] --> R
    R -->|còn lỗi và còn lượt| T
    R -->|hết lượt hoặc đạt| O["02 và 02b → Stage 3 → 4 → 5 → tóm tắt"]
    R -->|test_tampering| X["Ghi 02b rồi dừng"]
```

**Lần A tạo công cụ.** [`idea_prompt`](../examples/parse/game_dev_prototype_nvidia.py#L76) mô tả công việc của một team lập trình gameplay. [`build_expert_team`](../Agent_Builder/experts.py#L41) đăng ký vai trò. [`run_linear_pipeline`](../Agent_Builder/experts.py#L524) mới quyết định thứ tự thực thi. Đọc danh sách `stages` trong hàm này để biết ai làm trước.

| Bước trong Builder | Kết quả cần tìm trong `shared_state["artifacts"]` |
|---|---|
| `research_major` → `domain_architect` | `baseline_evidence` → `domain_personas` |
| `ai_language_engineer` → `ai_engineer` | `language_design` → `game_architecture_spec` |
| `qa_agent` → `coding_agent` | `acceptance_test_spec` → `generated_files`. QA đặt tiêu chí trước khi viết module. |
| Xác minh TDD, rà soát và kiểm tra an toàn | `tdd_test_report`, `qc_spec_audit`, `qc_gatekeeper_audit`. Xem thêm `hitl_approvals` ở cấp ngoài nếu cần người duyệt. |

Khi cần hiểu sâu một agent, lần theo [`call_agent`](../Agent_Builder/tools.py#L64) → [`Agent.run`](../Agent_Builder/core.py#L510) → [`PythonEnvironment.execute_action`](../Agent_Builder/core.py#L394). Agent nhận nhiệm vụ, thêm vào bộ nhớ, lấy phản hồi, tìm công cụ được phép dùng, chạy công cụ rồi ghi kết quả vào bộ nhớ cho lượt sau. [`publish_shared_artifact`](../Agent_Builder/tools.py#L461) đưa dữ liệu cho vai trò tiếp theo. [`write_generated_py_file`](../Agent_Builder/tools.py#L863) kiểm tra đường dẫn và mã nguồn trước khi ghi file. [Checkpoint](../Agent_Builder/core.py#L745) giúp tiếp tục công việc.

**Lần B dùng công cụ.** Bạn đưa ý tưởng như `Arcade Snake` cho Studio. Studio nạp 5 team đã có trên đĩa rồi lần lượt gọi `run_pipeline(payload)` của mỗi team. Team prototype tự định nghĩa các class riêng. Sửa `Agent.run` của Builder sẽ không tự đổi cách `GreyboxArchitect.run` xử lý ý tưởng trong team đã sinh.

**Tên dễ nhầm.** `coding_agent` của Builder là vai trò viết file Python. `coding_agent` trong `s2["pipeline_results"]` là tên trường Studio kỳ vọng ở kết quả của Stage 2. Tương tự, Stage 3 thiết kế kiến trúc của *game*, còn sơ đồ trên mô tả kiến trúc của *chương trình tạo game*.
