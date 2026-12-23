# Báo cáo đề tài T6: TCP Tahoe và Reno

## 1. Cơ sở lý thuyết

TCP điều khiển tắc nghẽn bằng cửa sổ `cwnd`, giới hạn lượng dữ liệu đang truyền nhưng chưa được ACK. `ssthresh` là ngưỡng chuyển giữa Slow Start và Congestion Avoidance.

### Slow Start và Congestion Avoidance

Khi bắt đầu truyền hoặc sau timeout, `cwnd` được đặt về 1 segment. Trong Slow Start, mỗi ACK mới làm `cwnd` tăng 1 segment. Vì vậy, khi một cửa sổ có nhiều segment được xác nhận, cửa sổ tăng nhanh theo cấp số nhân theo mỗi vòng RTT (xấp xỉ gấp đôi nếu mỗi segment nhận một ACK). Khi `cwnd` đạt hoặc vượt `ssthresh`, sender chuyển sang Congestion Avoidance.

Trong Congestion Avoidance, mỗi ACK mới làm `cwnd` tăng khoảng `1/cwnd` segment. Nếu nhận đủ ACK cho một cửa sổ trong một RTT, tổng mức tăng xấp xỉ 1 segment mỗi RTT, tức tăng tuyến tính thay vì tăng nhanh như Slow Start. Mô phỏng áp dụng các quy tắc này theo từng ACK mới; số segment được phép đang bay không vượt quá phần nguyên của `cwnd`.

### Phản ứng khi mất một gói: Tahoe và Reno

Nếu một segment đến sau gói bị mất, receiver vẫn gửi ACK tích lũy trỏ tới sequence đầu tiên còn thiếu. Nhiều ACK lặp cùng giá trị cho sender biết dữ liệu phía sau đã đến nhưng còn một khoảng trống. Sau 3 duplicate ACK, cả Tahoe và Reno đều thực hiện Fast Retransmit, tức truyền lại ngay segment còn thiếu mà không chờ hết RTO. Cả hai đặt `ssthresh=max(cwnd/2, 2)` trong mô hình này, nhưng xử lý cửa sổ khác nhau:

- **Tahoe:** đặt `cwnd=1` segment, thoát khỏi chế độ phục hồi và bắt đầu Slow Start lại. Khi ACK mới xác nhận dữ liệu được truyền lại, sender tiếp tục gửi theo cửa sổ mới.
- **Reno:** đặt `cwnd=ssthresh+3` để phản ánh ba segment đã được xác nhận gián tiếp bởi các duplicate ACK, rồi vào Fast Recovery. Mỗi duplicate ACK bổ sung trong giai đoạn này làm `cwnd` tăng thêm 1 segment. Khi nhận ACK mới xác nhận phần dữ liệu thiếu và đưa ACK tích lũy tiến lên, Reno đặt `cwnd=ssthresh`, thoát Fast Recovery và tiếp tục Congestion Avoidance.

Do đó, với mất một gói mà vẫn nhận đủ duplicate ACK, Tahoe giảm cửa sổ mạnh hơn; Reno giữ cửa sổ lớn hơn trong lúc phục hồi. Đây là khác biệt về diễn biến `cwnd`, không nhất thiết làm các chỉ số tổng hợp như Goodput khác nhau trong mọi lần chạy.

### Timeout và truyền lại

Sender khởi động bộ đếm RTO cho segment cũ nhất chưa được ACK. Nếu ACK tích lũy tiến lên, timer cũ không còn hợp lệ và timer cho segment chưa xác nhận mới nhất được sử dụng. Nếu hết RTO mà segment đó vẫn là gói đầu tiên chưa được xác nhận, mô phỏng ghi nhận timeout: đặt `ssthresh=max(cwnd/2, 2)`, đặt `cwnd=1`, xóa bộ đếm duplicate ACK và thoát Fast Recovery. Sender truyền lại segment bị nghi mất, sau đó tiếp tục gửi trong giới hạn cửa sổ mới.

Timeout thường cho thấy sender không nhận đủ ACK để phát hiện mất gói nhanh, chẳng hạn khi mất cụm gói hoặc ACK bị mất. Khác với Fast Retransmit, timeout làm cả Tahoe lẫn Reno quay về Slow Start; vì vậy Reno cũng mất lợi thế Fast Recovery khi sự cố chỉ được phát hiện qua timeout.

## 2. Thiết kế và cài đặt

Chương trình mô phỏng Sender, Receiver và kênh truyền bằng hàng đợi sự kiện. Sender phát trong giới hạn `cwnd`; Receiver giữ gói đến sai thứ tự và phát ACK tích lũy. Bộ lập lịch tạo trễ và mất DATA/ACK có seed cố định. Timer gắn với gói cũ nhất chưa được ACK; lần timeout cũ bị bỏ qua nếu ACK đã làm thay đổi trạng thái gói.

Các sự kiện được ghi thành CSV với thời gian mô phỏng, thuật toán, sequence/ACK, `cwnd`, `ssthresh` và số gói đang bay. Mô hình dùng segment có kích thước MSS cố định và một ACK cho mỗi gói nhận.

## 3. Thực nghiệm và đánh giá

### Thiết lập

Chạy `python -m ccsim benchmark --packets 100 --seed 7 --out-dir results`. Tahoe và Reno dùng cùng kịch bản, số gói, độ trễ, timeout và seed. Ba kịch bản lần lượt là kênh sạch, mất gói đơn ở sequence 8 và mất cụm ở sequence 8–10. Kết quả số nằm trong `results/summary.csv`; log chi tiết và hình được tạo cùng lượt chạy.

### Kết quả

Kết quả benchmark với 100 gói, seed 7, MSS 1000 byte, độ trễ một chiều 50 ms và RTO 500 ms:

| Kịch bản | Thuật toán | Goodput (Mbit/s) | Truyền lại | Timeout |
|---|---|---:|---:|---:|
| Clean | Tahoe | 0.8889 | 0 | 0 |
| Clean | Reno | 0.8889 | 0 | 0 |
| Single loss | Tahoe | 0.5333 | 1 | 0 |
| Single loss | Reno | 0.5333 | 1 | 0 |
| Burst loss | Tahoe | 0.2857 | 3 | 2 |
| Burst loss | Reno | 0.2857 | 3 | 2 |

### Phân tích

Ở kịch bản clean, cả hai thuật toán hoàn tất trong 900 ms, đạt 0.8889 Mbit/s và không cần truyền lại. Với single loss, cả hai hoàn tất trong 1500 ms, đạt 0.5333 Mbit/s; gói mất được khôi phục bằng một lần truyền lại nhanh, không timeout. Trạng thái cửa sổ khi Fast Retransmit khác nhau: Tahoe đặt `cwnd=1`, còn Reno vào Fast Recovery với `cwnd=ssthresh+3`. Với burst loss, cả hai hoàn tất trong 2800 ms, đạt 0.2857 Mbit/s và có 3 lần truyền lại, trong đó xảy ra 2 timeout.

Các chỉ số tổng hợp trong lần chạy này giống nhau giữa Tahoe và Reno ở từng kịch bản; vì vậy không thể kết luận Reno có goodput cao hơn từ riêng bảng này. Khác biệt thuật toán được thể hiện ở diễn biến `cwnd`/`ssthresh` trong log và đồ thị, đặc biệt sau Fast Retransmit. Kết quả phụ thuộc vào quy ước và tham số của mô hình, không đại diện cho hiệu năng TCP kernel.

## 4. Kết luận và hạn chế

Mô phỏng minh họa được khác biệt phản ứng mất gói giữa Tahoe và Reno trong các điều kiện đã chọn. Đây là mô hình tầng ứng dụng với thời gian mô phỏng và ACK đơn giản; kết quả không đại diện trực tiếp cho TCP kernel. Hướng mở rộng gồm delayed ACK, biến thiên RTT, receive window, NewReno/SACK, hoặc thay kênh mô phỏng bằng socket UDP có proxy gây mất gói.

## Checklist trước khi nộp

- Chạy lại unit test và benchmark với seed đã công bố.
- Bảo đảm số liệu trong bảng khớp `results/summary.csv` (seed 7) và các hình của cùng lần chạy.
- Chú thích trục, đơn vị, kịch bản và thuật toán ở các hình.
- Nêu rõ đây là mô phỏng congestion control tầng ứng dụng, không điều khiển `cwnd` kernel.
- Diễn tập demo: single-loss trước, burst-loss sau; giữ sẵn CSV và hình để mở nhanh.