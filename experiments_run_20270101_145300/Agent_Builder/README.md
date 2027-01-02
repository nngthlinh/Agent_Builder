# Cấu trúc sinh team của Agent Builder

## Khi Builder sinh mã

`experts.run_linear_pipeline` điều phối các bước thiết kế, duyệt, viết mã và kiểm thử module Python. Các file dưới đây thuộc mã nguồn của Builder.

```text
Agent_Builder/
├── experts.py
├── requirement_analysis.py
├── capability_discovery.py
├── domain_specialists/
│   ├── __init__.py
│   ├── design.md
│   ├── coding.md
│   ├── integration.md
│   ├── verification.md
│   └── domain_qa.md
├── shared_infrastructure/
│   ├── __init__.py
│   ├── state_management.py
│   ├── data_handoff.py
│   ├── execution_engine.py
│   ├── test_runner.py
│   └── repair_loop.py
├── team_generator.py
├── tools.py
└── execution_layer.py
```

1. `research_major` phân tích ý tưởng và công bố `baseline_evidence.requirement_analysis`. Mỗi mục mô tả một yêu cầu có thể quan sát.
2. `domain_architect` đọc các yêu cầu và hợp đồng trong `domain_specialists/`. Mỗi chuyên gia có tên hàm Python riêng, vai trò và năng lực. Builder kiểm tra đủ năm vai trò trước khi duyệt.
3. `ai_engineer` mô tả kiến trúc. Builder tạo `game_architecture_spec.team_plan` từ các chuyên gia đã chọn và năm thành phần hạ tầng.
4. `qa_agent` cung cấp `example_payload` và các ca nghiệm thu có mã yêu cầu. `coding_agent` của Builder viết năm hàm chuyên môn của team đích. Vai trò `coding` trong team đích chịu trách nhiệm tạo sản phẩm theo nghiệp vụ.
5. `tools.write_generated_py_file` gọi `team_generator.assemble_team_source` để ghép năm hàm với phần hạ tầng và `run_pipeline(payload)`. Đầu ra vẫn là một file `generated_agents/<project>/agent_team.py` độc lập.
6. `execution_layer.py` kiểm thử module vừa sinh, bao gồm cả tình huống bộ kiểm thử ngoài từ chối sản phẩm liên tục và tình huống lần sửa tiếp theo đạt. Kết quả này phản ánh các ca kiểm thử đã chạy trên team.

Các lần sinh mới dùng cấu trúc trên. Khi tiếp tục checkpoint cũ đã có kiến trúc nhưng chưa có `team_plan`, Builder giữ hợp đồng cũ. Để áp dụng cấu trúc mới và giữ nguyên kết quả cũ, chọn lần sinh mới với thư mục dự án và checkpoint riêng. `--fresh` chỉ bỏ qua checkpoint, vẫn có thể ghi đè file cùng đường dẫn.

## Khi team đã sinh thực thi

```text
design → coding → integration → verification → domain_qa
  ↑                                  │             │
  └── sửa theo bằng chứng lỗi ←──────┴── FAIL ─────┤
                                                   └── PASS → trả sản phẩm
```

Mỗi hàm nhận một bản sao của dữ liệu đầu vào và `ctx["handoffs"]` chứa kết quả các vai trò trước. `integration` trả sản phẩm theo schema công khai. `verification` và `domain_qa` trả các kiểm tra dạng `{tên: bool}`. Thiếu kết quả, sai kiểu, phát sinh ngoại lệ hay có kiểm tra trả về `False` đều chặn bàn giao.

Ứng dụng gọi team có thể truyền `payload["artifact_test_runner"]` là hàm nhận bản sao sản phẩm và trả một dict không rỗng gồm tên kiểm tra và giá trị boolean. Đây là điểm nối để chạy kiểm thử độc lập trên sản phẩm thực tế. Với game, cần có kiểm thử theo cơ chế chơi để phát hiện lỗi như tự va chạm sai hoặc tính điểm sai. Nếu thiếu callback, team chỉ dùng các kiểm tra nội bộ của hai chuyên gia. Việc sinh module thành công chưa chứng minh mọi hành vi gameplay đều đúng.

Mặc định team thử tối đa hai lượt. Lượt sửa nhận `previous_candidate`, `failed_tests`, `repair_cycle` và `repair_instructions`. Sau đó team chạy lại toàn bộ chuỗi. Nếu vẫn lỗi, kết quả chỉ chứa `generation_failed` và `execution_report`. Khi đạt, kết quả gồm các trường sản phẩm và báo cáo. Lịch sử nằm trong `execution_report.cycle_history`.

Để thay đổi các lần sinh sau, chỉnh hợp đồng vai trò hoặc hạ tầng ở cây nguồn trên. Tách riêng thư mục đầu ra và dữ liệu checkpoint cho mỗi dự án.
