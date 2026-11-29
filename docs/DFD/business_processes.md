# Quy trình nghiệp vụ & luồng dữ liệu (theo DFD đã đồng bộ)

Tài liệu DFD gốc có chú thích đồng bộ: [`../DATA_FLOW_DIAGRAM_v2.docx`](../DATA_FLOW_DIAGRAM_v2.docx). Các sơ đồ Context, Level 0, Level 1 giữ nguyên; mã nguồn đã được chỉnh để bám đúng các luồng/kho trong sơ đồ.

## 1. DFD Level 0 (rút gọn – theo hiện thực)

```mermaid
flowchart LR
  HV([EE-01 Học viên]) ; CS([EE-02 CSKH]) ; GV([EE-03 Giáo viên]) ; TG([EE-04 Trợ giảng]) ; QL([EE-05 Quản lý]) ; FB([EE-06 Facebook])
  P1((1.0 Tuyển sinh & Lead)) ; P2((2.0 Đào tạo & Vận hành)) ; P3((3.0 Học tập & Đánh giá)) ; P4((4.0 Theo dõi & Chăm sóc))
  D1[(D1 Lead & Nhật ký tư vấn)] ; D2[(D2 Hồ sơ học viên)] ; D3[(D3 Khóa học & Lớp học)] ; D4[(D4 Bài tập & Bài nộp)] ; D5[(D5 Feedback)] ; D6[(D6 Hồ sơ & Danh mục phát âm)] ; D7[(D7 Chăm sóc học viên)]
  FB -- tin nhắn đến --> P1
  CS -- tư vấn, xác nhận ĐK & thanh toán, xác minh người gửi --> P1
  GV -- kết quả đánh giá đầu vào --> P1
  P1 <--> D1
  P1 -- đăng ký đã xác nhận --> P2
  QL -- khóa học, lớp, lịch, phân công --> P2
  CS -- xếp lớp --> P2
  TG -- điểm danh --> P2
  P2 <--> D2
  P2 <--> D3
  P2 -- lớp, học viên --> P3
  GV -- đề bài, feedback, lỗi phát âm --> P3
  TG -- feedback nháp --> P3
  HV -- bài nộp (link) --> P3
  P3 <--> D4
  P3 <--> D5
  P3 <--> D6
  P3 -- feedback đã duyệt, tiến độ phát âm --> HV
  P3 -- tình hình học tập --> P4
  HV -- yêu cầu hỗ trợ, tin nhắn --> P4
  CS -- xử lý dịch vụ, chăm sóc --> P4
  TG -- hỗ trợ học tập --> P4
  P4 <--> D7
  P1 & P2 -- báo cáo tổng hợp --> QL
```

## 2. Vòng đời trạng thái

### 2.1 Lead (D1) – tách biệt với Enrollment
```mermaid
stateDiagram-v2
  [*] --> NEW
  NEW --> CONSULTING: ghi nhật ký tư vấn (tự động)
  CONSULTING --> REGISTERED: CSKH xác nhận ĐK + đã thanh toán (log REGISTRATION_CONFIRMED)
  NEW --> REGISTERED: CSKH xác nhận ĐK + đã thanh toán
  REGISTERED --> CONVERTED: chuyển đổi (tạo/liên kết Student + Enrollment PAID/WAITLISTED)
  NEW --> NOT_CONTINUING
  CONSULTING --> NOT_CONTINUING
  NOT_CONTINUING --> CONSULTING: CSKH cập nhật khi khách quay lại
  CONVERTED --> [*]
```

### 2.2 Enrollment (D3) – đăng ký và thanh toán là hai trường riêng
```mermaid
stateDiagram-v2
  [*] --> PENDING: CSKH tạo (UNPAID)
  PENDING --> WAITLISTED: xác nhận (bắt buộc PAID)
  [*] --> WAITLISTED: từ chuyển đổi Lead (PAID)
  WAITLISTED --> WAITLISTED: xếp vào lớp chưa mở = giữ chỗ (có class_id)
  WAITLISTED --> ACTIVE: xếp vào lớp đang chạy / Quản lý mở lớp
  ACTIVE --> COMPLETED: lớp kết thúc
  WAITLISTED --> CANCELLED
  PENDING --> CANCELLED
  ACTIVE --> WAITLISTED: lớp bị hủy (bỏ class_id)
```
`payment_status`: UNPAID → PAID (CSKH xác nhận, không thanh toán trực tuyến).

### 2.3 Lớp học (D3) – tách biệt với trạng thái học viên trong lớp
```mermaid
stateDiagram-v2
  [*] --> PLANNED
  PLANNED --> WAITING: có đăng ký giữ chỗ
  PLANNED --> OPEN: Quản lý mở lớp
  WAITING --> OPEN: Quản lý mở lớp (cần GV, buổi học, đủ sĩ số tối thiểu – hoặc Quản lý chủ động mở sớm)
  OPEN --> IN_PROGRESS
  OPEN --> CANCELLED
  IN_PROGRESS --> COMPLETED
  PLANNED --> CANCELLED
  WAITING --> CANCELLED
```

### 2.4 Bài nộp & Feedback (D4, D5)
```mermaid
stateDiagram-v2
  state "SUBMISSION" as S {
    [*] --> SUBMITTED
    [*] --> LATE: quá hạn
    SUBMITTED --> UNDER_REVIEW: có feedback nháp/chờ duyệt
    LATE --> UNDER_REVIEW
    UNDER_REVIEW --> REVIEWED: feedback được duyệt
  }
  state "FEEDBACK" as F {
    [*] --> DRAFT: GV/TA soạn
    DRAFT --> PENDING_REVIEW: gửi duyệt
    PENDING_REVIEW --> APPROVED: GV phụ trách duyệt
    PENDING_REVIEW --> REJECTED
    REJECTED --> DRAFT: sửa lại
    DRAFT --> APPROVED: GV tự duyệt
  }
```
Học viên chỉ thấy Feedback **APPROVED**. Feedback (D5) không thay thế hồ sơ phát âm (D6).

### 2.5 Lỗi phát âm của học viên (D6)
```mermaid
stateDiagram-v2
  [*] --> NEW: GV ghi nhận (lịch sử NULL→NEW)
  NEW --> IMPROVING
  IMPROVING --> IMPROVED
  IMPROVED --> [*]
```
Lỗi cùng mã đang mở → bổ sung ghi chú, không tạo trùng. Trợ giảng không xác nhận lỗi phát âm.

### 2.6 Yêu cầu hỗ trợ (D7)
```mermaid
stateDiagram-v2
  [*] --> NEW: HV gửi trên cổng / nhân sự tạo thay
  NEW --> IN_PROGRESS: phân công (dịch vụ → CSKH, học tập → TA của lớp)
  IN_PROGRESS --> WAITING_RESPONSE
  WAITING_RESPONSE --> IN_PROGRESS
  IN_PROGRESS --> RESOLVED: bắt buộc ghi kết quả
  WAITING_RESPONSE --> RESOLVED
  RESOLVED --> CLOSED
  RESOLVED --> IN_PROGRESS: mở lại
  NEW --> CLOSED
```
Mỗi thay đổi trạng thái/người phụ trách → TICKET_HISTORY trong cùng transaction.

## 3. Tuần tự chính

### 3.1 Tuyển sinh → học viên
```mermaid
sequenceDiagram
  actor CS as CSKH
  actor GV as Giáo viên
  participant P1 as 1.0 (crm.services)
  participant P2 as 2.2 (training.services)
  CS->>P1: tạo Lead (kiểm tra trùng SĐT/email chuẩn hóa)
  CS->>P1: ghi nhật ký tư vấn → CONSULTING
  GV->>P1: kết quả đánh giá đầu vào
  CS->>P1: xác nhận đăng ký + đã thanh toán → REGISTERED
  CS->>P1: chuyển đổi (chọn khóa học)
  P1->>P2: admit_converted_lead (cùng transaction)
  P2-->>P1: Student (D2) + Enrollment PAID/WAITLISTED (D3)
  P1-->>CS: Lead CONVERTED
```

### 3.2 Facebook (bản cũ – chỉ inbound, đã thay bằng mục 4.3)
```mermaid
sequenceDiagram
  participant FB as Facebook Page
  participant WH as /crm/facebook/webhook/
  actor CS as CSKH
  FB->>WH: POST (X-Hub-Signature-256)
  WH->>WH: kiểm chữ ký, bỏ echo, lưu UNVERIFIED (idempotent)
  CS->>WH: xác minh người gửi
  alt Lead
    WH-->>CS: liên kết/ tạo Lead (cần SĐT) → LEAD
  else Học viên
    WH-->>CS: liên kết Student (+ Conversation cùng học viên) → STUDENT
  else Không liên quan
    WH-->>CS: IGNORED
  end
  CS-->>FB: trả lời trực tiếp trên Facebook (ngoài CRM)
```

### 3.3 Bài tập → Feedback
```mermaid
sequenceDiagram
  actor GV as Giáo viên
  actor HV as Học viên
  actor TG as Trợ giảng
  GV->>D4: tạo nháp, giao bài (Recipient cho mỗi Enrollment ACTIVE)
  HV->>D4: nộp link Drive/Cloud (kiểm tra tên miền, số lần nộp, is_final)
  TG->>D5: feedback nháp → PENDING_REVIEW (Submission UNDER_REVIEW)
  GV->>D5: duyệt → APPROVED (Submission REVIEWED)
  GV->>D6: ghi nhận lỗi phát âm theo danh mục
  HV->>D5: xem feedback đã duyệt, tiến độ phát âm
```


## 4. Cập nhật luồng nghiệp vụ 22/11/2026

### 4.1 Care: Conversation và Care Ticket
```
Học viên ──tin nhắn──▶ CONVERSATION/MESSAGE ◀──trả lời── CSKH (+ Trợ giảng khi có Ticket học tập)
CSKH ── vấn đề cần theo dõi ──▶ CARE_TICKET (phân công, hạn xử lý) ──▶ TICKET_HISTORY (mỗi lần đổi trạng thái/người)
Ticket: Mới → Đang xử lý → (Chờ phản hồi) → Đã giải quyết → Đã đóng
```
Không tự động tạo Ticket cho mọi tin nhắn. `CARE_ACTIVITY` là bảng legacy (chỉ đọc).

### 4.2 Đánh giá đầu vào (CSKH ↔ Giáo viên)
```
CSKH ── tạo yêu cầu (ghi âm/tài liệu/bài làm, chọn GV) ──▶ PLACEMENT_ASSESSMENT [Chờ đánh giá]
GV  ── tiếp nhận ──▶ [Đã tiếp nhận] ── bắt đầu ──▶ [Đang đánh giá] ── lưu nháp / gửi kết quả ──▶ [Đã có kết quả]
     └─ khi gửi: cập nhật LEAD.initial_assessment + CONSULTATION_LOG (Kiểm tra đầu vào)
CSKH ── xem kết quả, khóa học đề xuất ──▶ tiếp tục tư vấn / xác nhận đăng ký
CSKH: hủy (có lý do) / đổi GV khi yêu cầu chưa có kết quả · Quản lý: mở lại kết quả đã gửi (lưu ảnh chụp cũ)
Mọi thao tác ──▶ PLACEMENT_ASSESSMENT_HISTORY
```

### 4.3 Facebook Messenger hai chiều
```
Khách ──tin nhắn──▶ Fanpage ──Webhook (X-Hub-Signature-256)──▶ /crm/facebook/webhook/
   ──▶ FACEBOOK_WEBHOOK_EVENT (event_key UNIQUE; gửi lại → tăng delivery_count, không xử lý lại)
   ──▶ FACEBOOK_INBOUND_MESSAGE (mid UNIQUE; PSID đã liên kết Lead/HV thì kế thừa; chưa liên kết → "Chưa xác minh")
CSKH ── mở hội thoại theo PSID ── nhập trả lời ──▶ kiểm tra cửa sổ 24 giờ (hoặc 7 ngày với HUMAN_AGENT nếu được duyệt)
   ├─ ngoài cửa sổ ──▶ FACEBOOK_OUTBOUND_MESSAGE [Không gửi] (không gọi API)
   └─ trong cửa sổ ──▶ Graph API POST /{page-id}/messages
          ├─ có message_id ──▶ [Đã gửi]  ── webhook delivery/read ──▶ [Đã nhận]/[Đã xem]
          └─ lỗi ──▶ [Gửi thất bại] + mã lỗi Meta (token, quyền, chính sách…)
Trả lời trực tiếp trên Fanpage (ngoài CRM) ──echo──▶ FACEBOOK_OUTBOUND_MESSAGE (nguồn "Trang trả lời ngoài CRM")
```

### 4.4 Lớp học – buổi học – bài tập – chấm bài
```
Quản lý tạo lớp, phân công GV/TA ──▶ CLASS, CLASS_STAFF
Quản lý/GV phụ trách thêm buổi (ngày, giờ, nội dung, link phòng riêng, trạng thái) ──▶ SESSION
GV giao bài cho đúng buổi ──▶ ASSIGNMENT(session_id) ──▶ ASSIGNMENT_RECIPIENT (học viên đang học)
Học viên mở lớp → từng buổi (Bài 1, Bài 2…): nội dung, tài liệu, video, link phòng học, bài tập ──▶ nộp SUBMISSION
GV chấm (xem bài, nhập điểm + nhận xét, hoàn tất) ──▶ FEEDBACK(score) [Đã duyệt] → SUBMISSION [Đã chấm]
Học viên xem: đúng hạn/trễ hạn, chờ chấm/đã chấm, điểm, nhận xét
```
