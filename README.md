# Rouxs Umbrel App Store

Community app store cá nhân cho umbrelOS.

## Thêm store vào Umbrel

App Store → nút `⋯` góc trên phải → **Community App Stores** → dán:

```
https://github.com/rouxsparrow/umbrel-app-store
```

## Apps

### PC Power (`rouxs-pc-power`)

Hai nút **Bật / Tắt** cho một máy Windows trong mạng LAN, kèm đèn trạng thái.

- **Bật:** Wake-on-LAN. Container `waker` chạy ở mạng host (broadcast không ra khỏi mạng Docker thường), chỉ nghe trên IP gateway nội bộ của Umbrel.
- **Tắt:** SSH vào PC bằng key app tự tạo (`/data/id_ed25519`), chạy `shutdown /s /t 0`.
- **Trạng thái:** thử kết nối cổng 3389 / 445 / 22 của PC.
- Vào app phải đăng nhập Umbrel (app_proxy).
- MAC, IP, user SSH nhập trong app, lưu ở `app-data/rouxs-pc-power/data/config.json` trên Umbrel. Repo không chứa thông tin cá nhân.

Chuẩn bị trên PC:

1. Bật Wake-on-LAN (BIOS + driver card mạng).
2. Cài OpenSSH Server, thêm public key của app (trong ⚙️ Cài đặt) vào `C:\ProgramData\ssh\administrators_authorized_keys`.

## Cấu trúc

```
umbrel-app-store.yml         # id store: "rouxs"
rouxs-pc-power/              # manifest + docker-compose cho Umbrel
_src/pc-power/               # mã nguồn + Dockerfile, build lên ghcr.io qua GitHub Actions
```

Phát hành bản mới: sửa code trong `_src/pc-power`, tăng `VERSION`, đổi tag image trong `rouxs-pc-power/docker-compose.yml` và `version` trong `umbrel-app.yml`.
