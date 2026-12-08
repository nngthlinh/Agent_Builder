# Agent Builder

**Nền tảng Python hướng tới việc tạo ra các AI agent có khả năng phân tích yêu cầu, thiết kế và lập kế hoạch xây dựng những AI agent khác.**

Người dùng mô tả một nhu cầu. Các agent được tạo bằng Agent Builder sẽ xác định agent mục tiêu cần làm gì, cần công cụ và dữ liệu nào, tổ chức vòng lặp thực thi ra sao, và cần kiểm chứng những gì trước khi triển khai. Kết quả là một bản thiết kế có cấu trúc, đi kèm các công việc triển khai và tiêu chí nghiệm thu.

README này mô tả bức tranh kiến trúc và các nguyên lý định hướng việc xây dựng hệ thống. Jupyter/Colab notebook dự kiến sẽ là môi trường thực thi để kiểm chứng bức tranh đó.

> **Trạng thái hiện tại:** dự án ở giai đoạn thiết kế. Thư mục `Agent_Builder/` mới có file giữ chỗ `.gitkeep`; chưa có runtime Python, agent, notebook hay bộ kiểm thử chạy được. Các thành phần, giao diện và ví dụ bên dưới là thiết kế đề xuất, chưa phải tính năng đã triển khai.

## 1. Bài toán cần giải quyết

Một yêu cầu như “tạo agent hỗ trợ nghiên cứu tài liệu” còn thiếu nhiều quyết định kỹ thuật: nguồn tài liệu, cách truy xuất, quyền truy cập, công cụ, bộ nhớ, tiêu chí trả lời và điều kiện dừng. Trước khi viết code, cần biến yêu cầu đó thành một thiết kế đủ rõ để triển khai và đánh giá.

Agent Builder hướng tới việc cung cấp nền móng tái sử dụng cho quá trình này. Các agent thiết kế sử dụng công cụ để đọc thông tin về baseline, nhận diện những phần còn thiếu, đề xuất kiến trúc và lập kế hoạch có bằng chứng hỗ trợ.

Phạm vi đầu tiên là **thiết kế agent và xác định công việc cần làm**. Sinh code, chạy thử agent mục tiêu và tự động sửa lỗi là các bước mở rộng sau khi luồng thiết kế được kiểm chứng. Việc xuất ra một bản thiết kế không đồng nghĩa đã tạo được một agent hoạt động.

## 2. Ba tầng của hệ thống

| Tầng | Trách nhiệm | Sản phẩm |
|---|---|---|
| **Agent Builder** | Cung cấp agent loop, công cụ, memory, môi trường thực thi và các cơ chế mở rộng | Nền tảng dùng để cấu hình và chạy agent |
| **Các agent thiết kế** | Phân tích yêu cầu, khảo sát baseline, thiết kế agent mục tiêu và đánh giá bản thiết kế | Đặc tả và kế hoạch triển khai |
| **Agent mục tiêu** | Thực hiện nghiệp vụ mà người dùng yêu cầu, chẳng hạn hỏi đáp tài liệu | Một agent được triển khai và kiểm chứng ở giai đoạn tiếp theo |

```mermaid
flowchart TD
    U["Yêu cầu của người dùng"] --> D["Các agent thiết kế"]
    B["Agent Builder: runtime và thành phần tái sử dụng"] -->|"Tạo và chạy"| D
    C["Danh mục baseline, code và tài liệu được phép đọc"] -->|"Bằng chứng về khả năng thực tế"| D
    D --> S["Đặc tả agent mục tiêu và kế hoạch triển khai"]
    S --> V{"Kiểm tra thiết kế"}
    V -->|"Thiếu hoặc mâu thuẫn"| D
    V -->|"Đạt tiêu chí"| H["Bàn giao thiết kế để triển khai"]
    H -.-> I["Giai đoạn mở rộng: viết code và kiểm thử"]
    B -.->|"Tái sử dụng thành phần phù hợp"| I
    I -.-> T["Agent mục tiêu hoạt động"]
```

Các agent thiết kế cũng là những agent thông thường chạy trên Builder. Điểm khác biệt nằm ở mục tiêu, công cụ và dữ liệu chúng được cấp: chúng làm việc với yêu cầu, thành phần phần mềm và tiêu chí đánh giá để tạo ra thiết kế cho một agent khác.

Baseline ở đây sẽ là chính phần nền tảng do dự án triển khai. Ở trạng thái hiện tại, baseline chạy được vẫn cần được xây dựng; các ví dụ trong tài liệu học tập chưa được xem là thư viện đã tích hợp.

## 3. Những nguyên lý làm nền tảng

### 3.1. GAME: mô hình hóa agent bằng các thành phần rõ ràng

Kiến trúc dự kiến sử dụng cách phân tách **Goals, Actions, Memory, Environment** từ nội dung học về AI agents bằng Python.

| Thành phần | Trong agent thiết kế | Trong bản thiết kế agent mục tiêu |
|---|---|---|
| **Goals** | Tạo thiết kế đáp ứng yêu cầu, có thể kiểm chứng | Mục tiêu nghiệp vụ, ràng buộc và tiêu chí hoàn thành |
| **Actions** | Đọc baseline, yêu cầu thông tin, kiểm tra đặc tả, xuất kế hoạch | Các công cụ được phép dùng và hợp đồng đầu vào/đầu ra |
| **Memory** | Yêu cầu đã xác nhận, bằng chứng, kế hoạch, kết quả và quyết định | Dữ liệu cần nhớ, thời gian lưu và phạm vi chia sẻ |
| **Environment** | Môi trường cho phép truy cập tài liệu, thực thi tool và ghi artifact | Môi trường chạy, dependency, quyền truy cập và giới hạn tác động |

Vòng lặp chung là: dựng ngữ cảnh → chọn hành động → kiểm tra và thực thi hành động → nhận kết quả → cập nhật trạng thái → tiếp tục hoặc dừng. LLM đề xuất hành động; runtime chịu trách nhiệm kiểm tra cấu trúc, quyền thực thi và giới hạn vòng lặp.

### 3.2. Tool có hợp đồng rõ ràng; dependency do môi trường cung cấp

Mỗi tool cần có tên, mục đích, schema tham số, kết quả và cách biểu diễn lỗi. Ví dụ, một tool đọc danh mục baseline nên trả về thành phần tìm thấy cùng bằng chứng, thay vì chỉ trả lời chung rằng “có thể tái sử dụng”.

Đăng ký tool tập trung giúp đồng bộ mô tả mà model nhìn thấy với hàm thực thi. Environment cung cấp các dependency như bộ đọc repository, model client hoặc nơi lưu artifact. Model chỉ cần đưa ra tham số nghiệp vụ; thông tin xác thực và kết nối dịch vụ được quản lý bên ngoài prompt.

Việc ẩn dependency khỏi schema không tự tạo ra cơ chế phân quyền. Runtime vẫn cần kiểm tra đường dẫn được phép đọc, tool được phép gọi và nơi được phép ghi.

### 3.3. Capability mở rộng hành vi của agent loop

Một tool thực hiện một hành động cụ thể. **Capability là thành phần can thiệp vào các điểm trong vòng đời của agent**, chẳng hạn lúc khởi tạo, trước khi dựng prompt, sau khi có kết quả và khi kiểm tra điều kiện dừng.

Thiết kế này cho phép gắn planning, progress tracking hoặc logging vào một agent mà vẫn giữ phần agent loop dùng chung. Chỉ đưa chỉ dẫn “hãy lập kế hoạch” vào prompt chưa tương đương với việc có một capability quản lý kế hoạch và trạng thái.

### 3.4. Planning tạo hướng đi; feedback quyết định bước tiếp theo

Hệ thống dự kiến kết hợp ba cơ chế:

| Cơ chế | Áp dụng vào nhiệm vụ thiết kế agent |
|---|---|
| **Ahead-of-time planning** | Tạo kế hoạch ban đầu từ yêu cầu và những công cụ thực sự có sẵn |
| **In-loop planning** | Đưa kế hoạch hiện hành và bước tiếp theo vào ngữ cảnh; điều chỉnh khi có bằng chứng làm thay đổi giả định |
| **Intermediate progress tracking** | Sau hành động, ghi nhận kết quả, việc hoàn thành, trở ngại và phần còn thiếu |

Ví dụ: kế hoạch ban đầu dự định tái sử dụng một bộ truy xuất tài liệu. Nếu khảo sát baseline cho thấy chưa có thành phần đó, agent phải cập nhật thiết kế và thêm công việc xây dựng hoặc tích hợp, thay vì tiếp tục coi thành phần ấy đã tồn tại.

Cập nhật tiến độ không tự bảo đảm kế hoạch đúng. Một bước chỉ được đánh dấu hoàn thành khi có kết quả đáp ứng tiêu chí của bước đó. Kế hoạch do model sinh ra là dữ liệu có thể sửa đổi; nó không được ghi đè ràng buộc của người dùng hoặc chính sách thực thi.

### 3.5. Chọn mức độ linh hoạt phù hợp với chi phí

Các bước ổn định như kiểm tra schema, kiểm tra tham chiếu và ghi artifact nên thực hiện bằng code. Các quyết định phụ thuộc ngữ cảnh như phân rã yêu cầu hoặc cân nhắc kiến trúc có thể giao cho model.

Planning và reflection làm tăng số lượt gọi model. Tần suất đánh giá có thể theo mốc công việc, sau lỗi hoặc sau một số vòng lặp, và cần được đo thực nghiệm. Dự án không mặc định rằng planning nhiều hơn hoặc dùng nhiều agent hơn luôn cho kết quả tốt hơn.

Nguyên lý **MATE** được dùng để xem xét các lựa chọn:

- **Model efficiency:** chọn model đáp ứng chất lượng cần thiết, có tính đến độ trễ và chi phí.
- **Action specificity:** thiết kế hành động rõ nghĩa, giảm những tổ hợp tham số sai hoặc mơ hồ.
- **Token efficiency:** chỉ đưa thông tin liên quan và trạng thái cần thiết vào mỗi bước.
- **Environment safety:** giới hạn tác động của tool, ưu tiên thao tác có thể kiểm tra và phục hồi.

### 3.6. Phân vai dựa trên trách nhiệm và bằng chứng

Phân tích yêu cầu, thiết kế kiến trúc và kiểm tra kết quả là các trách nhiệm khác nhau. Bản đầu tiên có thể dùng một agent thực hiện tuần tự các trách nhiệm này. Khi có bằng chứng về lợi ích của việc tách vai, Builder có thể chạy nhiều agent chuyên trách.

Nếu tách agent, mỗi lần bàn giao cần có nhiệm vụ, đầu vào liên quan, cấu trúc đầu ra và ngân sách thực thi. Memory riêng giúp tránh trộn lịch sử; state dùng chung chỉ nhận kết quả đã kiểm tra. Cần giới hạn số lần gọi và độ sâu ủy quyền để tránh vòng gọi lặp.

Một persona trong prompt chưa phải một agent độc lập. Tương tự, việc một agent khác đồng ý với thiết kế chưa thay thế được kiểm tra bằng code và thực nghiệm.

## 4. Từ yêu cầu đến bản thiết kế

Các vai trò dưới đây là phân chia trách nhiệm dự kiến, chưa ấn định số lượng agent hoặc tiến trình.

| Bước | Trách nhiệm | Kết quả cần có |
|---|---|---|
| **1. Làm rõ yêu cầu** | Xác định mục tiêu, đầu vào/đầu ra, ràng buộc và câu hỏi còn mở | Bản yêu cầu; giả định được ghi riêng |
| **2. Khảo sát baseline** | Đọc danh mục thành phần, code, tài liệu và kiểm thử được cung cấp | Danh sách phần có thể tái sử dụng, cần sửa hoặc cần xây mới, kèm bằng chứng |
| **3. Thiết kế agent** | Ánh xạ yêu cầu sang GAME, tool, capability và workflow | Bản đặc tả cùng lý do cho các lựa chọn chính |
| **4. Lập kế hoạch triển khai** | Phân rã công việc và xác định phụ thuộc | Backlog có đầu ra, thứ tự và tiêu chí nghiệm thu |
| **5. Kiểm tra thiết kế** | Tìm yêu cầu bị bỏ sót, tool chưa tồn tại, mâu thuẫn và điều kiện dừng thiếu | Báo cáo kiểm tra và các mục cần sửa |
| **6. Bàn giao** | Xuất các artifact nhất quán hoặc báo phần đang bị chặn | Thiết kế đủ điều kiện triển khai, hoặc bản nháp nêu rõ thông tin còn thiếu |

Trong quá trình này, agent cần phân biệt **đã thấy bằng chứng**, **đang giả định** và **đang đề xuất**. Một thành phần chỉ có tên trong ý tưởng không được ghi thành tính năng đã có trong baseline.

Khi thiếu thông tin ảnh hưởng trực tiếp đến kiến trúc hoặc quyền truy cập, agent hỏi người dùng và ghi trạng thái chờ. Khi đạt giới hạn lượt gọi, thời gian hoặc chi phí, hệ thống trả kết quả một phần cùng các việc còn lại; không báo hoàn thành toàn bộ.

## 5. State và đầu ra có thể kiểm tra

State vận hành cần tách khỏi lịch sử hội thoại. Các trường dự kiến gồm:

| Nhóm | Nội dung |
|---|---|
| `requirements` | Yêu cầu có ID, ràng buộc và trạng thái xác nhận |
| `baseline_inventory` | Thành phần đã khảo sát, bằng chứng và giới hạn |
| `plan` | Phiên bản kế hoạch, task ID, phụ thuộc, trạng thái và tiêu chí hoàn thành |
| `evidence` | Kết quả tool, nguồn tham chiếu và kết quả kiểm tra |
| `decisions` | Lựa chọn, lý do ngắn gọn, giả định và phương án liên quan |
| `open_questions` | Thông tin còn thiếu và các bước bị ảnh hưởng |
| `artifacts` | Phiên bản đặc tả, backlog và báo cáo đánh giá |
| `budget` | Giới hạn và mức sử dụng lượt gọi, thời gian, token hoặc chi phí khi đo được |

Task dự kiến dùng trạng thái `pending`, `in_progress`, `blocked`, `done`. Runtime kiểm tra bằng chứng và điều kiện hoàn thành trước khi chấp nhận chuyển sang `done`. Nếu một quyết định thay đổi, các task và artifact phụ thuộc cần được đánh giá lại.

Mỗi lượt chạy hướng tới việc bàn giao bốn artifact sau; tên file là quy ước đề xuất:

1. **`agent_spec.json`** — mục tiêu, phạm vi, cấu trúc GAME, tool contracts, capabilities, workflow, xử lý lỗi và điều kiện dừng của agent mục tiêu.
2. **`implementation_plan.json`** — công việc cần làm, phụ thuộc, thành phần tái sử dụng hoặc xây mới, đầu ra và tiêu chí nghiệm thu.
3. **`evaluation_plan.json`** — tình huống thử, dữ liệu đầu vào, kết quả mong đợi, tiêu chí đạt và cách đo.
4. **`design_report.md`** — giải thích thiết kế cho người đọc, bằng chứng, giả định, quyết định và vấn đề còn mở.

Các artifact cần liên kết yêu cầu → quyết định thiết kế → task triển khai → tiêu chí kiểm thử bằng ID. JSON hợp lệ chỉ chứng minh cấu trúc hợp lệ; độ đúng của nội dung vẫn cần đối chiếu bằng chứng và đánh giá nghiệp vụ.

## 6. Ví dụ: thiết kế agent hỏi đáp tài liệu

**Yêu cầu đầu vào:** “Tôi cần một agent đọc tài liệu khóa học, trả lời câu hỏi bằng tiếng Việt và dẫn nguồn từ tài liệu.”

Đây là ví dụ minh họa đầu ra mong đợi, chưa phải kết quả chạy của hệ thống.

Agent thiết kế trước hết cần xác định định dạng tài liệu, quy mô dữ liệu, nguồn được phép truy cập và yêu cầu lưu trữ. Nếu chưa có câu trả lời, các lựa chọn liên quan được ghi là giả định hoặc câu hỏi mở.

| Khía cạnh | Thiết kế mục tiêu dự kiến |
|---|---|
| Goals | Trả lời dựa trên tài liệu được cấp; chỉ rõ khi không đủ bằng chứng |
| Actions | Tìm đoạn liên quan, đọc đoạn gốc và kiểm tra nguồn trích dẫn |
| Memory | Câu hỏi, ngữ cảnh hội thoại cần thiết và các đoạn đã truy xuất |
| Environment | Kho tài liệu được phép đọc; không tự tìm nguồn ngoài phạm vi |
| Workflow | Nhận câu hỏi → truy xuất → đánh giá bằng chứng → soạn câu trả lời → kiểm tra trích dẫn |
| Điều kiện dừng | Có câu trả lời đã kiểm tra, không đủ bằng chứng, hoặc hết ngân sách truy xuất |

Kế hoạch triển khai có thể bắt đầu bằng việc kiểm kê baseline, sau đó xây bộ nạp tài liệu nếu thiếu, bổ sung tool truy xuất, ghép agent và kiểm thử. Các lựa chọn như tìm kiếm từ khóa hay tìm kiếm ngữ nghĩa cần dựa trên đặc điểm dữ liệu và kết quả thử nghiệm.

Các tình huống nghiệm thu phải bao gồm câu hỏi có đáp án trong tài liệu, câu hỏi ngoài phạm vi, nguồn mâu thuẫn và tool đọc tài liệu bị lỗi. Tiêu chí không chỉ là “có trả lời”: trích dẫn phải trỏ tới đoạn tồn tại và thực sự hỗ trợ nội dung trả lời.

## 7. Vai trò của Jupyter/Colab notebook

Notebook dự kiến là nơi chạy và quan sát một phiên thiết kế hoàn chỉnh: nhập yêu cầu, cấu hình model và ngân sách, xem hành động cùng kết quả tool, theo dõi state, kiểm tra rồi xuất artifact.

Logic runtime, tool, capability và schema sẽ nằm trong các module Python của `Agent_Builder/`. Notebook import các module đó để cùng một baseline có thể phục vụ thử nghiệm và các ứng dụng khác.

Notebook cũng là nơi so sánh các cấu hình trên cùng bộ yêu cầu: agent không có planning bổ sung, agent có kế hoạch ban đầu, và agent có planning kèm progress tracking. Cần giữ điều kiện thử nhất quán, ghi cấu hình model và đo nhiều lượt khi cần đánh giá độ biến thiên.

Các chỉ số dự kiến gồm độ đầy đủ của đặc tả, tỷ lệ tham chiếu baseline có bằng chứng, lỗi hợp đồng tool, task có thể triển khai, số lượt gọi, token và thời gian. Đây là cách kiểm chứng lợi ích của kiến trúc, không giả định trước rằng một cấu hình sẽ thắng.

## 8. Tiêu chí cho phiên bản đầu tiên

Phiên bản đầu tiên đạt yêu cầu khi một notebook chạy từ kernel sạch có thể:

- Nhận một yêu cầu mẫu và đọc được danh mục baseline thực tế.
- Tạo đặc tả có mục tiêu, tool, state, workflow, xử lý lỗi và điều kiện dừng.
- Phân biệt phần tái sử dụng với phần cần triển khai, kèm nguồn đối chiếu.
- Xuất backlog có phụ thuộc và tiêu chí nghiệm thu cho từng task.
- Cập nhật kế hoạch khi phát hiện một thành phần dự kiến chưa tồn tại.
- Phát hiện thiết kế thiếu thông tin, tham chiếu sai hoặc vượt ngân sách và trả trạng thái phù hợp.
- Xuất các artifact vượt qua kiểm tra schema và kiểm tra tính nhất quán giữa các ID.

Các kiểm tra bằng code là bắt buộc cho cấu trúc và ràng buộc xác định được. Đánh giá của model hỗ trợ kiểm tra ý nghĩa; người dùng vẫn cần xem xét những lựa chọn nghiệp vụ chưa thể tự động xác nhận. Nghiệm thu luồng thiết kế và nghiệm thu agent mục tiêu là hai mốc riêng.

## 9. Hiện trạng và bước triển khai tiếp theo

Repo hiện có README kiến trúc này và thư mục `Agent_Builder/` dành cho implementation. Chưa có hướng dẫn cài đặt hoặc nút chạy Colab vì chưa có phần mềm chạy được để kiểm chứng các hướng dẫn đó.

Thứ tự triển khai dự kiến:

1. Định nghĩa schema yêu cầu, state, đặc tả và tiêu chí kiểm tra artifact.
2. Xây baseline Python tối thiểu theo GAME, gồm agent loop, tool registry, memory, environment và giới hạn thực thi.
3. Thêm công cụ khảo sát baseline và capability phục vụ planning, progress tracking.
4. Tạo agent thiết kế đầu tiên và notebook chạy xuyên suốt một ví dụ.
5. Đánh giá kết quả, đo chi phí và xác định liệu cần tách thành nhiều agent.
6. Sau khi luồng thiết kế đạt yêu cầu, mở rộng sang sinh code và kiểm thử agent mục tiêu.

## 10. Cơ sở kiến thức

Thiết kế được tổng hợp từ nội dung đang học về AI agents bằng Python và kiến trúc AI agents của Vanderbilt: agent loop, GAME, quản lý tool, self-prompting, MATE, giao tiếp giữa agent, dependency injection, capability, planning và theo dõi tiến độ.

Mô hình ba tầng, hợp đồng artifact và tiêu chí nghiệm thu trong README là đề xuất áp dụng cho dự án này. Tài liệu học tập trong workspace được loại khỏi Git; repo public cần tự giải thích được kiến trúc và không phụ thuộc vào bản sao tài liệu đó để hoạt động.
