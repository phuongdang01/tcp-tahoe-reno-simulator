# NETWORK.md — Phân tích mạng cho TCP Tahoe & Reno (T6)

## Khái niệm cơ bản

- **cwnd** (congestion window, cửa sổ tắc nghẽn): giới hạn do bên gửi tự đặt cho lượng dữ liệu đã gửi nhưng chưa được ACK. Ví dụ `cwnd = 4` thì tối đa 4 segment đang trên đường. cwnd lớn thì gửi nhanh hơn, thấy mất gói thì giảm.
- **ssthresh**: ngưỡng chuyển pha. Khi `cwnd < ssthresh` là **Slow Start**, mỗi ACK mới tăng 1 (xấp xỉ gấp đôi mỗi RTT). Khi `cwnd >= ssthresh` là **Congestion Avoidance**, mỗi ACK mới tăng `1/cwnd` (khoảng 1 segment mỗi RTT).
- **Hai dấu hiệu mất gói:** nhận 3 ACK lặp (duplicate ACK), hoặc hết thời gian chờ RTO (timeout).
- **Tahoe và Reno** là hai thuật toán điều khiển tắc nghẽn của TCP, khác nhau ở cách xử lý khi nhận 3 ACK lặp.

| Sự kiện | Tahoe | Reno |
|---|---|---|
| 3 ACK lặp | Truyền lại ngay, `ssthresh = max(cwnd/2, 2)`, `cwnd = 1`, Slow Start lại | Truyền lại ngay, `ssthresh = max(cwnd/2, 2)`, `cwnd = ssthresh + 3`, vào Fast Recovery; có ACK mới thì `cwnd = ssthresh` |
| Timeout | `ssthresh = max(cwnd/2, 2)`, `cwnd = 1` | Giống Tahoe |

Trong mô phỏng này, cwnd tính theo số segment.

## Kiến trúc

Web UI và FastAPI chạy trong cùng một container (`tcp-lab`), cùng origin. Compose publish cổng host 8080 (mặc định) tới cổng 8000 trong container. Trên Render, proxy HTTPS chuyển request tới cổng truyền qua `PORT`.

Trình duyệt gửi `POST /api/simulate`, FastAPI chạy bộ lập lịch sự kiện rời rạc rồi trả JSON. DATA, ACK, mất gói và timer trong mô phỏng là **sự kiện nội bộ**, không phải TCP segment trên mạng.

## Phần 1: HTTP và API

### 1.1 Request, response và cổng lắng nghe

```bash
curl -v -X POST http://localhost:8080/api/simulate -H "Content-Type: application/json" -d '{"algorithm":"compare","scenario":"single-loss","packet_count":100,"seed":7}' -o network/response.json
docker run --rm --net=container:btl-tcp-lab-1 nicolaka/netshoot ss -ltn
```

Request line là `POST /api/simulate HTTP/1.1`. Body là JSON nên `Content-Type` là `application/json`. `Content-Length` là số byte của body. Uvicorn trong container bind `0.0.0.0:8000` để nhận được kết nối từ cổng đã publish.

Đo ngày 2026-12-24 (curl 8.18.0, kết nối qua `::1` cổng 8080):

```text
> POST /api/simulate HTTP/1.1
> Host: localhost:8080
> Content-Type: application/json
> Content-Length: 76
< HTTP/1.1 200 OK
< server: uvicorn
< content-length: 67254
< content-type: application/json
```

Listener bên trong container:

```text
State  Recv-Q Send-Q Local Address:Port  Peer Address:Port
LISTEN 0      2048         0.0.0.0:8000       0.0.0.0:*
LISTEN 0      4096      127.0.0.11:42581      0.0.0.0:*
```

Uvicorn nghe ở `0.0.0.0:8000`. Dòng `127.0.0.11` là DNS nội bộ của Docker, không phải ứng dụng.

### 1.2 Kiểm tra đầu vào

```bash
curl -i -X POST http://localhost:8080/api/simulate -H "Content-Type: application/json" -d '{"packet_count":999999}'
```

`packet_count` hợp lệ từ 1 đến 500. Vượt giới hạn, FastAPI/Pydantic trả `422` kèm JSON mô tả lỗi, server vẫn chạy.

Kết quả ngày 2026-12-24:

```text
HTTP/1.1 422 Unprocessable Entity
server: uvicorn
content-type: application/json
{"detail":[{"type":"less_than_equal","loc":["body","packet_count"],"msg":"Input should be less than or equal to 500","input":999999,"ctx":{"le":500}}]}
```

## Phần 2: Docker

### 2.1 Docker network

| Thành phần | Giá trị |
|---|---|
| Subnet | 172.18.0.0/16 |
| Gateway | 172.18.0.1 |
| Container `tcp-lab` | 172.18.0.2 |

Subnet thuộc dải private 172.16.0.0/12 (RFC 1918). Các host khác nhau có thể dùng trùng dải này vì mỗi bridge là một mạng riêng, ra ngoài qua NAT. Địa chỉ có thể đổi khi tạo lại network.

`docker network inspect btl_default` ngày 2026-12-24:

```text
"Subnet": "172.18.0.0/16",
"Gateway": "172.18.0.1"
"IPv4Address": "172.18.0.2/16",
```

### 2.2 Publish port, NAT và bind address

Compose ánh xạ `${HOST_PORT:-8080}:8000`. Docker Desktop chạy trong lớp mạng ảo riêng, nên host Windows/WSL không nhất thiết thấy luật NAT. Nếu container chỉ bind `127.0.0.1:8000`, health check (chạy bên trong container) vẫn qua, nhưng truy cập từ cổng publish sẽ thất bại.

`docker compose ps` ngày 2026-12-24:

```text
NAME           SERVICE  STATUS        PORTS
btl-tcp-lab-1  tcp-lab  Up (healthy)  0.0.0.0:8080->8000/tcp, [::]:8080->8000/tcp
```

### 2.3 Bắt gói trong network của container

Cửa sổ 1:

```bash
docker run --rm --net=container:btl-tcp-lab-1 -v "$PWD/network":/cap nicolaka/netshoot tcpdump -Z root -i eth0 -U -w /cap/week2.pcap 'tcp port 8000'
```

Cửa sổ 2:

```bash
curl -A "demo-test" -X POST http://localhost:8080/api/simulate -H "Content-Type: application/json" -d '{"scenario":"single-loss"}' -o /dev/null
```

File capture được mở bằng Wireshark và lưu thành `network/week2.pcapng`, gồm bắt tay TCP, HTTP POST và response JSON. Đây là lưu lượng HTTP thật, khác với DATA/ACK giả lập. Lệnh dùng User-Agent chung để không đưa mã sinh viên vào request.

**Kết quả** (`network/week2.pcapng`, ngày 2026-12-24, 20 gói, thời gian tính từ gói đầu):

| Gói | Thời gian (ms) | Hướng | Nội dung |
|---|---:|---|---|
| 1–3 | 0–0.34 | 172.18.0.1:35558 ↔ 172.18.0.2:8000 | SYN, SYN-ACK, ACK |
| 4 | 1.23 | client → server | `POST /api/simulate`, body 26 byte |
| 6 | 12.20 | server → client | `HTTP/1.1 200 OK`, content-length 67254 |
| 8–17 | 12.86–13.17 | server → client | Body JSON chia thành nhiều gói, client gửi ACK |
| 18–20 | 13.59–13.89 | hai chiều | FIN, FIN, ACK đóng kết nối |

Phía client trong capture là 172.18.0.1 (gateway của bridge), không phải địa chỉ `localhost` mà curl gọi. Container được gọi trực tiếp bằng IP nên không có truy vấn DNS. Từ lúc gửi request đến header response khoảng 11 ms. Body 67254 byte đi thành các khối 7240, 7240, 14480, 14480 và 23814 byte; các khối này lớn hơn một segment Ethernet thông thường, nhiều khả năng do capture thấy dữ liệu trước khi được chia nhỏ (segmentation offload).

Header `200 OK` nằm ở gói 6; Wireshark gắn nhãn HTTP ở gói 16 vì đó là gói cuối sau khi ghép đủ body.

![Capture week2 trong Wireshark](network/week2_public.png)

Capture PCAPNG gốc được giữ trong bản làm việc cá nhân, không đưa lên repo công khai vì payload của request cũ có chứa mã định danh trong User-Agent.

## Phần 3: Cloud

URL: `https://tcp-tahoe-reno-demo.onrender.com` (Render Free, có thể spin down khi idle). Kiểm tra ngày 2026-12-23:

- `GET /health` trả 200, `{"status":"ok"}`.
- `POST /api/simulate` (100 gói, seed 7, single-loss) trả 200. Tahoe và Reno đều 1500 ms, 0.5333 Mbit/s, 1 retransmission, 0 timeout.
- `packet_count=999999` trả 422 JSON từ FastAPI. Header có `Content-Type: application/json`, `Server: cloudflare`, `x-render-origin-server: uvicorn`.

### 3.1 DNS công khai

`Resolve-DnsName tcp-tahoe-reno-demo.onrender.com -Type A`, ngày 2026-12-23:

```text
tcp-tahoe-reno-demo.onrender.com  CNAME  TTL 41
gcp-us-west1-1.origin.onrender.com  CNAME  TTL 41
gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net  A  TTL 253  216.24.57.18
gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net  A  TTL 253  216.24.57.16
```

Các IP này là của edge CDN/proxy, không phải IP private của container.

### 3.2 TLS và ALPN

Đo bằng Python `ssl` ngày 2026-12-23: TLS 1.3, cipher `TLS_AES_256_GCM_SHA384`, ALPN `h2`, subject CN `onrender.com`, issuer Google Trust Services `WE1`, hiệu lực 2026-11-19 đến 2027-02-17. `curl.exe` trên Windows (Schannel) thương lượng HTTP/1.1. Kết nối mới cần khoảng 1 RTT cho TCP và 1 RTT cho TLS 1.3 trước khi gửi HTTP.

### 3.3 Thời gian các pha, warm và sau idle

```bash
curl -o /dev/null -s -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' https://tcp-tahoe-reno-demo.onrender.com/health
```

Hai mẫu warm ngày 2026-12-23 (giây, tích lũy):

```text
sample 1: dns=0.047585 connect=0.136643 tls=0.481042 ttfb=0.811678 total=0.811865 http=200
sample 2: dns=0.039875 connect=0.205246 tls=0.457379 ttfb=0.694719 total=0.694882 http=200
```

| Pha (giây) | Mẫu 1 | Mẫu 2 |
|---|---:|---:|
| DNS | 0.047585 | 0.039875 |
| TCP | 0.089058 | 0.165371 |
| TLS | 0.344399 | 0.252133 |
| Chờ response sau TLS | 0.330636 | 0.237340 |

**Đo sau idle, ngày 2026-12-24** (5 request liên tiếp, `network/idle_vs_warm.txt`):

```text
dns=0.058352 connect=0.292748 tls=0.416817 ttfb=1.378377 total=3.996285 http=502
dns=0.007697 connect=0.043356 tls=0.082629 ttfb=17.382147 total=17.382253 http=200
dns=0.018226 connect=0.081321 tls=0.145422 ttfb=0.791887 total=0.791981 http=200
dns=0.011466 connect=1.064518 tls=5.513680 ttfb=5.727069 total=5.727117 http=200
dns=0.171335 connect=0.048536 tls=0.176366 ttfb=0.478340 total=0.478392 http=200
```

| Request | HTTP | DNS | TCP | TLS | Chờ server (ttfb − tls) | Tổng |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 502 | 0.058 | 0.234 | 0.124 | 0.962 | 3.996 |
| 2 | 200 | 0.008 | 0.036 | 0.039 | 17.300 | 17.382 |
| 3 | 200 | 0.018 | 0.063 | 0.064 | 0.646 | 0.792 |
| 4 | 200 | 0.011 | 1.053 | 4.449 | 0.213 | 5.727 |
| 5 | 200 | 0.171 | * | * | 0.302 | 0.478 |

\* Mẫu 5 có `connect` nhỏ hơn `dns` nên không tách được pha TCP và TLS một cách tin cậy.

**Nhận xét:** request 1 trả 502 và request 2 phải chờ khoảng 17.3 s ở pha chờ server, trong khi DNS, TCP, TLS của request 2 đều dưới 0.05 s. Log Render cho thấy Uvicorn vừa khởi động (06:40:25 PM, cổng 10000) và trả `GET /health` 200 lúc 06:40:29 PM. Các dấu hiệu này phù hợp với cold start: độ trễ nằm ở pha chờ server. Mã 502 nhiều khả năng do proxy trả về khi dịch vụ chưa sẵn sàng, nhưng phép đo không lưu header nên chưa xác nhận được. Request 4 chậm ở pha TCP và TLS, là pha kết nối chứ không phải pha chờ server.

![Log Render](network/render_log.png)

### 3.4 Bắt gói khi gọi Cloud

Bắt trên Wi-Fi bằng Wireshark trong lúc gọi `curl.exe -4 -v .../health`, chỉ xuất các gói liên quan thành `network/week3.pcapng`. HTTPS mã hóa nội dung HTTP; người nghe trên đường vẫn thấy được IP, cổng, kích thước, thời điểm gói, và có thể thấy truy vấn DNS (trừ khi dùng DoH/DoT) và SNI (trừ khi dùng ECH).

**Kết quả** (`network/week3.pcapng`, ngày 2026-12-24, 24 gói, thời gian tính từ gói đầu):

| Gói | Thời gian (ms) | Nội dung |
|---|---:|---|
| 1–3 | 0–1055 | DNS query A, gửi 3 lần tới DNS resolver cục bộ (cùng ID 0xa676) |
| 4 | 1062 | DNS response: 2 CNAME và 2 bản ghi A |
| 5–7 | 1122–1147 | SYN, SYN-ACK, ACK tới 216.24.57.16:443 |
| 8 | 1174 | ClientHello, SNI `tcp-tahoe-reno-demo.onrender.com`, ALPN `http/1.1` |
| 9 | 1235 | ServerHello: TLS 1.3, `TLS_AES_256_GCM_SHA384`; Change Cipher Spec |
| 10–21 | 1235–1551 | Dữ liệu mã hóa và ACK |
| 22–24 | 1552–1639 | FIN, FIN, ACK đóng kết nối |

Chuỗi CNAME đi qua `gcp-us-west1-1.origin.onrender.com` đến `gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net`. Từ query đầu tiên đến response mất khoảng 1.06 s, do client phải gửi lại query. RTT đo từ SYN đến SYN-ACK khoảng 25 ms. Gói 14 và 19 được Wireshark đánh dấu là truyền lại từ phía server (gói 14 là spurious); kết nối vẫn hoàn tất.

Gói 14 gửi lại dữ liệu của gói 10 dù client đã ACK (gói 11); gói 19 lặp lại gói 18.

TTL trong response này là 300 và 17 giây (hai CNAME), 168 giây (hai bản ghi A). ServerHello ghi `Version: TLS 1.2` là trường tương thích cũ; phiên bản thực tế là TLS 1.3, nằm trong extension `supported_versions` (0x0304).

Nội dung HTTP đã được mã hóa, nhưng tên miền vẫn lộ qua DNS và SNI.

Ảnh chụp đã lược bỏ địa chỉ IP/MAC của mạng cục bộ:

![Danh sách gói](network/week3_public.png)
![DNS response](network/week3_dns_public.png)
![ServerHello](network/week3_tls_public.png)

PCAPNG gốc không được đưa lên repo công khai vì chứa địa chỉ IP/MAC của thiết bị và mạng nội bộ.

## Tình trạng bằng chứng

- [x] Output HTTP, 422 và listener
- [x] Output compose ps
- [x] Output network inspect
- [x] `network/week2.pcapng`
- [x] Ảnh Wireshark của week2
- [x] URL, health, DNS, TLS, API và validation trên Cloud
- [x] Số đo sau idle và log Render
- [x] `network/week3.pcapng` và ảnh

Các dấu kiểm ghi nhận bằng chứng đã được thu thập và lưu cục bộ. Repo công khai chỉ chứa ảnh đã lược bỏ thông tin mạng cục bộ; không chứa PCAPNG gốc.