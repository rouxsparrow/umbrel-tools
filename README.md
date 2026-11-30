# Rouxs Umbrel App Store

Community app store cá nhân cho umbrelOS.

## Thêm store vào Umbrel

App Store → nút `⋯` góc trên phải → **Community App Stores** → dán:

```
https://github.com/rouxsparrow/umbrel-tools
```

## Apps

### Umbrel Tools (`rouxs-pc-power`, trước là PC Power)

Hai nút **Bật / Tắt** cho một máy Windows trong mạng LAN, kèm đèn trạng thái, và tự chuyển phim đã tải sang PC.
(App id giữ `rouxs-pc-power` để cập nhật tại chỗ, không phải cài lại và mất key SSH.)

- **Bật:** Wake-on-LAN. Container `waker` chạy ở mạng host (broadcast không ra khỏi mạng Docker thường), chỉ nghe trên IP gateway nội bộ của Umbrel.
- **Tắt:** SSH vào PC bằng key app tự tạo (`/data/id_ed25519`), chạy `shutdown /s /t 0`.
- **Trạng thái:** thử kết nối cổng 3389 / 445 / 22 của PC.
- **Chuyển phim (0.2.0):** theo giờ hẹn mỗi ngày hoặc khi phim chờ chuyển vượt ngưỡng GB, chuyển các file
  trong `Downloads/movies` (Radarr) và `Downloads/shows` (Sonarr) đã nằm yên ≥ N phút sang thư mục trên PC
  (mặc định `D:\Movies`, `D:\Shows`), giữ nguyên cấu trúc thư mục. Tạo thư mục bằng PowerShell (đường dẫn
  gửi dạng base64), chép bằng `scp -s` (SFTP, không qua shell nên tên có dấu/khoảng trắng/ngoặc vuông vẫn ổn),
  hỏi lại kích thước trên PC, khớp mới xoá bản trên Umbrel. PC đang tắt thì tự bật rồi tắt lại; đang bật thì để nguyên.
  Nhật ký ở `data/move-log.txt` và trong app.
- **Hẹn giờ bật PC (0.3.0, tính năng riêng):** mỗi ngày bật PC lúc X, tắt sau Y phút (tính từ X). Dùng để
  Umbrel Backups (chạy mỗi giờ) ghi được vào share trên PC, nên Y ≥ 65. PC đang bật sẵn lúc X thì để nguyên,
  không hẹn tắt. Tới giờ tắt: đang chuyển phim thì đợi xong; `query user` thấy phiên `Active` (có người đang
  dùng) thì không tắt; SSH lỗi thì thử lại sau 2 phút, tối đa 3 lần. Job chuyển phim không tự tắt PC khi đang
  trong khung hẹn giờ. Giờ tắt lưu ở `data/power-state.json` (app khởi động lại vẫn nhớ). Nhật ký chung với chuyển phim (dòng có ⏰).
- **Giao diện (0.3.1):** màn hình chính chỉ có Bật/Tắt; Hẹn giờ, Chuyển phim, Cài đặt nằm trong panel **Admin Tools** (mặc định thu gọn, nhớ trạng thái mở/đóng theo trình duyệt). Chỉ là ẩn cho gọn, không phải phân quyền: ai vào được app vẫn mở được panel.
- Vào app phải đăng nhập Umbrel (app_proxy).
- MAC, IP, user SSH nhập trong app, lưu ở `app-data/rouxs-pc-power/data/config.json` trên Umbrel. Repo không chứa thông tin cá nhân.

Chuẩn bị trên PC:

1. Bật Wake-on-LAN (BIOS + driver card mạng).
2. Cài OpenSSH Server, thêm public key của app (trong ⚙️ Cài đặt) vào `C:\ProgramData\ssh\administrators_authorized_keys`.

### Cleanuparr (`rouxs-cleanuparr`)

Đóng gói lại image chính thức [Cleanuparr](https://github.com/Cleanuparr/Cleanuparr) (ghim tag + digest).
Tự dọn torrent treo/chậm/kẹt metadata trong Transmission rồi bảo Sonarr/Radarr tìm bản khác (Queue Cleaner),
và định kỳ tìm lại tập/phim còn thiếu (Seeker). Cấu hình nằm ở `app-data/rouxs-cleanuparr/data`.
Địa chỉ trong mạng Umbrel: `sonarr_server_1:8989`, `radarr_server_1:7878`, `transmission_server_1:9091`.
Lên bản mới: đổi tag + digest trong `rouxs-cleanuparr/docker-compose.yml` và `version` trong `umbrel-app.yml`.

## Cấu trúc

```
umbrel-app-store.yml         # id store: "rouxs"
rouxs-pc-power/              # manifest + docker-compose cho Umbrel
rouxs-cleanuparr/            # Cleanuparr (image chính thức)
_src/pc-power/               # mã nguồn + Dockerfile, build lên ghcr.io qua GitHub Actions
```

Phát hành bản mới: sửa code trong `_src/pc-power`, tăng `VERSION`, đổi tag image trong `rouxs-pc-power/docker-compose.yml` và `version` trong `umbrel-app.yml`.
