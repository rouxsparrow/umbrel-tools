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
  Nhật ký: xem mục Nhật ký bên dưới.
- **Hẹn giờ bật PC (0.3.0, tính năng riêng):** mỗi ngày bật PC lúc X, tắt sau Y phút (tính từ X). Dùng để
  Umbrel Backups (chạy mỗi giờ) ghi được vào share trên PC, nên Y ≥ 65. PC đang bật sẵn lúc X thì để nguyên,
  không hẹn tắt. Tới giờ tắt: đang chuyển phim thì đợi xong; `query user` thấy phiên `Active` (có người đang
  dùng) thì không tắt; SSH lỗi thì thử lại sau 2 phút, tối đa 3 lần. Job chuyển phim không tự tắt PC khi đang
  trong khung hẹn giờ. Giờ tắt lưu ở `data/power-state.json` (app khởi động lại vẫn nhớ). Nhật ký: loại `schedule`.
- **Giao diện (0.3.1):** màn hình chính chỉ có Bật/Tắt; Hẹn giờ, Chuyển phim, Cài đặt nằm trong panel **Admin Tools** (mặc định thu gọn, nhớ trạng thái mở/đóng theo trình duyệt). Chỉ là ẩn cho gọn, không phải phân quyền: ai vào được app vẫn mở được panel.
- **Nhật ký (0.4.0):** module riêng `_src/pc-power/eventlog.py`, ghi mỗi sự kiện một dòng JSON vào
  `data/events.jsonl` (quá 2 MB thì đổi tên thành `events.1.jsonl`, giữ 1 bản cũ). Mỗi sự kiện có thời gian,
  loại (`power` bật/tắt PC · `move` chuyển phim · `schedule` hẹn giờ · `config` cài đặt · `system`), mức
  (info/ok/warn/error), nguồn (bấm tay / hẹn giờ / chuyển phim / bên ngoài app) và chi tiết. Một thread dò PC mỗi
  20 giây (phải thấy 2 lần liên tiếp mới tính là đổi trạng thái) nên biết PC bật/tắt lúc nào, chạy bao lâu, kể cả
  khi bật/tắt ngoài app; trạng thái lưu ở `data/pc-state.json`. API: `GET api/events?cat=&level=&day=&q=&before=&limit=`,
  `api/events/summary`, `api/events/export`. Lần đầu chạy, app nhập `move-log.txt` cũ sang (file cũ giữ nguyên).
- **Múi giờ (0.4.1):** umbrelOS để giờ hệ thống là UTC, nên app tự đặt `TZ` theo ô Múi giờ trong ⚙️ Cài đặt
  (mặc định `Asia/Singapore`, để trống = theo Umbrel). Mọi lịch (hẹn giờ, chuyển phim) và nhật ký theo múi giờ này;
  mốc giờ trong log ghi kèm offset (`+08:00`). Image cần gói `tzdata`.
- Vào app phải đăng nhập Umbrel (app_proxy).
- MAC, IP, user SSH nhập trong app, lưu ở `app-data/rouxs-pc-power/data/config.json` trên Umbrel. Repo không chứa thông tin cá nhân.

Chuẩn bị trên PC:

1. Bật Wake-on-LAN (BIOS + driver card mạng).
2. Cài OpenSSH Server, thêm public key của app (trong ⚙️ Cài đặt) vào `C:\ProgramData\ssh\administrators_authorized_keys`.

### Automation Tools (`rouxs-automation-tools`)

Các tác vụ tự động nhỏ trên Umbrel; sau này thêm tác vụ mới vào app này. Port 2989.

**Tác vụ 1: Clip → YouTube (0.1.0).** Cắm thẻ nhớ DJI Osmo Pocket 3 vào Umbrel là app tự:

1. Thấy thẻ: dò `${UMBREL_ROOT}/external` (bind mount `rslave` để thấy thẻ cắm sau khi app chạy) mỗi 30 giây,
   tìm thư mục `DCIM/DJI_xxx`. Chỉ là listdir nên gần như không tốn CPU.
2. Lấy clip `DJI_YYYYMMDDHHMMSS_NNNN_D.MP4` quay từ **ngày bắt đầu** (mặc định 29/11/2026, theo giờ trong tên file).
   Bỏ qua `.LRF` và mọi thư mục khác trên thẻ.
3. Gộp đoạn bị máy tự cắt: số thứ tự liên tiếp **và** giờ bắt đầu file sau = giờ bắt đầu file trước + thời lượng
   (ffprobe), lệch ≤ 2 giây. Gộp bằng `ffmpeg -f concat -c copy` (không encode lại), kiểm tra thời lượng file gộp.
4. Upload resumable lên YouTube (Private, category Sports), tiêu đề theo mẫu `CCC {DD} {MM} {YYYY} - {n}`,
   n đếm theo ngày quay. Rút thẻ giữa chừng thì lần sau upload tiếp từ chỗ dở (phiên upload sống ~1 tuần).
5. Đếm quota (1.600 unit/lần upload, 10.000/ngày, reset 0h giờ Thái Bình Dương); hết thì đợi hôm sau.
6. Mỗi 10 phút hỏi YouTube video đã `processed` chưa. Xoá trên thẻ (MP4 + LRF) chỉ khi: video `processed`
   (kiểm tra lại ngay trước khi xoá), clip quay quá N ngày (mặc định 7) và quay từ ngày bắt đầu trở đi.

- **Chạy thử** (mặc định bật): chỉ ghi nhật ký sẽ upload/xoá gì.
- Nhật ký: `data/events.jsonl` (module `eventlog.py` như Umbrel Tools), trạng thái clip: `data/state.json`.
- Client ID/secret lưu `data/config.json`, refresh token `data/token.json` (quyền 600). Repo không chứa thông tin cá nhân.
- Tạo OAuth client: xem `runbooks/youtube-oauth.md` trong repo Homelab (không nằm trong store).
- Container chạy root để xoá được file trên thẻ exFAT; ffmpeg chạy `nice -n 19`, worker `nice 10`.

### Wild Rift Companion (`rouxs-wildrift`)

Web app tra cứu League of Legends: Wild Rift cho người trong nhà (tướng, build, trang bị, khắc chế, đối đầu). Port 2990.

- **Không bắt đăng nhập Umbrel** (`PROXY_AUTH_ADD: "false"`): mở `http://umbrel.local:2990` trong nhà hoặc `http://umbrel:2990`
  qua Tailscale. App chỉ cho xem, không chứa dữ liệu cá nhân.
- **Image chỉ có code** (`_src/wildrift`, FastAPI + SQLite, giao diện Vue build sẵn trong image). Lần đầu chạy app tự crawl
  toàn bộ (riftpatchnotes, wildlegends, Data Dragon), sau đó mỗi đêm 05:00 (giờ Singapore);
  chỉ số trang bị crawl lại khi riftpatchnotes có patch mới (kiểm tra 6 giờ/lần).
- **Seed không nằm trong repo:** nội dung tự soạn/dịch và dữ liệu wildriftcore (chỉ dùng cá nhân) chép tay vào
  `app-data/rouxs-wildrift/data/seed/`. Thiếu seed thì app vẫn chạy, chỉ thiếu phần tiếng Việt và phần wildriftcore.
- Code gốc phát triển ở repo khác; cập nhật bằng `deploy/sync-to-store.sh` rồi tăng `VERSION` + tag image trong compose.
- **Video kỹ năng không tự tải** (`WR_AUTO_VIDEOS: "0"`): chép tay vào `data/videos/` (`deploy/upload-seed.py --videos`); app chỉ phát video có trong thư mục này, không phát từ Riot.
- Không đưa vào Umbrel Backups: `data/cache`, `data/videos`, `data/splash`, `data/logs` (tải lại được).

### Bindery (`rouxs-bindery`)

Đóng gói lại image chính thức [Bindery](https://github.com/vavallee/bindery) (ghim tag + digest), bản thay thế Readarr
cho ebook. Port 8787. Chạy user `1000:1000` (image distroless, không tự đổi user).

- `/downloads` = Downloads của Umbrel (cùng đường dẫn với Transmission → không cần path remap).
- `/books` = `Home/Books/library` (thư viện Calibre do Calibre-Web Automated quản lý), `/cwa-book-ingest` = `Home/Books/ingest`.
- Nối CWA kiểu "drop folder": Settings → File Naming → Import Mode `External`, Drop folder `/cwa-book-ingest`.
  CWA nhập sách rồi xoá khỏi ingest; Bindery quét `/books` để nhận lại.
- Prowlarr: Settings → Indexers → Add Prowlarr, URL `http://prowlarr_server_1:9696` + API key. Transmission: `transmission_server_1:9091`.
- Cần tạo sẵn `Home/Books/library` và `Home/Books/ingest` trước khi cài.
- Không tự cập nhật: image ghim tag + digest. Lên bản mới bằng tay: đổi tag + digest trong `docker-compose.yml`, tăng `version` trong `umbrel-app.yml`, push, rồi Update trên Umbrel (Cleanuparr cũng vậy).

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
rouxs-automation-tools/      # Automation Tools: manifest + docker-compose
_src/pc-power/               # mã nguồn + Dockerfile, build lên ghcr.io qua GitHub Actions
  server.py                  #   web/API, Wake-on-LAN, SSH, chuyển phim, hẹn giờ, theo dõi PC
  eventlog.py                #   module nhật ký (events.jsonl)
_src/automation-tools/       # Automation Tools, build lên ghcr.io qua GitHub Actions
  server.py                  #   web/API + worker (dò thẻ, upload, xoá)
  clips.py                   #   tìm clip DJI, gộp đoạn tự cắt, đặt tên (không mạng)
  youtube.py                 #   OAuth (Desktop + PKCE), upload resumable, trạng thái video
```

Phát hành bản mới: sửa code trong `_src/pc-power`, tăng `VERSION`, đổi tag image trong `rouxs-pc-power/docker-compose.yml` và `version` trong `umbrel-app.yml`.

### Komf (`rouxs-komf`)

Đóng gói lại image chính thức [Komf](https://github.com/Snd-R/komf) 2.1.0 (ghim tag + digest): tự lấy bìa, tác giả,
thể loại, tag, trạng thái, năm, link, điểm cho manga trong Komga từ AniList → MangaUpdates → MangaDex (aggregate).
Cấu hình `data/config/application.yml` (không chứa mật khẩu) **không ghi đè** tên bộ, mô tả, tên chương, ngôn ngữ,
số chương (để giữ metadata tiếng Việt Homelab tự tạo), chỉ ghi qua API (không sửa file CBZ). Bộ mới được xử lý tự động
(eventListener). Cổng 8085, chạy user `1000:1000`, phụ thuộc app `komga` (nối `http://host.docker.internal:4188`, cần tắt Umbrel login của Komga; Komga trả 400 cho Host có dấu `_`).

- Sau khi cài: đặt `KOMF_KOMGA_USER` / `KOMF_KOMGA_PASSWORD` (user Komga quyền Admin) trong cài đặt app (Custom environment).
- Không có giao diện: REST `POST /komga/match/library/{libraryId}` (cả thư viện), `.../series/{seriesId}`,
  `POST /komga/reset/...`, hoặc extension trình duyệt của Komf. Vào qua app_proxy nên phải đăng nhập Umbrel.
- Đổi cấu hình: sửa `app-data/rouxs-komf/data/config/application.yml` trên Umbrel rồi restart app.
