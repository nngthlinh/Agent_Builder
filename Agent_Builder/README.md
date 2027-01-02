# Sinh một team từ một yêu cầu

## Sinh team Game Dev

Chạy từ thư mục gốc của repo trên PowerShell. Cần có `NVIDIA_NIM_API_KEY` hoặc `NVIDIA_API_KEY` và LiteLLM trong môi trường Python.

```powershell
Set-Location "G:\My Drive\Agent-Builder"
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\python.exe -m examples.build_game_dev
```

[Script sinh team](../examples/build_game_dev.py) gọi Builder một lần, dùng một checkpoint cho toàn bộ dự án. Mặc định lệnh tạo `generated_agents/game_dev/`. Nếu thư mục đã có, lệnh dừng. Dùng `--project game_dev_v2` để tạo dự án khác. Dùng `--resume` để tiếp tục đúng dự án với cùng `--brief`. Checkpoint cũ của năm stage không dùng được cho team mới.

Khi một lượt sinh thất bại ở TDD, có thể giữ nguyên dự án lỗi và dùng lại kế hoạch cùng bộ test của nó ở một dự án mới. Chỉ dùng checkpoint cục bộ đáng tin cậy vì các ca nghiệm thu có thể chứa mã Python thực thi. Hai dự án cần có cùng `--brief`.

```powershell
.\.venv\Scripts\python.exe -m examples.build_game_dev --project game_dev_v2 --reuse-plan game_dev
```

Lệnh này chỉ lấy dữ liệu phân tích, danh sách chuyên gia, hợp đồng ngôn ngữ, kiến trúc và tiêu chí nghiệm thu. Builder sẽ duyệt lại hai cổng, sinh mã và chạy TDD cho thư mục mới. Nếu bị gián đoạn, tiếp tục bằng `--project game_dev_v2 --resume`.

`--brief` mô tả năng lực của team. Ý tưởng game cụ thể được truyền sau, khi thực thi team. Các script `examples/parse/game_dev_*_nvidia.py` dành cho từng stage riêng. `examples/run_game_dev_studio.py` vẫn là trình chạy của năm team cũ.

## Bên trong Builder

1. `experts.py` điều phối nhóm xây dựng. `requirement_analysis.py` kiểm tra danh sách yêu cầu quan sát được.
2. `capability_discovery.py` xác định danh sách và thứ tự chuyên gia từ đề xuất có trong `domain_personas`. Thư mục `domain_specialists/` chứa hướng dẫn để mô hình viết các hàm chuyên môn. Với Game Dev, bốn nhiệm vụ bắt buộc là design, architecture, art và coding. Có thể thêm chuyên gia khác. Các domain khác tự chọn nhóm sản xuất phù hợp.
3. Sau bước duyệt kiến trúc, QA viết ca kiểm thử cho từng mã yêu cầu. Với lệnh Game Dev, Builder yêu cầu mô hình viết lần lượt từng hàm chuyên môn. Mọi specialist nhận cùng hợp đồng đầu vào với `game_idea` là chuỗi và `acceptance_test_spec` là dict tùy chọn. Trước khi lưu từng hàm vào `coding_progress`, Builder kiểm tra cú pháp, chữ ký và một số lỗi thường gặp như gọi `.get()` trên chuỗi ý tưởng hoặc sinh UUID ngẫu nhiên. Khi có đủ hàm, Builder gửi toàn bộ qua công cụ ghi mã để kiểm tra và ghép gói. `team_generator.py` dùng AST để tách hàm ra từng module, ghép một bộ `shared_infrastructure/` và hai mẫu trong `templates/`.
4. `execution_layer.py` chạy kiểm thử trên gói đã ghi qua `agent_team.run_pipeline`. Với Game Dev, kiểm tra tính lặp lại yêu cầu cả hai lần chạy đều thành công và cho kết quả giống nhau. Ở profile Game Dev, engine kiểm tra thẻ Canvas và script nội tuyến tại Coding, sau đó đối chiếu `playable_html`, Design, Architecture và Art tại Integration. Verification và Domain QA phải đọc chuỗi `handoffs["integration"]["playable_html"]`. Một cờ `generation_failed` trong danh sách kiểm tra sẽ chặn giao sản phẩm. Khi xác định được vai trò gây lỗi cho tất cả ca thất bại, Builder chỉ sinh lại các hàm liên quan rồi kiểm tra lại toàn bộ team. Nếu cùng mã kiểm tra của Verification hoặc Domain QA vẫn thất bại sau lần sửa đầu, Builder chuyển lần sửa kế tiếp sang Coding và giữ nguyên kiểm tra đó. Nếu bằng chứng chưa đủ, Builder có thể sinh lại cả nhóm. `run_artifacts.json` lưu kết quả từng bước. Kiểm tra mã thoát và thông báo `Team ready` trước khi sử dụng team.

Cây đầu ra dự kiến của lệnh mặc định

```text
generated_agents/game_dev/
├── domain_specialists/        # Mỗi hàm chuyên môn có một file .py
├── shared_infrastructure/
│   ├── state_management.py
│   ├── data_handoff.py
│   ├── execution_engine.py
│   ├── test_runner.py
│   ├── repair_loop.py
│   ├── domain_knowledge.py
│   └── quality_criteria.py
├── knowledge_base/
│   └── game_dev.json
├── tests/
│   ├── acceptance/team.json
│   ├── integration/contracts.json
│   └── regression/delivery.json
├── requirements.json
├── capabilities.json
├── team_config.json           # Tên hàm và thứ tự chạy
├── agent_team.py
├── run.py
└── run_artifacts.json
```

## Dữ liệu bàn giao giữa các chuyên gia

Với Game Dev, mỗi chuyên gia trả về dict với khóa chuỗi và giá trị tương thích JSON. Engine sao chép và chuẩn hóa dữ liệu trước khi chuyển cho vai trò tiếp theo. Tuple thành danh sách theo thứ tự gốc. Set và frozenset thành danh sách sắp theo biểu diễn JSON ổn định. Nếu dữ liệu chứa tham chiếu vòng, số không hữu hạn, khóa sai kiểu hoặc đối tượng không hỗ trợ, báo cáo chỉ ra vai trò và đường dẫn trường dữ liệu để sửa. Các hàm callback vẫn được truyền riêng. TDD kiểm tra cả việc ghi và đọc lại toàn bộ kết quả qua JSON.

## Truy xuất kiến thức và xây dựng tiêu chí chất lượng

Với profile Game Dev, Builder dùng `knowledge_base/game_dev.json` sau khi phân tích yêu cầu và trước khi chọn chuyên gia. Kết quả nằm trong `artifacts.quality_plan` của checkpoint. Builder cung cấp cho từng chuyên gia các tiêu chí liên quan đến vai trò của họ trong ví dụ nghiệm thu. Hai năng lực này thuộc hạ tầng chung, không tạo thêm agent.

Mỗi lần gọi team, `domain_knowledge.py` chọn nguyên tắc theo `game_idea` và `acceptance_test_spec.genre`. Từ khóa khớp theo cụm từ trọn vẹn, không phân biệt hoa thường. `exclude_any` được ưu tiên, chẳng hạn Snake xuyên tường không cần tiêu chí về tường gây thua. `quality_criteria.py` tạo danh sách gồm mã tiêu chí, nguyên tắc nguồn, vai trò, yêu cầu, phương pháp kiểm tra và mức độ. Engine đưa `ctx["domain_knowledge"]` và `ctx["quality_criteria"]` vào từng lượt, đồng thời gửi tiêu chí cho model khi dùng `--live`.

Xem `execution_report.quality.results` và `cycle_history[].quality_results`. Khi tiêu chí bắt buộc thất bại, engine trả bằng chứng cho vòng sửa và chặn bàn giao nếu vẫn lỗi. `pending_review` dành cho tiêu chí cần xem trực tiếp. Những mục này có thể còn mở khi các kiểm tra tự động đã đạt.

Quy tắc ban đầu `UX-SPATIAL-001` kiểm tra khai báo CSS nội tuyến của canvas đầu tiên. Quy ước của Builder là nền màu hex, viền hoặc outline liền ít nhất 2px với độ tương phản khai báo từ 3:1. Ví dụ `style="background-color:#101820;border:3px solid #65e9ff"`. Viền chỉ vẽ bằng JavaScript hoặc khai báo trong stylesheet không được bộ kiểm tra này nhận diện. Vị trí biên, lớp che và màu hiển thị thực tế vẫn cần kiểm tra trực tiếp theo `UX-SPATIAL-002`.

Mở rộng bằng cách thêm nguyên tắc, từ khóa và tiêu chí trong catalog nguồn. Dùng `manual` cho tiêu chí chưa có trình kiểm tra. Phương pháp tự động mới cần được cài đặt trong `quality_criteria.py`. Mỗi gói team giữ một bản catalog riêng nên thay đổi nguồn chỉ áp dụng cho lần sinh mới.

Ví dụ giữ nguyên v4 và sinh team mới từ kế hoạch của v4, sau đó chạy game với tên file mới khi Builder báo `Team ready`.

```powershell
.\.venv\Scripts\python.exe -m examples.build_game_dev --project game_dev_v5 --reuse-plan game_dev_v4
.\.venv\Scripts\python.exe -m generated_agents.game_dev_v5.run --idea "Grid Snake" --live --html-out snake_v5.html
```

## Dùng team đã sinh

Chạy từ gốc repo. Ví dụ sau dùng Node.js và [bộ test Snake của repo](../tests/acceptance/snake_greybox_acceptance.json).

```powershell
.\.venv\Scripts\python.exe -m generated_agents.game_dev.run --idea "Grid Snake" --live --html-out snake.html
```

Bỏ `--live` để dùng đường chạy xác định của team. Nếu chọn tên dự án khác, thay `game_dev` bằng tên đó. Với ý tưởng chưa có bộ test khớp, truyền `--acceptance-spec` trỏ tới file JSON đáng tin cậy, có các ca `html5_canvas` cho đúng cơ chế chơi. Nếu thiếu bộ test, lệnh dừng. `--html-out` chỉ tạo file mới khi đạt và không ghi đè file đã có.

Các chuyên gia chia sẻ trạng thái của cùng một lượt qua `ctx["handoffs"]`. Integration ghép sản phẩm. Verification kiểm tra kỹ thuật, bộ chạy độc lập kiểm thử HTML tích hợp, Domain QA kiểm tra các quy tắc chuyên môn. Lỗi được trả về cho lượt sửa với `previous_candidate`, `failed_tests` và `repair_instructions`. Team chạy lại toàn chuỗi tối đa một lần. Nếu vẫn lỗi, kết quả có `generation_failed` và `execution_report`. Khi đạt, kết quả gồm sản phẩm và báo cáo.

`run.py` nối bộ test gameplay qua `Agent_Builder/product_verification.py`. Khi gọi trực tiếp `run_pipeline(payload)`, ứng dụng cần truyền `artifact_test_runner` để có kiểm thử độc lập tương đương. Các ca TDD của Builder kiểm tra hợp đồng team. Mức độ phát hiện lỗi gameplay phụ thuộc vào bộ test sản phẩm đã chọn.
