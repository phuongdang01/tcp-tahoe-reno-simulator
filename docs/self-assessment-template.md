# Tự đánh giá cá nhân

**Họ tên / mã sinh viên:** [tự điền]

Em thực hiện đồ án TCP Tahoe và Reno theo hình thức cá nhân, tự chịu trách nhiệm về việc hoàn thiện và kiểm tra sản phẩm. Phạm vi công việc gồm lõi mô phỏng sự kiện rời rạc cho Tahoe/Reno, API và giao diện web, kiểm thử, đóng gói Docker, triển khai Render, benchmark và tài liệu hướng dẫn. Các phần có thể đối chiếu gồm mã nguồn trong `ccsim/` và `web/`, kiểm thử trong `tests/`, cấu hình Docker/Render, kết quả trong `results/`, cùng `README.md`, `NETWORK.md` và sơ đồ kiến trúc.

Khó khăn kỹ thuật đáng kể là chuẩn bị môi trường Docker trên Windows khi WSL2 chưa hoạt động, sau đó xử lý lần build đầu bị lỗi tải dependency. Em đã bật virtualization và các Windows features cần thiết, chạy Docker Desktop/WSL, build lại image thành công và khởi động ứng dụng bằng Docker Compose. Em kiểm tra `/health` nhận `{"status":"ok"}` và API local trả phản hồi thành công cho cấu hình hợp lệ, đồng thời trả HTTP 422 khi `packet_count` vượt giới hạn.

Qua đồ án, em hiểu rõ hơn về Slow Start, Congestion Avoidance, ACK tích lũy, Fast Retransmit, phản ứng Fast Recovery của Reno, cách Tahoe giảm `cwnd`, và việc cả hai thuật toán quay lại `cwnd = 1` khi timeout. Em cũng phân biệt được các sự kiện gói tin bên trong mô phỏng với lưu lượng HTTP/TCP thật giữa trình duyệt và ứng dụng.

Giới hạn còn lại là các packet capture gốc chỉ được lưu cục bộ, chưa công khai vì chứa định danh request và thông tin IP/MAC của mạng nội bộ. Phép đo sau idle có dấu hiệu phù hợp với cold start nhưng chưa xác nhận tuyệt đối service đã spin down. Nếu có thêm thời gian, em sẽ tiếp tục đo cold-vs-warm có kiểm soát và chạy lại toàn bộ unit tests trước khi nộp.

**Phân chia công việc:** Không áp dụng — đây là đồ án cá nhân.

**Công cụ AI:** Em có sử dụng trợ lý AI để hỗ trợ triển khai/chỉnh sửa mã nguồn, giải thích lỗi môi trường và Docker, cũng như soạn thảo tài liệu. Em kiểm tra lại sản phẩm bằng cách chạy unit tests, benchmark, build/chạy Docker Compose, gọi health check và thử API với dữ liệu hợp lệ cũng như vượt giới hạn.
