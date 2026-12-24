# Mô phỏng TCP Tahoe và Reno (đề 6)

Đề tài 6 - Học phần Mạng máy tính

Ứng dụng web mô phỏng cách TCP Tahoe và Reno điều khiển cửa sổ tắc nghẽn khi mất gói và timeout. Đây là mô phỏng ở tầng ứng dụng bằng bộ lập lịch sự kiện rời rạc, không thay đổi TCP của hệ điều hành.

- Demo: <https://tcp-tahoe-reno-demo.onrender.com>
- Health check: <https://tcp-tahoe-reno-demo.onrender.com/health>
- Mã nguồn: <https://github.com/phuongdang01/tcp-tahoe-reno-simulator>

![Giao diện ứng dụng](docs/screenshot.png)

Ảnh giao diện các kịch bản: [kênh sạch](docs/screenshot-clean.png), [mất cụm gói](docs/screenshot-burst-loss.png), [mất ngẫu nhiên](docs/screenshot-random-loss.png).

## Kiến trúc

Trình duyệt → HTTP(S) → FastAPI/Uvicorn → `ccsim` → JSON → trình duyệt. Giao diện và API nằm trong một container, cùng origin nên không cần CORS.

![Sơ đồ kiến trúc](docs/architecture.svg)

## Chạy bằng Docker

Cần Docker Desktop đang chạy (Windows: WSL2 và bật WSL Integration). Tại thư mục dự án:

```bash
docker compose up --build -d     # build và chạy nền
docker compose ps                # trạng thái, chờ (healthy)
docker compose logs -f           # xem log, Ctrl+C để thoát
docker compose down              # dừng và xóa container
docker compose down --rmi local  # xóa thêm image của dự án
```

Mở <http://localhost:8080>. Muốn đổi cổng, chép `.env.example` thành `.env` và sửa `HOST_PORT`.

## Chạy bằng Python

Cần Python 3.10 trở lên. Trong PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn ccsim.web:app --host 127.0.0.1 --port 8000
```

Mở <http://localhost:8000>.

## API

| Endpoint | Chức năng |
|---|---|
| `GET /health` | Trả `{"status":"ok"}` |
| `POST /api/simulate` | Chạy mô phỏng |
| `GET /docs` | Tài liệu OpenAPI |

`algorithm`: `tahoe`, `reno`, `compare`. `scenario`: `clean`, `single-loss`, `burst-loss`, `random`.

Ví dụ trong PowerShell (chạy bằng Docker thì đổi cổng `8000` thành `8080`):

```powershell
$body = '{"algorithm":"compare","scenario":"single-loss","packet_count":100,"seed":7}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/simulate -ContentType "application/json" -Body $body
```

## Kiểm thử và benchmark

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m ccsim benchmark --packets 100 --seed 7 --out-dir results
```

## Mô hình

- Slow Start: mỗi ACK mới tăng `cwnd` 1 segment. Congestion Avoidance: tăng `1/cwnd`.
- 3 duplicate ACK: Tahoe đặt `cwnd=1`; Reno đặt `cwnd=ssthresh+3`, vào Fast Recovery, có ACK mới thì `cwnd=ssthresh`.
- Timeout: cả hai đặt `ssthresh=max(cwnd/2, 2)`, `cwnd=1`.

## Triển khai trên Render

1. Tạo **Web Service**, kết nối repo GitHub, chọn nhánh `master`, môi trường **Docker**, gói **Free**.
2. Biến môi trường: ứng dụng đọc `PORT` do Render cấp. Không cần secret.
3. Đặt **Health Check Path** là `/health`.
4. Bật **Auto-Deploy** để mỗi lần push lên `master` thì triển khai lại.

**Quay lại bản cũ:** trong dashboard, mở danh sách deploy của service, chọn một bản chạy tốt và bấm **Rollback**. Gói Free chỉ quay lại được 2 bản gần nhất. Cách khác là `git revert <commit>` rồi push.

## Giới hạn

- `packet_count` từ 1 đến 500; `data_loss_probability` và `ack_loss_probability` từ 0 đến 0.5. Ngoài khoảng trả `422`.
- Render Free có CPU và bộ nhớ nhỏ (0.1 CPU, 512 MB RAM), ngủ sau 15 phút không có request. Khởi động lại có thể mất khoảng 1 phút; một lần đo ngày 2026-12-24 gặp `502`, sau đó chờ khoảng 17 giây.
- Không lưu dữ liệu lâu dài trên server.
- Mô hình chưa có SACK, delayed ACK, NewReno, receive window; kết quả không đại diện cho TCP của kernel.

## Hướng cải tiến

- Thêm delayed ACK, NewReno, SACK và receive window.
- Mô phỏng hàng đợi router và RTT biến thiên.
- Truyền thật qua socket UDP với proxy gây mất gói.

## Tài liệu

- [NETWORK.md](NETWORK.md) - phân tích mạng và bằng chứng.
- [docs/demo-script.md](docs/demo-script.md) - kịch bản bảo vệ.
- [results/summary.csv](results/summary.csv) - kết quả benchmark.

## Sử dụng công cụ AI

Dự án có sử dụng công cụ AI (Claude, Gemini) để hỗ trợ cài đặt Docker/WSL, kiểm tra kết quả và soạn tài liệu (`README.md`, `NETWORK.md`, sơ đồ kiến trúc).