# TCP Tahoe và Reno: mô phỏng điều khiển tắc nghẽn

Mô phỏng gói tin ở tầng ứng dụng bằng bộ lập lịch sự kiện rời rạc. `cwnd` được điều khiển trong chương trình nên không bị trộn với cơ chế congestion control của TCP kernel. Mô hình có ACK tích lũy, truyền lại theo timeout, Fast Retransmit, Tahoe và Fast Recovery của Reno.

## Thiết kế

- `ccsim/protocol.py`: receiver giữ các segment đến sai thứ tự và phát ACK tích lũy, trỏ tới sequence đầu tiên còn thiếu.
- `ccsim/channel.py`: kênh một chiều đối xứng áp dụng trễ, jitter và mất DATA/ACK có seed; các kịch bản mất gói đơn/cụm chỉ làm rơi lần truyền đầu.
- `ccsim/congestion.py`: lõi Tahoe/Reno quản lý `cwnd`, `ssthresh`, duplicate ACK, Fast Retransmit và phản ứng timeout.
- `ccsim/simulator.py`: bộ lập lịch sự kiện rời rạc kết nối sender, receiver, kênh và bộ điều khiển; thời gian mô phỏng không phụ thuộc thời gian thực.
- `NETWORK.md`: khung phân tích request HTTP, Docker và Cloud; các output/capture cần được thu thập thực tế trước khi nộp.
- `docs/architecture.svg`: sơ đồ luồng browser, service và lõi mô phỏng.
- `docs/demo-script.md`: lịch trình demo 10 phút và số liệu chuẩn để đối chiếu.
- `docs/self-assessment-template.md`: mẫu tự đánh giá; mỗi thành viên cần tự hoàn thiện theo đóng góp thật.

Tahoe sau ba duplicate ACK đặt `ssthresh=max(cwnd/2, 2)` và `cwnd=1`, rồi tiếp tục Slow Start khi ACK mới đến. Timeout cũng khởi động lại cửa sổ ở 1 segment. Reno dùng chung quy tắc timeout nhưng giữ Fast Recovery sau Fast Retransmit.

## Yêu cầu

- Python 3.10 trở lên
- Docker Desktop nếu chạy bằng container
- `matplotlib` để xuất biểu đồ

## Cài đặt và kiểm thử

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

## Chạy demo

### Demo cloud

- Ứng dụng: <https://tcp-tahoe-reno-demo.onrender.com>
- Health check: <https://tcp-tahoe-reno-demo.onrender.com/health>
- OpenAPI: <https://tcp-tahoe-reno-demo.onrender.com/docs>

Service đang dùng Render Free; có thể sleep khi không hoạt động và request đầu sau thời gian idle có thể chậm. URL được xác minh bằng health check và POST mô phỏng thành công ngày 2026-12-23.

### Chạy ứng dụng web trên Windows

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn ccsim.web:app --host 127.0.0.1 --port 8000
```

Mở <http://localhost:8000>. Trang cho phép chạy riêng Tahoe/Reno hoặc so sánh cả hai, chọn kịch bản và xem chỉ số, đồ thị `cwnd`/`ssthresh` cùng nhật ký sự kiện. Tài liệu API tự sinh ở <http://localhost:8000/docs>; health check ở <http://localhost:8000/health>.

API dùng trường `packet_count` trong JSON (CLI dùng tùy chọn `--packets`); giới hạn web là 1–500 segment. Ví dụ request:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/simulate -H "Content-Type: application/json" -d '{"algorithm":"compare","scenario":"single-loss","packet_count":100,"seed":7}'
```

### Chạy bằng Docker Compose

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Mở <http://localhost:8080>. Dừng bằng `Ctrl+C`, hoặc chạy `docker compose down`. Có thể đổi cổng máy host bằng biến môi trường `HOST_PORT`, ví dụ `$env:HOST_PORT=8090; docker compose up --build`.

### API

- `GET /health`: health check, trả `{"status":"ok"}`.
- `POST /api/simulate`: nhận cấu hình JSON; `algorithm` nhận `tahoe`, `reno` hoặc `compare`, `scenario` nhận `clean`, `single-loss`, `burst-loss` hoặc `random`.
- `GET /docs`: OpenAPI/Swagger UI.

Các tham số có giới hạn đầu vào để tránh yêu cầu tạo mô phỏng quá lớn. Giao diện và API được phục vụ cùng một origin nên demo cục bộ không cần cấu hình CORS.

### Triển khai lên Render

Mã nguồn được lưu tại <https://github.com/phuongdang01/tcp-tahoe-reno-simulator>. Tạo Web Service từ repository, chọn Docker và để Render đọc cấu hình `render.yaml`. Blueprint chọn `plan: free`; cần kiểm tra giới hạn và chính sách hiện hành của Render trước buổi demo. Gói miễn phí có thể sleep khi idle/cold start và tài nguyên hạn chế. Health check là `/health`; ứng dụng tự lắng nghe cổng do nền tảng cấp qua biến `PORT`. Không cần khai báo secret cho mô hình mô phỏng. Service demo hiện chạy tại <https://tcp-tahoe-reno-demo.onrender.com>; health check tại <https://tcp-tahoe-reno-demo.onrender.com/health>. URL đã được kiểm tra bằng request thật ngày 2026-12-23. Cập nhật sau này được đồng bộ từ Blueprint và có thể thay đổi tài nguyên/chi phí; giữ `plan: free` nếu không chủ định nâng cấp.

Chạy một lượt Reno, mất một gói có chủ đích:

```bash
python -m ccsim run --algorithm reno --scenario single-loss --out results/reno_single-loss.csv
```

Chạy Tahoe/Reno trên cùng các kịch bản, seed và tham số, rồi xuất CSV tổng hợp và đồ thị:

```bash
python -m ccsim benchmark --packets 100 --seed 7 --out-dir results
```

Kịch bản mặc định: `clean`, `single-loss`, `burst-loss`. Thêm kênh mất gói ngẫu nhiên tái lập bằng seed:

```bash
python -m ccsim benchmark --scenarios random --loss 0.08 --ack-loss 0.01 --seed 7 --out-dir results/random
```

CSV sự kiện dùng các cột `time_ms,proto,event,seq,ack,cwnd,ssthresh,in_flight`. Mỗi lần benchmark tạo `summary.csv`, các CSV chi tiết và `plots/<scenario>_cwnd.png`. Goodput được tính bằng payload hoàn tất chia thời gian mô phỏng.

## Quy ước mô hình

- `seq` và ACK là số thứ tự gói; ACK tích lũy trỏ tới gói kế tiếp đang chờ.
- `cwnd` tính theo segment; Slow Start tăng 1 segment cho mỗi segment được ACK, Congestion Avoidance tăng `1/cwnd` cho mỗi ACK.
- Sau 3 duplicate ACK, Tahoe giảm `ssthresh` còn tối thiểu 2 rồi đặt `cwnd=1`; Reno truyền lại nhanh và đặt `cwnd=ssthresh+3`. ACK mới đưa Reno về `cwnd=ssthresh`.
- Timeout ở cả hai thuật toán đặt `ssthresh=max(cwnd/2, 2)` và `cwnd=1`.
- Kênh trễ một chiều đối xứng; kịch bản single/burst mất gói ở lần truyền đầu của các sequence đã định. `random` dùng seed để tái lập mất DATA/ACK và jitter.

Đây là mô hình phục vụ so sánh thuật toán, không phải triển khai TCP trên raw socket và không mô phỏng đầy đủ TCP kernel (SACK, delayed ACK, NewReno, receive window, kiểm soát tắc nghẽn của hệ điều hành).

## Luồng dữ liệu trong demo web

Trình duyệt gửi cấu hình mô phỏng bằng HTTP `POST /api/simulate` tới FastAPI. API kiểm tra giới hạn tham số, chạy lõi sự kiện rời rạc cho một hoặc cả hai thuật toán, rồi trả JSON gồm chỉ số và các dòng sự kiện. JavaScript trên trình duyệt dựng đồ thị và bảng log từ JSON đó. Trong Compose, cổng 8080 của máy host được ánh xạ tới cổng 8000 trong container; API lắng nghe `0.0.0.0:8000`. Đây là lưu lượng HTTP mô phỏng ở tầng ứng dụng, khác với các gói TCP đang được thuật toán mô hình hóa.

## Báo cáo và demo

Khung nội dung báo cáo ở [docs/report.md](docs/report.md). Demo ngắn: mở web app, chạy clean để giải thích Slow Start/Congestion Avoidance, single-loss để so sánh Fast Retransmit của Tahoe/Reno, rồi burst-loss để giải thích timeout và truyền lại. Chạy kiểm thử bằng:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```