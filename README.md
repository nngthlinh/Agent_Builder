# Agent Builder

Agent Builder là nền tảng Python để xây dựng và chạy các nhóm AI agent chuyên thiết kế agent khác.

## Từ yêu cầu đến bản thiết kế

Người dùng mô tả công việc cần tự động hóa. Nhóm thiết kế xác định dữ liệu đầu vào, công cụ cần dùng và cách kiểm tra kết quả. Đầu ra gồm đặc tả agent, kế hoạch triển khai và tiêu chí nghiệm thu.

Ví dụ, với yêu cầu “trả lời câu hỏi bằng tiếng Việt từ tài liệu khóa học”, bản thiết kế cần nêu cách tìm đoạn tài liệu liên quan, dẫn nguồn và xử lý câu hỏi khi thiếu bằng chứng.

## Ba tầng của hệ thống

- **Agent Builder** cung cấp vòng lặp thực thi, bộ nhớ và công cụ để chạy các agent.
- **Nhóm thiết kế** phân tích yêu cầu, xem xét những thành phần có thể tái sử dụng, lập và rà soát bản thiết kế.
- **Agent mục tiêu** thực hiện công việc người dùng yêu cầu sau khi được triển khai. Trong ví dụ trên, đây là agent hỏi đáp tài liệu.

## Bắt đầu từ đâu?

1. Đọc [ví dụ thiết kế agent phân tích CV](examples/parse/cv_analyzer_nvidia.py) để xem cách mô tả nhiệm vụ, chọn mô hình và chạy nhóm chuyên gia.
2. Xem [cách tổ chức nhóm chuyên gia](Agent_Builder/experts.py) để hiểu trách nhiệm của từng vai trò.
3. Xem [vòng lặp thực thi](Agent_Builder/core.py) để hiểu cách nền tảng chạy agent.
