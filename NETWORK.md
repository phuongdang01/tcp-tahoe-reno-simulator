# NETWORK.md — Phân tích mạng cho TCP Tahoe & Reno

Tài liệu này ghi nhận đường đi của request web thực tế và phân biệt nó với các sự kiện TCP được mô phỏng trong `ccsim`. Điền output và ảnh chụp tại các mục bằng chứng trước khi nộp; không xem nội dung hướng dẫn/lệnh mẫu là bằng chứng đã đo.

## Kiến trúc đang triển khai

Web UI và FastAPI được phục vụ từ **cùng một tiến trình/container** (`tcp-lab`), cùng origin. Trên máy local, Compose publish `HOST_PORT` (mặc định 8080) tới cổng 8000 trong container. Trên Render, proxy HTTPS của nền tảng chuyển request tới cổng được truyền qua `PORT`.

Trình duyệt gửi `POST /api/simulate` qua HTTP(S). FastAPI chuyển JSON thành `SimulationConfig`, rồi chạy bộ lập lịch sự kiện rời rạc trong tiến trình. Các gói DATA, ACK, mất gói và timer trong mô hình là **sự kiện dữ liệu nội bộ**, không phải các TCP segment thực được đưa lên mạng. Không có service frontend/backend tách rời, Nginx hay Docker DNS giữa hai service trong cấu hình hiện tại.

## Tuần 1: Web app mô phỏng, API và HTTP

### Câu 1 — HTTP request và cổng lắng nghe

Chạy server local:

```powershell
.\.venv\Scripts\python.exe -m uvicorn ccsim.web:app --host 127.0.0.1 --port 8000
```

Trong terminal khác, gọi API (tên trường đúng là `packet_count`, không phải `packets`):

```powershell
curl.exe -v -X POST http://127.0.0.1:8000/api/simulate `
  -H "Content-Type: application/json" `
  -d '{"algorithm":"compare","scenario":"single-loss","packet_count":100,"seed":7}'
```

Kiểm tra cổng trên Windows:

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen
```

Hoặc trong Linux/WSL:

```bash
ss -ltnp | grep ':8000'
```

Giải thích: request line là `POST /api/simulate HTTP/1.1`; body JSON nên dùng `Content-Type: application/json`, không phải multipart. `Content-Length` là số byte của body được gửi; ghi giá trị thực tế từ `curl -v`. Request hợp lệ trả `200`; dữ liệu sai kiểu hoặc vượt giới hạn Pydantic trả `422`. `127.0.0.1` chỉ nhận kết nối loopback; để container/cloud nhận request từ ngoài container, Uvicorn bind `0.0.0.0`.

**Bằng chứng thực tế cần thêm:** dán output `curl -v` và `Get-NetTCPConnection`/`ss -ltnp`; ẩn thông tin nhạy cảm nếu có.

### Câu 2 — Origin và CORS

Origin gồm scheme, host và port. Ví dụ `http://localhost:5173` và `http://localhost:8000` là hai origin do khác port. Tuy nhiên app hiện tại phục vụ cả UI lẫn API tại cùng origin `http://localhost:8000` (hoặc `http://localhost:8080` qua Compose), vì vậy browser không cần CORS cho luồng mặc định. Chưa có frontend dev server riêng hoặc cấu hình CORS để thử nghiệm tắt/bật.

**Bằng chứng:** nếu giảng viên yêu cầu thí nghiệm CORS tách origin, cần dựng UI ở origin riêng, cấu hình backend cho phép đúng origin, rồi ghi nhận request preflight và kết quả trong DevTools. Không áp dụng mô tả này cho cấu hình same-origin đang chạy.

### Câu 3 — Kiểm tra đầu vào và mã lỗi

```powershell
curl.exe -i -X POST http://127.0.0.1:8000/api/simulate `
  -H "Content-Type: application/json" `
  -d '{"algorithm":"compare","scenario":"single-loss","packet_count":999999,"seed":7}'
```

`packet_count` hợp lệ từ 1 đến 500. Giá trị trên ngưỡng trả `422 Unprocessable Entity` kèm JSON mô tả lỗi validation; đây là phản hồi FastAPI/Pydantic, không làm dừng server.

**Bằng chứng thực tế cần thêm:** output `curl.exe -i` cho request lỗi và một request hợp lệ.

### Câu 4 — Thời gian truyền và thời gian xử lý

20 MB theo đơn vị thập phân tương đương 160 Mbit: lý tưởng mất 16 giây ở 10 Mbit/s hoặc 1.6 giây ở 100 Mbit/s, chưa tính protocol overhead và độ trễ. API mô phỏng không upload file 20 MB; request chỉ chứa cấu hình JSON nhỏ. Thời gian chạy mô phỏng cần đo riêng, không suy ra từ thời gian upload video trong tài liệu tham khảo.

**Bằng chứng thực tế cần thêm:** đo request `/api/simulate` bằng DevTools hoặc `curl`, ghi cấu hình mô phỏng, thời gian request và môi trường đo.

## Tuần 2: Docker và Compose

### Câu 5 — Docker network

Khởi chạy và xem container:

```powershell
docker compose up --build -d
docker compose ps
docker network ls
docker network inspect <ten-project>_default
```

Compose hiện chỉ khai báo một service `tcp-lab`. Ghi lại subnet, gateway và IP container từ output thật. Nếu thuộc RFC 1918, giải thích đây là mạng private của bridge host; các host khác nhau có thể tái sử dụng dải IP vì chúng ở các mạng riêng biệt và được NAT/route độc lập.

**Bằng chứng thực tế cần thêm:** output `docker compose ps` và `docker network inspect`. Docker chưa được xác minh trong môi trường phát triển hiện tại.

### Câu 6 — DNS nội bộ Docker

Không có service riêng tên `frontend` và `backend` trong Compose hiện tại, nên lệnh phân giải `backend` từ container frontend **không áp dụng**. Nếu cần minh họa DNS nội bộ, phải bổ sung kiến trúc nhiều service trước, không giả lập output.

Trong cấu hình hiện tại, kiểm tra container:

```powershell
docker compose exec tcp-lab python -c "import socket; print(socket.gethostbyname('localhost'))"
docker compose exec tcp-lab python -c "from urllib.request import urlopen; print(urlopen('http://127.0.0.1:8000/health').read().decode())"
```

`localhost` trong container trỏ về chính container đó.

### Câu 7 — JavaScript và reverse proxy

HTML/CSS/JavaScript được tải về và chạy trong trình duyệt người dùng. Compose hiện không dùng Nginx; Uvicorn/FastAPI phục vụ trực tiếp UI tĩnh và API cùng origin. Vì vậy không có proxy route riêng `/api/` tới service backend khác và không phát sinh CORS ở luồng mặc định.

### Câu 8 — Publish port, NAT và bind address

Compose ánh xạ `${HOST_PORT:-8080}:8000`. Trên Linux, có thể xem luật NAT bằng:

```bash
docker compose ps
sudo iptables -t nat -L -n -v
```

Docker Desktop trên Windows dùng lớp mạng ảo của Docker Desktop; không nhất thiết thấy cùng luật iptables trên host Windows. Container phải bind `0.0.0.0:8000`; bind `127.0.0.1:8000` chỉ nhận kết nối loopback nội bộ container, nên publish port/health check từ bên ngoài container có thể thất bại.

**Bằng chứng thực tế cần thêm:** output `docker compose ps`, kiểm tra listener bên trong container và luật NAT trên nền tảng Linux nếu dùng Linux.

### Câu 9 — Bắt gói Docker Bridge

Trên Linux có thể tìm bridge rồi bắt gói trong lúc chạy mô phỏng:

```bash
docker network inspect <ten-project>_default
ip link
sudo tcpdump -i br-<bridge-id> -w network/week2.pcapng 'tcp port 8000'
```

Lọc trong Wireshark bằng `tcp.port == 8000`. Có thể quan sát kết nối TCP giữa client/proxy và container; nếu không mã hóa trên bridge, HTTP request/response có thể đọc được. Đây là request HTTP thật từ browser tới API. Nó không phải các DATA/ACK TCP segment giả lập trong `ccsim`.

**Bằng chứng:** lưu capture thật tại `network/week2.pcapng`, kèm ảnh Wireshark đã lọc. Chưa có file capture trong repo.

## Tuần 3: Cloud, TLS và phân tích mạng

### Câu 10 — DNS công khai

Sau khi deploy thành công, thay `<service>.onrender.com` bằng hostname thực:

```bash
dig <service>.onrender.com A
dig <service>.onrender.com CNAME
```

Ghi record, TTL và thời điểm đo. IP public thường thuộc edge/proxy của nền tảng chứ không phải IP private của container; chỉ kết luận sau khi kiểm tra kết quả DNS/ASN thực tế.

**Bằng chứng thực tế cần thêm:** URL Render, output `dig` và thông tin xác định IP.

### Câu 11 — TLS và ALPN

```bash
curl -v https://<service>.onrender.com/health
```

Ghi phiên bản TLS, cipher, chứng chỉ/CA, thời hạn và ALPN đúng như output. Với kết nối mới thông thường, TCP handshake tốn khoảng 1 RTT và TLS 1.3 handshake thêm khoảng 1 RTT trước HTTP; session resumption, TLS early data và cách đo có thể làm thay đổi diễn giải. Không ghi giá trị dự kiến thay cho output thực.

### Câu 12 — CORS trên Cloud

Nếu UI và API cùng được phục vụ bởi một Web Service/hostname như thiết kế hiện tại, browser dùng same-origin và không cần CORS. Nếu sau này tách thành hai hostname, phải cấu hình CORS cho đúng origin frontend và kiểm tra preflight OPTIONS. Chưa có cấu hình CORS cross-origin trong app.

### Câu 13 — Đo pha DNS/TCP/TLS/TTFB

```bash
curl -o /dev/null -s -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' https://<service>.onrender.com/health
```

Chạy một lần sau thời gian idle và lần nữa ngay sau đó; lưu cả hai output. Các trường là thời gian tích lũy từ lúc bắt đầu. Ước lượng pha: DNS = `namelookup`; TCP = `connect - namelookup`; TLS = `appconnect - connect`; chờ response sau TLS xấp xỉ `starttransfer - appconnect`. Cold start thường ảnh hưởng thời gian server phản hồi, nhưng phải kết luận dựa trên số đo.

### Câu 14 — Giới hạn và nguồn lỗi

`packet_count` tối đa 500; request vượt giới hạn trả 422 từ FastAPI/Pydantic, thường có body JSON `detail`. Lỗi từ edge/proxy có thể là 413/502/504 và có định dạng/header khác, nhưng cần đối chiếu response headers/body với log Render để xác định nguồn. Không khẳng định lỗi proxy nếu chưa thu được bằng chứng.

**Bằng chứng thực tế cần thêm:** `curl -i` với request hợp lệ/vượt ngưỡng và log dịch vụ tại cùng thời điểm.

### Câu 15 — Bắt gói khi gọi Cloud

```bash
sudo tcpdump -i <interface> -w network/week3.pcapng 'port 53 or port 443'
```

Trong Wireshark, lọc DNS và TLS ClientHello/ServerHello; ghi SNI nếu capture thấy được. HTTPS mã hóa payload HTTP nên người nghe lén thường không đọc được JSON mô phỏng. DNS/SNI có thể bị ẩn một phần nếu dùng DoH/DoT hoặc ECH, vì vậy chỉ mô tả những gì capture thực tế cho thấy.

**Bằng chứng:** cần deploy URL thật, capture `network/week3.pcapng` và ảnh Wireshark. Hiện chưa có URL hoặc capture Cloud trong repo.

## Tình trạng bằng chứng cần hoàn tất

- [ ] Tuần 1: output HTTP hợp lệ/lỗi và listener; nếu cần, ảnh thí nghiệm CORS.
- [ ] Tuần 2: build/run Docker; network inspect; capture `network/week2.pcapng`.
- [ ] Tuần 3: URL Render/health, DNS/TLS/đo cold-vs-warm; capture `network/week3.pcapng`.
- [ ] Không thay các mục checklist bằng output ước đoán hoặc output mẫu.
