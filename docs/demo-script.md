# Kịch bản demo bảo vệ — TCP Tahoe và Reno (10 phút)

## Trước buổi demo

- Khởi động ứng dụng local hoặc mở URL Render đã được kiểm tra; nếu demo cloud, mở URL trước vài phút để tránh cold start.
- Mở sẵn sơ đồ [architecture.svg](./architecture.svg), trang `/docs`, [summary.csv](../results/summary.csv) và ba hình trong `results/plots/`.
- Kiểm tra `/health`, chạy unit test và chuẩn bị phương án local nếu Internet/cloud lỗi.
- Đặt trình duyệt ở trang demo, giữ sẵn terminal để gọi API/curl khi cần.

## Lịch trình

### 0:00–1:00 — Mục tiêu và kiến trúc

Giới thiệu vấn đề: quan sát cách TCP congestion control phản ứng với mất gói. Chỉ vào sơ đồ và mô tả luồng: browser → HTTP(S) → một service FastAPI (phục vụ cả giao diện và API) → bộ mô phỏng sự kiện rời rạc → JSON → browser. UI và API cùng origin nên luồng hiện tại không cần CORS. Nhấn mạnh HTTP/TCP giữa browser và server là kết nối thật; DATA/ACK của Tahoe/Reno trong mô hình là sự kiện nội bộ, không phải gói TCP kernel.

### 1:00–2:00 — Cấu hình demo

Mở giao diện, chọn `So sánh Tahoe & Reno`, seed `7`, 100 segment. Nêu các tham số mặc định: MSS 1000 byte, one-way delay 50 ms, RTO 500 ms. Giải thích kết quả có thể tái lập với cùng seed/cấu hình.

### 2:00–3:30 — Kênh sạch

Chọn `Kênh sạch` rồi chạy. Chỉ vào đồ thị:

- Slow Start: mỗi ACK mới tăng `cwnd` một segment.
- Khi `cwnd >= ssthresh`, Congestion Avoidance tăng khoảng `1/cwnd` mỗi ACK.
- Không có truyền lại và timeout.

Kết quả chuẩn: completion 900 ms, goodput 0.8889 Mbit/s, 0 retransmission, 0 timeout cho mỗi thuật toán.

### 3:30–5:30 — Mất một gói

Chọn `Mất một gói`. Dùng bảng sự kiện để tìm ba duplicate ACK và `Fast Retransmit`. So sánh:

- Tahoe đặt `cwnd=1`, bắt đầu Slow Start lại.
- Reno đặt `cwnd=ssthresh+3`, vào Fast Recovery; ACK mới đưa Reno về `ssthresh`.

Kết quả chuẩn: completion 1500 ms, goodput 0.5333 Mbit/s, 1 retransmission, 0 timeout cho mỗi thuật toán. Giải thích vì sao số tổng hợp có thể bằng nhau nhưng đường `cwnd` khác nhau.

### 5:30–7:00 — Mất cụm

Chọn `Mất cụm gói`. Tìm các sự kiện `timeout` và `retransmit`. Giải thích khi không đủ duplicate ACK, sender đợi RTO; cả hai thuật toán đều đặt `ssthresh=max(cwnd/2,2)` và `cwnd=1`, nên Reno không còn lợi thế Fast Recovery.

Kết quả chuẩn: completion 2800 ms, goodput 0.2857 Mbit/s, 3 retransmission, 2 timeout cho mỗi thuật toán.

### 7:00–8:00 — API và kiểm thử

Mở `/docs`, giới thiệu `GET /health` và `POST /api/simulate`. Có thể gửi JSON hợp lệ và một giá trị vượt giới hạn để minh họa phản hồi `422`. Nêu số test đang đạt thực tế tại thời điểm trình bày; không đọc số test cũ nếu test suite đã thay đổi.

### 8:00–9:00 — Phân tích mạng

Mở `NETWORK.md` và sơ đồ. Giải thích ứng dụng là một service cùng origin: trình duyệt gọi API của cùng ứng dụng; không có frontend/backend tách rời hoặc cấu hình CORS trong luồng demo. Chỉ trình bày bằng chứng mạng đã thu thập thật, như HTTP request/response local, thông tin Docker network và DNS/TLS của URL Render. Phân biệt traffic thật với sự kiện giả lập; không trình bày capture hoặc phép đo chưa thực hiện như thể đã có.

### 9:00–10:00 — Giới hạn và kết luận

Nêu hạn chế: mô hình tầng ứng dụng; chưa có SACK, delayed ACK, NewReno, receive window, kernel congestion control; chưa đại diện trực tiếp hiệu năng mạng thực. Hướng mở rộng: thêm hàng đợi router, mô phỏng RTT/ACK policy phong phú hơn hoặc truyền qua UDP socket/proxy có gây mất gói. Trả lời câu hỏi và mời giảng viên chọn kịch bản.

## Số liệu chuẩn để đối chiếu

Số liệu này áp dụng cho `--packets 100 --seed 7`, MSS 1000 byte, trễ một chiều 50 ms và RTO 500 ms; đối chiếu lại với `results/summary.csv` của lần chạy nộp:

| Kịch bản | Thuật toán | Thời gian (ms) | Goodput (Mbit/s) | Truyền lại | Timeout |
|---|---|---:|---:|---:|---:|
| Clean | Tahoe / Reno | 900 | 0.8889 | 0 | 0 |
| Single loss | Tahoe / Reno | 1500 | 0.5333 | 1 | 0 |
| Burst loss | Tahoe / Reno | 2800 | 0.2857 | 3 | 2 |
