# Hướng dẫn kết nối Facebook Fanpage với Phát Âm Hay CRM

Tài liệu này hướng dẫn **chị tự thực hiện** các bước trên Meta để CRM nhận và trả lời tin nhắn Fanpage. Các thao tác cần tài khoản Facebook, quyền quản trị Fanpage, xác minh doanh nghiệp hoặc xét duyệt của Meta **chỉ chủ tài khoản làm được** – CRM và AI không thể tự cấp quyền hay tự lấy token.

> Giao diện Meta thay đổi thường xuyên; tên menu có thể khác đôi chút. Nếu không thấy đúng tên, tìm mục có ý nghĩa tương đương (Messenger / Webhooks / App Review / Permissions).
> Phiên bản Graph API mặc định trong CRM: **v26.0** (đặt lại bằng biến `FACEBOOK_GRAPH_API_VERSION` khi Meta ra bản mới; v21.0 bị gỡ ngày 21/01/2027).

---

## 0. Tóm tắt những gì CRM đã làm sẵn

| Chức năng | Ở đâu trong CRM | Cần gì từ Meta |
|---|---|---|
| Nhận tin nhắn (Webhook) | `https://<tên-miền>/crm/facebook/webhook/` | Verify Token, App Secret, đăng ký Trang vào App |
| Trả lời khách từ CRM | Tin nhắn Facebook → mở hội thoại → ô “Nhập nội dung trả lời” | Page ID, Page Access Token có quyền `pages_messaging` |
| Kiểm tra kết nối | Nút **Kiểm tra kết nối** ở trang Tin nhắn Facebook | Page ID + token |
| Trạng thái đã nhận/đã xem | Tự cập nhật | Đăng ký thêm field `message_deliveries`, `message_reads` |
| Ghi nhận trả lời trên Fanpage ngoài CRM | Tự lưu lịch sử | Đăng ký field `message_echoes` |

CRM **không bao giờ** đánh dấu “Đã gửi” nếu Meta không trả về `message_id`. Tin ngoài cửa sổ 24 giờ bị chặn (trạng thái “Không gửi”), không gọi API.

---

## 1. Các tài khoản cần chuẩn bị

- **Mục đích:** có đủ quyền để tạo App và cấp quyền nhắn tin cho Trang.
- **Cần có:**
  1. Tài khoản Facebook cá nhân của chị, đã bật xác thực 2 lớp.
  2. Quyền **quản trị toàn quyền** Fanpage Phát Âm Hay (trong Meta Business Suite → Cài đặt → Người có quyền truy cập Trang). Tài khoản lấy token phải làm được tác vụ **MESSAGING** (và **MODERATE**) trên Trang.
  3. **Business Portfolio** (Meta Business Manager) sở hữu Fanpage: https://business.facebook.com
  4. Tài khoản nhà phát triển Meta: https://developers.facebook.com (đăng nhập bằng tài khoản Facebook ở bước 1, chấp nhận điều khoản).
- **Kiểm tra thành công:** vào https://business.facebook.com/settings → Trang → thấy Fanpage; vào developers.facebook.com → My Apps mở được.
- **Lỗi thường gặp:** không thấy Trang trong Business → nhờ người đang quản trị Trang thêm chị với quyền đầy đủ.

## 2. Tạo Meta Developer App

- **Mục đích:** App là “cầu nối” giữa Fanpage và CRM.
- **Đường dẫn:** https://developers.facebook.com/apps → **Create App**.
- **Thao tác:**
  1. Chọn use case liên quan nhắn tin cho doanh nghiệp (ví dụ *“Engage with customers on Messenger from Meta”* hoặc loại **Business**).
  2. Đặt tên: `Phat Am Hay CRM`, email liên hệ, chọn Business Portfolio ở bước 1.
  3. Tạo xong vào **App settings → Basic**: ghi lại **App ID** và bấm **Show** để xem **App Secret**.
  4. Điền Privacy Policy URL (ví dụ trang chính sách trên phatamhay.com) và icon – bắt buộc khi xin duyệt.
- **Thông tin cần lưu:** App ID, **App Secret** → biến `FACEBOOK_APP_SECRET`.
- **Kết quả mong đợi:** App ở chế độ **Development**.
- **Kiểm tra:** Dashboard của App hiển thị, có mục Messenger (hoặc thêm product **Messenger** bằng nút Add Product).
- **Xử lý lỗi:** không tạo được App → tài khoản dev chưa xác minh số điện thoại/thẻ; làm theo yêu cầu xác minh của Meta.

## 3. Cấu hình Messenger, lấy Page ID và Page Access Token

- **Mục đích:** cho App quyền đọc/gửi tin của Fanpage.
- **Đường dẫn:** App Dashboard → **Messenger → Messenger API Settings** (hoặc *Use cases → Customize → Messenger*).
- **Thao tác:**
  1. Ở mục **Access Tokens / Generate access tokens**, bấm **Add or remove Pages** → đăng nhập → chọn Fanpage Phát Âm Hay → cho phép các quyền được hỏi.
  2. Bấm **Generate** bên cạnh tên Trang → sao chép **Page Access Token** (chỉ hiện một lần).
  3. **Page ID**: ghi ngay dưới tên Trang trong màn hình này, hoặc Fanpage → Giới thiệu → Minh bạch trang → ID Trang.
- **Thông tin cần lưu:** `FACEBOOK_PAGE_ID`, `FACEBOOK_PAGE_ACCESS_TOKEN`.
- **Token dài hạn:** token tạo từ màn hình Messenger của App thường không hết hạn theo giờ; nếu chị tạo bằng Graph API Explorer thì phải đổi sang token dài hạn (Access Token Debugger: https://developers.facebook.com/tools/debug/accesstoken/ → *Extend Access Token*, rồi gọi `GET /me/accounts` để lấy Page token). Cách bền vững nhất cho vận hành lâu dài: tạo **System User** trong Business Settings → Users → System users, gán Trang + App, tạo token với quyền `pages_messaging`, `pages_manage_metadata`, `pages_show_list`, `business_management`.
- **Kiểm tra:** dán token vào Access Token Debugger → Type = **Page**, Expires = Never (hoặc ngày xa), Scopes có `pages_messaging`.
- **Xử lý lỗi:** token Type = User → chị đang dùng nhầm User token; tạo lại ở bước 3.2.

## 4. Quyền truy cập, Business Verification và App Review

- **Mục đích:** ở chế độ Development, App chỉ nhắn được với người có vai trò trong App (Admin/Developer/Tester). Muốn trả lời **mọi khách hàng** cần quyền **Advanced Access** qua App Review.
- **Quyền cần xin:** `pages_messaging` (bắt buộc), `pages_manage_metadata` (đăng ký webhook cho Trang), `pages_show_list`, `business_management` (phụ thuộc của `pages_messaging`). Tùy chọn: **Human Agent** (trả lời trong 7 ngày bằng tag `HUMAN_AGENT`).
- **Đường dẫn:**
  - Business Verification: https://business.facebook.com/settings/security → *Business verification* → Start verification (giấy phép ĐKKD **CÔNG TY TNHH PHÁT ÂM HAY**, địa chỉ, số điện thoại/tên miền doanh nghiệp).
  - App Review: App Dashboard → **App Review → Permissions and Features** → Request Advanced Access cho từng quyền.
- **Thao tác khi nộp:** mô tả cách dùng (CSKH đọc tin khách nhắn Fanpage và trả lời thủ công trong CRM nội bộ), quay **screencast** thao tác: khách nhắn Trang → tin hiện trong CRM → CSKH trả lời → tin hiện trên Messenger.
- **Kết quả mong đợi:** trạng thái quyền chuyển sang **Advanced Access**; App chuyển sang **Live** (công tắc App Mode).
- **Kiểm tra:** App Review → Permissions: `pages_messaging` = Advanced.
- **Xử lý lỗi:** bị từ chối → đọc lý do, bổ sung video rõ ràng hơn; Business chưa xác minh → hoàn tất bước xác minh trước.
- **Trong thời gian chờ duyệt:** thêm nhân viên test vào App Roles → Roles (Tester) để chạy thử với tài khoản của họ.

## 5. Đưa CRM lên HTTPS (khi chạy localhost dùng tunnel)

- **Mục đích:** Meta chỉ gọi webhook qua **HTTPS công khai**.
- **Thực tế (server thật):** dùng tên miền có SSL, ví dụ `https://crm.phatamhay.com`.
- **Chạy thử trên máy (localhost):** dùng một trong hai:
  - **ngrok:** cài từ https://ngrok.com/download, đăng ký lấy authtoken, chạy `ngrok config add-authtoken <TOKEN>` rồi `ngrok http 8000`.
  - **Cloudflare Tunnel:** cài `cloudflared`, chạy `cloudflared tunnel --url http://localhost:8000`.
  - Sao chép địa chỉ dạng `https://xxxx.ngrok-free.app`.
- **Cấu hình Django cho tên miền tunnel** (xem mục 6): thêm vào `DJANGO_ALLOWED_HOSTS` và `DJANGO_CSRF_TRUSTED_ORIGINS`.
- **Kiểm tra:** mở `https://xxxx.ngrok-free.app/accounts/login/` thấy trang đăng nhập CRM.
- **Xử lý lỗi:** “DisallowedHost” → chưa thêm host vào `DJANGO_ALLOWED_HOSTS`; địa chỉ ngrok bản miễn phí đổi mỗi lần chạy → phải cập nhật lại Callback URL ở mục 7.

## 6. Cấu hình biến môi trường (.env)

- **Mục đích:** đưa thông tin bí mật vào CRM mà **không ghi vào code**.
- **Thao tác:** sao chép `.env.example` thành file **`.env`** đặt cạnh `manage.py` rồi điền giá trị. CRM **tự đọc file `.env`** mỗi lần khởi động (không cần đặt lại biến trong từng cửa sổ terminal). File `.env` đã nằm trong `.gitignore`, không được commit.

```bash
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,xxxx.ngrok-free.app
DJANGO_CSRF_TRUSTED_ORIGINS=https://xxxx.ngrok-free.app
FACEBOOK_VERIFY_TOKEN=pah-webhook-2026-chuoi-tu-dat       # chị tự đặt, dài và khó đoán
FACEBOOK_APP_SECRET=<App Secret ở mục 2>
FACEBOOK_PAGE_ID=<Page ID ở mục 3>
FACEBOOK_PAGE_ACCESS_TOKEN=<Page Access Token ở mục 3>
FACEBOOK_GRAPH_API_VERSION=v26.0
FACEBOOK_ALLOW_HUMAN_AGENT_TAG=False                      # chỉ True khi Meta đã duyệt Human Agent
```

Windows PowerShell (mỗi phiên terminal): `$env:FACEBOOK_PAGE_ID = "123..."` … rồi `python manage.py runserver`.
macOS/Linux: `export FACEBOOK_PAGE_ID=123...` hoặc nạp file: `set -a; source .env; set +a`.

- **Kết quả mong đợi:** trang **Tin nhắn Facebook** trong CRM hiển thị “Nhận tin: Đã cấu hình · Gửi tin: Đã cấu hình”.
- **Kiểm tra:** bấm **Kiểm tra kết nối** → thông báo “Kết nối Graph API thành công: Trang “Phát Âm Hay” (ID …)”.
- **Xử lý lỗi:** vẫn báo “Chưa cấu hình” → biến chưa được nạp vào đúng terminal đang chạy `runserver`; khởi động lại server sau khi đặt biến.

## 7. Tạo Webhook và đăng ký Fanpage với App

- **Mục đích:** Meta đẩy tin nhắn mới về CRM ngay khi khách nhắn.
- **Đường dẫn:** App Dashboard → **Messenger → Messenger API Settings → Configure webhooks** (hoặc **Webhooks** → chọn **Page**).
- **Thao tác:**
  1. **Callback URL:** `https://<tên-miền>/crm/facebook/webhook/` (có dấu `/` cuối).
  2. **Verify Token:** đúng giá trị `FACEBOOK_VERIFY_TOKEN`.
  3. Bấm **Verify and Save** (CRM phải đang chạy).
  4. Ở mục **Webhook fields / Subscriptions**, bật: `messages`, `message_echoes`, `message_deliveries`, `message_reads` (tùy chọn `messaging_postbacks`).
  5. Ở mục **Generate access tokens**, cạnh Trang Phát Âm Hay, bấm **Add subscriptions** và chọn các field trên → Trang được đăng ký nhận webhook cho App này.
- **Kết quả mong đợi:** Meta báo xác minh thành công; Trang hiển thị các field đã đăng ký.
- **Kiểm tra:** gõ trên trình duyệt `https://<tên-miền>/crm/facebook/webhook/?hub.mode=subscribe&hub.verify_token=<token>&hub.challenge=123` → trang chỉ hiện `123`.
- **Xử lý lỗi:**
  - “The URL couldn't be validated” → CRM chưa chạy/URL sai/HTTPS lỗi/token không khớp (CRM trả 403).
  - Webhook POST bị 403 trong log server → `FACEBOOK_APP_SECRET` sai (chữ ký `X-Hub-Signature-256` không khớp).

## 8. Kiểm tra nhận và gửi tin nhắn

**Nhận tin**
1. Dùng một tài khoản Facebook (Tester nếu App còn Development) nhắn cho Fanpage: “Cho mình hỏi học phí khóa Nền Tảng”.
2. CRM → **Tin nhắn Facebook**: xuất hiện hội thoại mới, nhóm nội dung gợi ý “Hỏi học phí”, nhãn **Chưa tiếp nhận**.
3. Mở hội thoại → **Đánh dấu đã tiếp nhận** → liên kết Lead có sẵn hoặc **Tạo Lead mới** (bắt buộc SĐT).

**Gửi tin**
1. Trong hội thoại, nhập “Chào bạn, học phí … ” → **Gửi**.
2. Kết quả đúng: bong bóng tin hiện trạng thái **Đã gửi**, sau vài giây **Đã nhận/Đã xem** (nếu đã đăng ký field delivery/read).
3. Mở Messenger của tài khoản khách: thấy tin trả lời.

## 9. Kịch bản kiểm thử thực tế với Fanpage

| Tình huống | Cách làm | Kết quả cần đạt |
|---|---|---|
| Khách gửi tin đến Page | Nhắn 1 tin từ tài khoản test | CRM có hội thoại, nội dung đúng, “Chưa tiếp nhận” |
| Khách gửi nhiều tin liên tiếp | Gửi 3 tin nhanh | 3 tin trong **một** hội thoại, không trùng |
| CSKH trả lời từ CRM | Gửi 1 tin trong CRM | Tin xuất hiện trên Messenger, CRM ghi “Đã gửi” + message ID |
| CSKH trả lời nhiều lần | Gửi 2–3 tin | Lịch sử hiển thị đủ, đúng thứ tự thời gian |
| Khách gửi hình ảnh | Gửi ảnh từ Messenger | Bong bóng hiển thị ảnh (loại `image`) hoặc link tệp |
| PSID chưa liên kết | Tài khoản mới nhắn | Hiển thị “Chưa xác minh”, khung đối chiếu/tạo Lead |
| PSID đã liên kết Lead | Liên kết rồi khách nhắn tiếp | Tin mới tự gắn Lead; nút **Mở hồ sơ Lead** mở đúng hồ sơ |
| Token không hợp lệ | Đặt sai `FACEBOOK_PAGE_ACCESS_TOKEN`, khởi động lại, gửi tin | Tin “Gửi thất bại”, lỗi “Page Access Token không hợp lệ… (Mã 190)”; Kiểm tra kết nối báo lỗi |
| Webhook không hoạt động | Tắt tunnel 3 ngày hoặc gỡ đăng ký Trang | Banner cảnh báo “Không nhận được sự kiện webhook từ …” |
| Thiếu quyền Meta | Token không có `pages_messaging` | Lỗi mã 10/200/230 kèm tên quyền còn thiếu |
| Khách nhắn ngoài cửa sổ cho phép | Hội thoại có tin cuối > 24 giờ | Ô trả lời bị khóa, nếu gửi → “Không gửi (ngoài chính sách)”, **không** gọi API |
| Meta gửi lại webhook | (Meta tự gửi lại khi CRM phản hồi chậm) | `FACEBOOK_WEBHOOK_EVENT.delivery_count` tăng, không thêm tin trùng |
| API gửi tin thất bại | Ngắt mạng server rồi gửi | Trạng thái “Gửi thất bại” (mã NETWORK), không đánh dấu đã gửi |

Kiểm tra nhanh trong Django Admin (Quản lý): *Sự kiện webhook Facebook*, *Tin nhắn Facebook gửi đi* – xem mã lỗi, số lần Meta gửi.

## 10. Xử lý lỗi token, webhook và quyền

| Mã lỗi Meta | Ý nghĩa | Cách xử lý |
|---|---|---|
| 190 / 102 | Token hết hạn/không hợp lệ (đổi mật khẩu, gỡ quyền App…) | Tạo token mới (mục 3), cập nhật biến, khởi động lại |
| 10 / 200 / 230 | Thiếu quyền `pages_messaging`, chưa Advanced Access, không phải quản trị Trang | Kiểm tra App Review, quyền trên Trang, tạo lại token |
| 10 – 2018278 | Ngoài cửa sổ 24 giờ | Chờ khách nhắn lại hoặc liên hệ kênh khác (Zalo/điện thoại); chỉ dùng HUMAN_AGENT khi được duyệt |
| 551 | Khách không nhận được tin (chặn Trang…) | Liên hệ khách qua kênh khác |
| 368 / 10 – 1893063 | Trang bị hạn chế gửi tin | Kiểm tra Account Quality trong Meta Business Suite |
| 4 / 613 | Vượt giới hạn tốc độ | Chờ vài phút rồi gửi lại |
| 403 ở webhook | Sai Verify Token (GET) hoặc App Secret (POST) | So khớp biến môi trường với App Dashboard |
| 100 – *Invalid appsecret_proof* | `FACEBOOK_APP_SECRET` không thuộc App đã sinh token (token tạo từ Graph API Explorer/App khác) hoặc dán sai | Lấy App Secret ở App settings → Basic của **đúng App** đã tạo token, hoặc tạo lại token trong chính App đó. Webhook cũng cần đúng App Secret này |
| 100 – *Object does not exist … missing permission / pages_read_engagement* | Dùng **User** token thay cho **Page** token, hoặc `FACEBOOK_PAGE_ID` không phải Trang của token | Tạo Page Access Token ở Messenger API Settings → Generate token; nút “Kiểm tra kết nối” sẽ chỉ ra token đang thuộc tài khoản/Trang nào |
| Banner “Chưa cấu hình” dù đã đặt biến | Biến đặt ở cửa sổ terminal khác với cửa sổ chạy `runserver` | Dùng file `.env` (CRM tự đọc), khởi động lại server |
| “Chưa nhận được sự kiện webhook nào” | Meta không gọi được `127.0.0.1`/`localhost` | Chạy ngrok/Cloudflare Tunnel, khai báo Callback URL HTTPS, đăng ký Trang (mục 5, 7) |

## 11. Chuyển từ thử nghiệm sang thực tế

1. Hoàn tất Business Verification và App Review (mục 4); bật App Mode = **Live**.
2. Triển khai CRM lên server có tên miền + SSL; đặt `DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY` mới, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`.
3. Dùng token của **System User** (không phụ thuộc tài khoản cá nhân).
4. Đổi Callback URL sang tên miền thật, Verify lại, kiểm tra các field đã đăng ký.
5. Chạy lại toàn bộ bảng kịch bản ở mục 9 với một khách thật (nhân viên dùng tài khoản cá nhân không có vai trò trong App).
6. Sao lưu `db.sqlite3` và thư mục `media/` định kỳ.

**Bảo mật:** không gửi App Secret/token qua chat, email hay commit Git; nếu lộ, vào App settings → Basic → **Reset** App Secret và tạo lại Page token.
