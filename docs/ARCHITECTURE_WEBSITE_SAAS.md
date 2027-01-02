# Tuấn Mèo Studio — Đánh giá kiến trúc website, tài khoản và kinh doanh skill

**Mục tiêu** là xây dựng website giới thiệu sản phẩm, đăng ký, đăng nhập và quản lý tài khoản. Về sau, khách hàng có thể tải Studio, kích hoạt thiết bị và mua skill tạo video 2D, 3D.

**Đề xuất** là mô hình Hybrid SaaS. Website quản lý tài khoản và quyền sử dụng trên cloud. Studio dựng video trên máy khách hàng. Ưu tiên P0–P4 để kiểm chứng nhu cầu trước khi đầu tư vào đóng gói ứng dụng, thanh toán và phân phối skill.

Tài liệu ghi lại phương án thiết kế. Các điểm số, mức giá, tên miền và thời gian triển khai là giả định để đánh giá. Số liệu dựng video lấy từ lần kiểm thử Quán cà phê 3D.

## 1. Đánh giá kiến trúc hiện tại

| Thành phần | Hiện trạng | Hướng xử lý |
|---|---|---|
| Frontend | React 18, Vite, TypeScript | Giữ cho Studio |
| Giao diện | Tailwind CSS 4 | Dùng chung quy chuẩn màu sắc và kiểu chữ |
| Backend | Python FastAPI | Tiếp tục phục vụ Studio trên máy khách |
| Database | SQLite WAL, `studio.db` | Lưu dữ liệu cục bộ |
| Render | Remotion, FFmpeg | Tiếp tục dùng quy trình hiện tại |
| Đồ họa 3D | Three.js | Dùng cho các skill 3D |
| Quản lý tác vụ | JobManager, một lượt render đồng thời | Giữ giới hạn khi chạy local. Đánh giá lại nếu chuyển render lên cloud |
| Tài khoản và phân quyền | Chưa có cơ chế phân quyền theo người dùng | Bổ sung xác thực và kiểm tra quyền sở hữu |
| Bản quyền skill | Chưa có hệ thống cấp quyền thương mại | Quản lý quyền theo tài khoản, gói và thiết bị |
| Landing page | Chưa có website giới thiệu độc lập | Xây mới |
| Thanh toán | Chưa tích hợp | Triển khai sau khi kiểm chứng nhu cầu |
| Quản trị | Chưa có trang quản trị khách hàng | Xây trang quản lý tài khoản, quyền và skill |

Studio hiện phục vụ một người dùng trên một máy. API, CLI và giao diện web dùng chung thư mục dự án, tài nguyên và bộ nhớ đệm. Các bảng tác vụ, kênh YouTube, lịch đăng và thư viện chưa phân vùng theo tài khoản. Giao diện bắt đầu theo dõi tác vụ ngay khi mở ứng dụng.

Nếu công khai API hiện tại, khách hàng có thể truy cập dữ liệu của nhau qua các endpoint dùng chung. Màn hình đăng nhập chỉ xác định danh tính. Mỗi thao tác đọc, sửa, tải xuống hoặc xóa dữ liệu còn cần kiểm tra quyền sở hữu ở phía máy chủ.

Nguồn kiểm tra trong dự án gồm [README](../README.md), [API FastAPI](../api/app.py), [cấu trúc SQLite](../api/db.py), [định tuyến Studio](../web/src/App.tsx) và [cấu hình frontend](../web/package.json).

## 2. So sánh phương án triển khai

| Tiêu chí | SaaS hoàn toàn trên cloud | Desktop | Hybrid SaaS |
|---|---|---|---|
| Đăng ký tài khoản | Có | Có thể tích hợp | Có |
| Dùng trên trình duyệt | Trực tiếp | Hạn chế | Website trực tiếp, dựng video cần cài Studio |
| Tải render trên máy chủ | Cao | Thấp | Thấp ở giai đoạn đầu |
| Hạ tầng ban đầu | Cao hơn | Thấp | Thấp |
| Bán skill | Tốt | Khá | Tốt |
| Quản lý thuê bao | Tốt | Khá | Tốt |
| Làm việc offline | Hạn chế | Tốt | Có thể hỗ trợ theo chính sách cấp quyền |
| Tận dụng mã hiện tại | Trung bình | Cao | Cao |
| Bảo vệ mã render | Tốt | Hạn chế | Hạn chế với phần chạy local |
| Điểm phù hợp | 7/10 | 8/10 | **9,5/10** |

Điểm số là đánh giá định tính theo chi phí, khả năng tận dụng hệ thống hiện tại và mục tiêu thương mại hóa.

### Ước tính tải render

Lần kiểm thử Quán cà phê 3D với video *Mua 2 tặng 1* dài 14,53 giây mất 202,9 giây khi tạo mới. Dựng lại với bộ nhớ đệm đầy đủ mất 7,1–8,2 giây. [Báo cáo kiểm thử trên web](archive/REPORT_CAFE_3D_WEB.md)

Giả sử 100 khách hàng tạo 5 video mới mỗi ngày, mỗi lượt mất khoảng 203 giây. Tổng tải là 500 × 203 = 101.500 giây, tương đương **28,2 giờ xử lý mỗi ngày**. Một máy có một lượt render đồng thời sẽ thiếu công suất. Đây là kịch bản tính tải trên cấu hình đã đo, chưa tính khác biệt phần cứng, độ dài video hay tỷ lệ dùng lại bộ nhớ đệm.

Hybrid SaaS tận dụng CPU, GPU và RAM của khách hàng. Máy chủ trung tâm tập trung vào xác thực, cấp quyền, phân phối skill và quản lý thuê bao.

## 3. Kiến trúc tổng thể

```mermaid
flowchart TB
    U["Khách hàng"] --> LAND["Landing page"]
    LAND --> AUTH["Đăng ký và đăng nhập"]
    AUTH --> PORTAL["Trang quản lý tài khoản"]
    subgraph CLOUD["Cloud"]
        PORTAL --> API["Business API"]
        ADMIN["Trang quản trị"] --> API
        API --> DB[("PostgreSQL")]
        API --> LICENSE["Quyền sử dụng và thiết bị"]
        API --> PAYMENT["Thanh toán"]
        API --> SKILL["Kho skill"]
        SKILL --> STORAGE["Lưu trữ gói skill"]
    end
    subgraph LOCAL["Máy khách hàng"]
        STUDIO["Tuấn Mèo Studio"] --> ENGINE["FastAPI local"]
        ENGINE --> RENDER["Remotion · Three.js · FFmpeg"]
        ENGINE --> LOCALDB[("SQLite")]
        RENDER --> FILES["Video và tài nguyên"]
    end
    PORTAL -->|"Tải và mở Studio"| STUDIO
    ENGINE -->|"Xác thực thiết bị và quyền"| API
    STORAGE -->|"Tải gói đã được cấp quyền"| ENGINE
```

| Cloud quản lý | Máy khách hàng xử lý |
|---|---|
| Tài khoản, đăng nhập, hồ sơ | Dự án và thư viện cá nhân |
| Gói dịch vụ, thuê bao, thanh toán | Dựng video 2D và 3D |
| Giấy phép, thiết bị, thu hồi quyền | Tạo giọng đọc local, ghép âm thanh, FFmpeg |
| Danh mục skill, phiên bản, cập nhật | Tài nguyên đã tải và bộ nhớ đệm |
| Quản trị khách hàng | Video thành phẩm, token YouTube và lịch đăng |

Video và dự án mặc định lưu trên máy người dùng. Đồng bộ cloud chỉ thực hiện khi có tính năng tương ứng và người dùng đồng ý. Studio chạy trên địa chỉ loopback. Website cấp quyền tải và kích hoạt qua API cloud.

## 4. Công nghệ đề xuất

| Hạng mục | Công nghệ | Vai trò |
|---|---|---|
| Website | Next.js, TypeScript | Landing page, SEO, tài khoản, quản trị |
| UI | Tailwind CSS, shadcn/ui | Giao diện nhất quán |
| Hiệu ứng | Motion | Chuyển động trên trang giới thiệu |
| Xác thực | Supabase Auth | Đăng ký, đăng nhập, khôi phục mật khẩu |
| Database cloud | Supabase PostgreSQL | Hồ sơ, thiết bị, quyền, thuê bao |
| Business API | Next.js Route Handlers | Xử lý nghiệp vụ phía máy chủ trong MVP |
| Studio | React, Vite, FastAPI, SQLite | Giao diện, engine và dữ liệu cục bộ |
| Launcher | Tauri 2 | Đóng gói và khởi chạy engine Windows |
| Lưu trữ skill | Cloudflare R2 | Phân phối gói và tài nguyên |
| Hosting | Cloudflare hoặc Vercel | Triển khai website |
| Thanh toán Việt Nam | payOS hoặc SePay | Nhận thanh toán và webhook |
| Email giao dịch | Resend hoặc SMTP riêng | Xác thực, khôi phục và thông báo |
| Theo dõi lỗi | Sentry | Theo dõi sự cố production |
| CI/CD | GitHub Actions | Kiểm thử và triển khai |

Next.js phù hợp cho các trang tính năng, giới thiệu skill, blog, bảng giá và metadata khi chia sẻ lên Facebook hoặc Zalo. React và Vite tiếp tục phục vụ thao tác dựng video. Hai ứng dụng có thể phát hành độc lập. MVP chỉ cần một website Next.js và một hệ thống dữ liệu cloud.

## 5. Cấu trúc địa chỉ

Tên miền dưới đây dùng để minh họa.

| Địa chỉ | Chức năng |
|---|---|
| `tuanmeostudio.com/` | Landing page |
| `/pricing` | Bảng giá |
| `/skills` | Kho skill |
| `/showcase` | Video mẫu |
| `/blog` | Hướng dẫn và nội dung SEO |
| `/login`, `/register` | Đăng nhập, đăng ký |
| `/dashboard` | Hồ sơ, gói và thiết bị |
| `/admin` | Quản trị |
| `/api` | Business API |
| `cdn.tuanmeostudio.com` | Phân phối tài nguyên |
| `http://127.0.0.1:8000` | Studio trên máy khách |

## 6. UX/UI Landing page

Định vị Tuấn Mèo Studio là nền tảng sản xuất video hoạt hình tự động cho nhà sáng tạo nội dung. Dùng màu cam của Studio, nền trắng ngà, chữ lớn và video demo thật. Trên điện thoại, ưu tiên nút xem demo và đăng ký, đồng thời nêu rõ bước cài Studio để dựng video.

| Vị trí | Nội dung và hành động |
|---|---|
| Thanh điều hướng | Thương hiệu, Tính năng, Kho skill, Video mẫu, Bảng giá, Đăng nhập, Dùng thử ngay |
| Màn hình đầu | Tiêu đề “Biến ý tưởng thành video hoạt hình”, video *Mua 2 tặng 1*, nút Bắt đầu miễn phí và Xem demo |
| Thư viện video | Các video thật, thông tin skill, thời gian tạo, cấu hình máy, nút Thử tạo video tương tự |
| Ba bước | Nhập ý tưởng hoặc sửa lời thoại → Chọn skill → Xuất video |
| Kho skill | Stickman, 2D-on-3D, Quán cà phê 3D, video giải thích |
| Tính năng | Viết kịch bản, nhân vật, lồng tiếng, dựng video theo khả năng từng skill |
| Bảng giá | Free, Creator, Studio |
| Câu hỏi thường gặp | Cấu hình máy, cài đặt, quyền sử dụng, nơi lưu video |
| Cuối trang | Đăng ký để tạo video đầu tiên |

Ba ứng viên cho thư viện demo là *Mua 2 tặng 1*, *Bẫy Freeship* và *Mã QR*. Chọn bản đã qua kiểm tra chất lượng. Mỗi demo chỉ công bố thời gian đã đo trên cấu hình tương ứng. Mẫu Quán cà phê 3D hiện hỗ trợ chỉnh tám lời thoại và giá mỗi ly trong kịch bản mua hai tặng một.

## 7. Đăng ký và đăng nhập

```mermaid
flowchart TD
    A["Landing page"] --> B["Dùng thử miễn phí"]
    B --> C{"Phương thức đăng ký"}
    C --> D["Google"]
    C --> E["Email và mật khẩu"]
    E --> F["Xác thực email"]
    D --> G["Tạo tài khoản"]
    F --> G
    G --> H["Cấp gói Free"]
    H --> I["Dashboard"]
    I --> J["Tải Studio"]
    J --> K["Liên kết thiết bị"]
    K --> L["Chọn skill"]
    L --> M["Tạo video đầu tiên"]
```

| Ưu tiên xác thực | Chức năng |
|---|---|
| P0 | Đăng ký Google, email và mật khẩu, xác thực email, đăng nhập, quên và đặt lại mật khẩu, đăng xuất |
| P1 | Quản lý thiết bị, đăng xuất tất cả thiết bị, xác thực hai lớp cho quản trị viên, xóa tài khoản |
| P3 | Đăng nhập Facebook nếu có nhu cầu |

Các mức ưu tiên trong bảng thuộc riêng nhóm xác thực. Lộ trình toàn sản phẩm ở mục 13 đặt phần đăng nhập cơ bản tại P2 và kích hoạt thiết bị tại P7.

### Tài khoản Google và quyền YouTube

| Đăng nhập Studio | Kết nối YouTube |
|---|---|
| Xác định danh tính bằng email, tên và ảnh đại diện | Cấp quyền đăng video và đọc dữ liệu kênh |
| Thực hiện khi đăng nhập website | Thực hiện khi người dùng chọn kết nối kênh |
| Quản lý phiên trên cloud | Ưu tiên lưu thông tin cấp quyền tại máy khách |

Khách hàng có thể dùng Gmail A đăng nhập Studio và Gmail B, C quản lý các kênh YouTube. Hai luồng cần yêu cầu quyền riêng. Khi vận hành thương mại, cấu hình SMTP riêng cho email xác thực và khôi phục. [Google OAuth](https://supabase.com/docs/guides/auth/social-login/auth-google) · [SMTP](https://supabase.com/docs/guides/auth/auth-smtp)

## 8. Database và phân quyền

### PostgreSQL trên cloud

```mermaid
erDiagram
    USERS ||--|| PROFILES : has
    USERS ||--o{ DEVICES : owns
    USERS ||--o{ SUBSCRIPTIONS : subscribes
    USERS ||--o{ ORDERS : creates
    USERS ||--o{ ENTITLEMENTS : receives
    PLANS ||--o{ SUBSCRIPTIONS : defines
    PLANS ||--o{ PLAN_SKILLS : includes
    SKILLS ||--o{ PLAN_SKILLS : belongs
    SKILLS ||--o{ SKILL_VERSIONS : versions
    SKILLS ||--o{ ENTITLEMENTS : grants
    ORDERS ||--o{ PAYMENTS : receives
    USERS ||--o{ USAGE_EVENTS : generates
    USERS ||--o{ AUDIT_LOGS : acts
```

| Bảng | Mục đích |
|---|---|
| `auth.users` | Tài khoản đăng nhập |
| `profiles` | Hồ sơ người dùng |
| `plans`, `subscriptions` | Gói dịch vụ, thuê bao và hạn sử dụng |
| `devices` | Thiết bị đã kích hoạt |
| `skills`, `skill_versions` | Danh mục và phiên bản skill |
| `plan_skills` | Skill thuộc từng gói |
| `entitlements` | Quyền sử dụng skill của từng tài khoản |
| `orders`, `payments` | Đơn hàng và giao dịch |
| `usage_events` | Thống kê sử dụng |
| `audit_logs` | Nhật ký thao tác quản trị |

MVP ưu tiên tài khoản, hồ sơ, thiết bị, skill và quyền sử dụng. Bật Row Level Security cho bảng dữ liệu cá nhân. API lấy danh tính từ phiên đã xác thực và kiểm tra quyền trên từng bản ghi. Kiểm thử bằng hai tài khoản với thao tác đọc, sửa và xóa chéo. [Tài liệu Row Level Security](https://supabase.com/docs/guides/database/postgres/row-level-security)

### SQLite trên máy khách

Giữ dự án, tác vụ render, kênh YouTube, lịch đăng, thư viện, số liệu video, kế hoạch nội dung và bộ nhớ đệm. Nếu nhiều tài khoản dùng chung máy, mỗi tài khoản cần vùng dữ liệu riêng gồm cả file dự án, SQLite, token và cache. Khi nâng cấp, cần xác định chủ sở hữu dữ liệu cũ trước khi liên kết tài khoản.

## 9. Kho skill và cấp quyền

Quán cà phê 3D là mẫu đã tích hợp. Danh mục mở rộng dự kiến gồm Stickman Basic, Stickman Premium, Office 3D, Street 3D, Finance Explainer, Psychology, Business Story, Product Review và Education.

### Cấu trúc gói đề xuất

```text
cafe-3d/
├── manifest.json
├── SKILL.md
├── preview.webp
├── demo.mp4
├── scenes/
├── characters/
├── backgrounds/
├── animations/
├── props/
├── audio/
├── templates/
└── tests/
```

Ví dụ manifest cho Quán cà phê 3D.

```json
{
  "id": "cafe-3d",
  "name": "Quán cà phê 3D",
  "version": "1.0.0",
  "engine": "2d-on-3d",
  "minEngineVersion": "1.0.0",
  "category": "commercial",
  "features": [
    "multi-camera",
    "character-animation",
    "prop-interaction",
    "facial-expression"
  ]
}
```

Trước khi cài, Studio kiểm tra quyền sử dụng, phiên bản engine và tính toàn vẹn của gói. Ưu tiên cấu hình, dữ liệu và tài nguyên được engine hỗ trợ. Giới hạn thực thi mã tùy ý tải từ mạng.

Kho skill có tìm kiếm, bộ lọc Tất cả, Miễn phí, 2D, 3D và Đã sở hữu. Mỗi thẻ hiển thị ảnh, tên, gói áp dụng, nút Xem demo và hành động Sử dụng hoặc Mở khóa theo quyền tài khoản.

## 10. Mô hình kinh doanh

Đề xuất kết hợp thuê bao tháng và mua skill riêng. Bảng giá dưới đây là giả thuyết để thử nghiệm thị trường.

| Tính năng | Free | Creator | Studio |
|---|---|---|---|
| Giá/tháng | 0đ | 149.000đ | 299.000đ |
| Thiết bị | 1 | 1 | 3 |
| Skill cơ bản | Có | Có | Có |
| Skill 2D nâng cao | — | Có | Có |
| Skill 3D | Demo | Một phần | Toàn bộ theo gói |
| Xuất 1080p | Có | Có | Có |
| Watermark | Có | — | — |
| Nhiều kênh, đăng tự động | — | Có | Có |
| Cập nhật skill | Cơ bản | Có | Có |

| Mua riêng | Giá thử nghiệm |
|---|---:|
| Skill 2D nâng cao | 99.000đ |
| Quán cà phê 3D | 199.000đ |
| Office 3D | 199.000đ |
| Combo 5 skill | 599.000đ |

Với render local, ưu tiên thu phí theo tính năng, skill và cập nhật. Việc giới hạn số video khi chạy offline và chống sao chép tài nguyên trên máy khách có giới hạn kỹ thuật. Giá trị thuê bao nên gắn với kho tài nguyên, cập nhật liên tục và hỗ trợ.

## 11. Cấu trúc mã nguồn

Đề xuất dùng chung repository và triển khai website độc lập.

```text
D:/TuanMeoStudio/
├── website/                    Website thương mại mới
│   ├── src/
│   │   ├── app/
│   │   │   ├── (marketing)/
│   │   │   ├── (auth)/
│   │   │   ├── dashboard/
│   │   │   ├── admin/
│   │   │   └── api/
│   │   ├── components/
│   │   └── lib/
│   └── public/
├── supabase/                   Database cloud mới
│   ├── migrations/
│   ├── policies/
│   └── seed.sql
├── desktop/                    Tauri Launcher ở P6
├── web/                        Studio hiện tại
├── api/                        FastAPI local
├── engine/                     Engine
├── remotion/                   Render
├── tests/
├── docs/
└── main.py
```

## 12. Chi phí vận hành

| Hạng mục | Mục tiêu hoặc điều kiện |
|---|---|
| Website, database và xác thực local | 0đ cho môi trường phát triển |
| Render trên máy khách | 0đ phí render cloud |
| Hosting và lưu trữ thử nghiệm | Có thể dùng hạn mức miễn phí |
| Tên miền riêng | Phát sinh phí |
| Email giao dịch | Phụ thuộc lưu lượng |
| Chứng thư ký ứng dụng Windows | Có thể phát sinh phí |

Mục tiêu MVP là 0đ chi phí dịch vụ trong môi trường thử nghiệm. Trước khi mở bán, cần kiểm tra hạn mức, giá và điều khoản thương mại của dịch vụ, giấy phép Remotion, FFmpeg, mô hình giọng nói, font, âm thanh và tài nguyên đồ họa. Chi phí vận hành thương mại cần tính sau khi xác định nhà cung cấp và lưu lượng.

## 13. Lộ trình triển khai và nghiệm thu

| Phase | Phạm vi | Điều kiện nghiệm thu | Ngày công |
|---|---|---|---:|
| P0 | Kiến trúc, design system, cấu trúc website | Website chạy độc lập với Studio | 0,5–1 |
| P1 | Landing page | Responsive, video demo và nút đăng ký hoạt động | 1–2 |
| P2 | Đăng ký, đăng nhập | Google, email, xác thực, khôi phục và đăng xuất | 1–2 |
| P3 | Database và phân quyền | Hai tài khoản bị chặn khi truy cập dữ liệu của nhau | 1–2 |
| P4 | Customer Dashboard | Xem và quản lý hồ sơ, gói, danh sách thiết bị | 1–2 |
| P5 | Kho skill | Xem demo, cấp quyền, tải gói hợp lệ | 2–3 |
| P6 | Đóng gói Studio | Cài và khởi chạy trên máy Windows sạch | 3–5 |
| P7 | License và thiết bị | Kích hoạt, thu hồi, xử lý hết hạn | 2–3 |
| P8 | Thanh toán | Kiểm thử giao dịch, webhook và xử lý thông báo trùng | 2–3 |
| P9 | Admin Dashboard | Quản lý khách hàng, quyền và skill | 2–3 |
| P10 | QA và triển khai | Kiểm thử hành trình từ đăng ký đến xuất video | 2–4 |

Tổng các hạng mục là 17,5–30 ngày công, làm tròn thành **18–30 ngày công** cho beta. P0–P4 dự kiến 4,5–9 ngày công. Thời gian đóng gói engine và kiểm thử nhiều cấu hình Windows có thể kéo dài hơn.

## 14. Công nghệ nên hoãn

Kubernetes, Kafka, Redis Cluster, microservices nhiều máy chủ, GPU cloud cho toàn bộ video và đồng bộ toàn bộ dự án lên cloud chỉ nên xem xét khi có số liệu tải thực tế. Dùng Supabase Auth để quản lý mật khẩu. Giữ frontend Studio hiện tại để giảm phạm vi thay đổi.

## 15. Kết luận

| Sản phẩm | Vai trò |
|---|---|
| Tuấn Mèo Website | Giới thiệu sản phẩm, thu hút khách hàng và quản lý tài khoản |
| Tuấn Mèo Studio | Sản xuất video trên máy khách hàng |
| Tuấn Mèo Skill Store | Phân phối và kinh doanh skill |

Ưu tiên **P0–P4** với Next.js, Tailwind, shadcn/ui, Supabase Auth và PostgreSQL. Mốc nghiệm thu đầu tiên là khách hàng xem demo, đăng ký, đăng nhập, khôi phục mật khẩu và quản lý hồ sơ riêng. Sau đó triển khai kho skill, bộ cài Tauri, cấp quyền thiết bị và thanh toán dựa trên nhu cầu thực tế.
