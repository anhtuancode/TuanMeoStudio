import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  Cloud,
  Gift,
  Info,
  Monitor,
  Play,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import { BrandLogo } from "@/components/auth/BrandLogo";
import { SkillCatalogSection } from "@/components/landing/SkillCatalogSection";

const ZALO_URL = process.env.NEXT_PUBLIC_ZALO_SUPPORT_URL || "https://zalo.me";

const MANUAL_PAINS = [
  "Tốn hàng giờ viết prompt vẽ từng cảnh rồi chờ tạo ảnh.",
  "Nhân vật mỗi cảnh một kiểu mặt, trang phục dễ bị biến dạng.",
  "Phải tự cắt ghép trên CapCut, căn chữ tránh thanh công cụ thủ công.",
];

const CATCLIP_GAINS = [
  "Nhập 1–2 câu ý tưởng, chọn Skill là hệ thống tự động toàn bộ phân cảnh.",
  "Nhân vật 2D-trên-3D giữ nguyên đường nét, biểu cảm xuyên suốt cả tập.",
  "Tự động chèn phụ đề, nhạc nền, hiệu ứng và xuất thẳng video sẵn sàng đăng.",
];

const THREE_STEPS = [
  {
    num: "1",
    time: "30 giây",
    timeGreen: false,
    title: "Nhập ý tưởng & chọn Skill",
    desc: "Gõ 1–2 câu nội dung bạn muốn kể, chọn phong cách hoạt hình phù hợp và giọng đọc AI tự nhiên.",
  },
  {
    num: "2",
    time: "45 giây",
    timeGreen: false,
    title: "Xem trước & tinh chỉnh cảnh",
    desc: "Hệ thống tự chia từng phân cảnh, gắn nhân vật 2D-trên-3D và chèn phụ đề. Bạn có thể đổi góc máy chỉ với 1 chạm.",
  },
  {
    num: "3",
    time: "45 giây",
    timeGreen: true,
    title: "Xuất video 9:16 sắc nét",
    desc: "Tải về file MP4 chuẩn YouTube Shorts, TikTok hoặc Reels (hoặc khung ngang 16:9) và đăng lên kênh ngay.",
  },
];

const LIGHTING_SAMPLES = [
  { label: "Ban ngày", src: "/images/previews/lighting-day.jpg" },
  { label: "Ban đêm", src: "/images/previews/lighting-night.jpg" },
  { label: "Camera CCTV", src: "/images/previews/lighting-cctv.jpg" },
];

const FAQS = [
  {
    q: "1. Tôi không biết code hay dựng phim chuyên nghiệp có dùng được không?",
    a: "Hoàn toàn được. Giao diện được thiết kế dành riêng cho người sáng tạo nội dung phổ thông: bạn chỉ cần gõ 1–2 câu ý tưởng, chọn Skill có sẵn và bấm nút xuất video.",
    open: true,
  },
  {
    q: "2. Máy tính cấu hình bình thường có chạy mượt các Skill không?",
    a: "Các gói Skill 2D và Stickman chạy mượt trên laptop CPU thường. Với Skill 3D chuyên sâu, bạn có thể dùng trên máy có GPU rời hoặc chạy trực tiếp trên Web Studio trực tuyến.",
  },
  {
    q: "3. Video xuất ra có bật kiếm tiền YouTube và tránh bản quyền không?",
    a: "Video được dựng từ kịch bản gốc của bạn kết hợp nhân vật đồng bộ, giọng đọc tự nhiên và âm thanh sạch bản quyền — đảm bảo tiêu chuẩn sáng tạo nội dung gốc của YouTube.",
  },
  {
    q: "4. Tôi có thể tùy chỉnh logo kênh, màu chữ và giọng đọc riêng không?",
    a: "Có. Bạn toàn quyền gắn logo kênh, đổi font/màu phụ đề, chọn giọng đọc tiếng Việt hoặc tiếng Anh và lưu thành preset riêng cho từng kênh.",
  },
  {
    q: "5. Khi gặp lỗi trong lúc cài đặt hoặc xuất video thì được hỗ trợ thế nào?",
    a: "Đội ngũ kỹ thuật CatClip hỗ trợ trực tiếp 1-1 qua Zalo và UltraViewer / TeamViewer cho đến khi bạn tự xuất thành công video đầu tiên.",
  },
];

export default function HomePage() {
  return (
    <div className="min-h-dvh bg-[#0B0E14] text-[#CBD5E1]">
      {/* 1. STICKY TOP NAVIGATION BAR (72px) */}
      <header className="sticky top-0 z-40 h-[72px] border-b border-[#232C3F] bg-[#0B0E14]/95 backdrop-blur-md">
        <div className="mx-auto flex h-full max-w-[1280px] items-center justify-between gap-4 px-5 lg:px-8">
          <BrandLogo href="/" />

          <nav
            aria-label="Điều hướng chính"
            className="hidden items-center gap-6 text-[0.8125rem] font-medium text-[#94A3B8] lg:flex"
          >
            <a href="#kho-skill" className="transition-colors hover:text-white">
              Kho Skill Ngách
            </a>
            <a href="#web-studio" className="transition-colors hover:text-white">
              Web Studio
            </a>
            <a href="#cach-hoat-dong" className="transition-colors hover:text-white">
              Cách hoạt động
            </a>
            <a href="#train-doc-quyen" className="transition-colors hover:text-white">
              Train Độc Quyền
            </a>
            <a href="#huong-dan" className="transition-colors hover:text-white">
              Hướng dẫn
            </a>
          </nav>

          <div className="flex shrink-0 items-center gap-2 sm:gap-2.5">
            <Link
              href="/login"
              className="inline-flex min-h-[38px] items-center px-2.5 text-xs font-medium text-[#CBD5E1] transition-colors hover:text-white sm:px-3 sm:text-[0.8125rem]"
            >
              Đăng nhập
            </Link>
            <Link
              href="/register"
              className="hidden min-h-[38px] items-center rounded-xl border border-[#232C3F] bg-[#141925] px-3.5 text-xs font-semibold text-white transition-colors hover:border-[#33415C] hover:bg-[#1C2333] sm:inline-flex"
            >
              Thử miễn phí
            </Link>
            <a
              href="#kho-skill"
              className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl bg-[#FF6B2C] px-3.5 text-xs font-semibold text-white shadow-[0_6px_20px_rgba(255,107,44,0.28)] transition-colors hover:bg-[#FF8049] sm:px-4"
            >
              <span>Xem Kho Skill</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
          </div>
        </div>
      </header>

      <main>
        {/* 2. HERO SECTION */}
        <section className="ambient-lp-hero border-b border-[#232C3F]/70">
          <div className="mx-auto grid max-w-[1200px] items-center gap-12 px-6 pb-20 pt-12 lg:grid-cols-12 lg:px-8 lg:pb-24 lg:pt-16">
            {/* Left Copy */}
            <div className="lg:col-span-6">
              <span className="inline-flex items-center gap-2 rounded-full border border-[#232C3F] bg-[#141925] px-3.5 py-1.5 text-xs font-medium text-[#CBD5E1]">
                <span className="h-2 w-2 rounded-full bg-[#10B981]" aria-hidden="true" />
                Hoạt hình 2D-trên-3D tự động • Không cần biết code
              </span>

              <h1 className="mt-5 font-headline text-4xl font-extrabold leading-[1.15] tracking-tight text-white sm:text-[2.85rem]">
                Từ 1 câu ý tưởng thành video hoạt hình{" "}
                <span className="text-[#FF6B2C]">chuẩn kênh lớn</span>{" "}
                trong 2 phút
              </h1>

              <p className="mt-5 max-w-xl text-[0.95rem] leading-relaxed text-[#94A3B8]">
                Chỉ cần gõ ngắn gọn câu chuyện của bạn và chọn phong cách dựng sẵn. Hệ thống tự động chia cảnh, giữ đồng bộ nhân vật 2D trong không gian 3D, lồng tiếng và xuất video 9:16 sắc nét — không tốn phí tạo ảnh AI từng khung hình.
              </p>

              <div className="mt-7 flex flex-wrap items-center gap-3">
                <a
                  href="#kho-skill"
                  className="inline-flex min-h-[48px] items-center gap-2 rounded-xl bg-[#FF6B2C] px-6 text-sm font-semibold text-white shadow-[0_6px_24px_rgba(255,107,44,0.3)] transition-colors hover:bg-[#FF8049]"
                >
                  <span>Khám phá Kho Skill</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </a>
                <Link
                  href="/register"
                  className="inline-flex min-h-[48px] items-center gap-2 rounded-xl border border-[#232C3F] bg-[#141925] px-5 text-sm font-semibold text-white transition-colors hover:border-[#10B981]/50 hover:bg-[#1C2333]"
                >
                  <Gift className="h-4 w-4 text-[#10B981]" aria-hidden="true" />
                  <span>Thử Skill Miễn Phí</span>
                </Link>
              </div>

              <dl className="mt-9 grid max-w-md grid-cols-3 gap-4 border-t border-[#232C3F] pt-6">
                <div>
                  <dt className="font-headline text-xl font-bold text-white">~2 phút</dt>
                  <dd className="mt-0.5 text-xs text-[#94A3B8]">Hoàn thiện 1 video</dd>
                </div>
                <div>
                  <dt className="font-headline text-xl font-bold text-[#10B981]">850+ kênh</dt>
                  <dd className="mt-0.5 text-xs text-[#94A3B8]">Đã tải &amp; vận hành</dd>
                </div>
                <div>
                  <dt className="font-headline text-xl font-bold text-[#FF6B2C]">100%</dt>
                  <dd className="mt-0.5 text-xs text-[#94A3B8]">Hỗ trợ cài đặt 1-1</dd>
                </div>
              </dl>
            </div>

            {/* Right Interactive Pipeline Showcase Card */}
            <div className="lg:col-span-6">
              <div className="rounded-2xl border border-[#232C3F] bg-[#141925]/95 p-5 shadow-[0_24px_64px_rgba(0,0,0,0.55)]">
                {/* Input idea box */}
                <div className="rounded-xl border border-[#232C3F] bg-[#0E121B] p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                    <span className="font-semibold text-[#94A3B8]">
                      Ý tưởng đầu vào (chỉ 1–2 câu)
                    </span>
                    <span className="rounded-md border border-[#FF6B2C]/30 bg-[#FF6B2C]/12 px-2 py-0.5 font-semibold text-[#FF8049]">
                      Skill: Quán Cà Phê 2D-3D
                    </span>
                  </div>
                  <p className="mt-2.5 text-xs leading-relaxed text-[#E2E8F0]">
                    &ldquo;Vì sao làm việc chăm chỉ cả tuần mà cuối tuần vẫn thấy mệt rã rời? Chàng trai áo cam gọi 3 ly cà phê để giữ tỉnh táo...&rdquo;
                  </p>
                </div>

                {/* Connector pill */}
                <div className="my-3.5 flex justify-center">
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-[#10B981]/30 bg-[#0D231E] px-3.5 py-1 text-[11px] font-semibold text-[#34D399]">
                    <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                    Tự động dựng 6 cảnh • Giữ chuẩn nhân vật
                  </span>
                </div>

                {/* Output split box */}
                <div className="grid items-center gap-5 rounded-xl border border-[#232C3F] bg-[#0E121B] p-4 sm:grid-cols-12">
                  <div className="sm:col-span-5">
                    <div className="relative mx-auto aspect-[9/16] max-w-[180px] overflow-hidden rounded-xl border border-[#263044] bg-black">
                      <img
                        src="/images/previews/hero-cafe-9x16.jpg"
                        alt="Video thành phẩm 9:16 HD"
                        className="h-full w-full object-cover"
                      />
                      <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-black/30" />
                      <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded-full border border-white/15 bg-[#0B0E14]/90 px-2 py-0.5 text-[9px] font-semibold text-white backdrop-blur-md">
                        <span className="h-1.5 w-1.5 rounded-full bg-[#FF6B2C]" aria-hidden="true" />
                        9:16 HD
                      </span>
                      <Link
                        href="/login"
                        aria-label="Mở xem thử video mẫu"
                        className="absolute left-1/2 top-1/2 flex h-10 w-10 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-[#FF6B2C] text-white shadow-[0_0_0_6px_rgba(255,107,44,0.22)] transition-transform hover:scale-105"
                      >
                        <Play className="ml-0.5 h-4 w-4 fill-current" aria-hidden="true" />
                      </Link>
                      <div className="pointer-events-none absolute inset-x-2 bottom-2 rounded-lg border border-white/10 bg-[#0B0E14]/85 px-2 py-1 text-center text-[9.5px] font-bold leading-tight text-[#FACC15] backdrop-blur-md">
                        &ldquo;…cả tuần chỉ mong một ly cà phê!&rdquo;
                      </div>
                    </div>
                  </div>

                  <div className="sm:col-span-7">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[10px] font-bold uppercase tracking-wider text-[#FF6B2C]">
                        VIDEO ĐÃ SẴN SÀNG ĐĂNG
                      </span>
                      <span className="rounded border border-[#10B981]/30 bg-[#10B981]/12 px-1.5 py-0.5 font-mono text-[10px] font-bold text-[#34D399]">
                        60 FPS
                      </span>
                    </div>

                    <h2 className="mt-2 font-headline text-base font-bold leading-snug text-white">
                      Xuất file MP4 hoàn chỉnh, không dính watermark
                    </h2>

                    <ul className="mt-3 space-y-2 text-xs text-[#CBD5E1]">
                      <li className="flex items-start gap-2">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#10B981]" aria-hidden="true" />
                        <span>Nhân vật đồng bộ 100% mọi góc máy</span>
                      </li>
                      <li className="flex items-start gap-2">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#10B981]" aria-hidden="true" />
                        <span>Khớp giọng đọc AI &amp; hiệu ứng âm thanh</span>
                      </li>
                      <li className="flex items-start gap-2">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#10B981]" aria-hidden="true" />
                        <span>Khóa cứng vùng an toàn TikTok / Shorts</span>
                      </li>
                    </ul>

                    <a
                      href="#cach-hoat-dong"
                      className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-[#FF6B2C] hover:text-[#FF8049] hover:underline"
                    >
                      <span>Xem quy trình 3 bước tạo video</span>
                      <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </a>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 3. COMPARISON SECTION */}
        <section className="border-b border-[#232C3F]/70 bg-[#0B0E14] py-20">
          <div className="mx-auto max-w-[1120px] px-6 lg:px-8">
            <div className="text-center">
              <h2 className="font-headline text-2xl font-extrabold tracking-tight text-white sm:text-[2rem]">
                Tạm biệt cảnh ghép từng tấm ảnh AI rời rạc
              </h2>
              <p className="mt-2 text-sm text-[#94A3B8]">
                So sánh tốc độ và sự ổn định khi vận hành kênh YouTube Shorts / Reels hằng ngày.
              </p>
            </div>

            <div className="mt-10 grid gap-5 md:grid-cols-2">
              <div className="rounded-2xl border border-[#232C3F] bg-[#141925] p-6">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="rounded-md border border-[#232C3F] bg-[#0E121B] px-2.5 py-1 text-xs font-semibold text-[#94A3B8]">
                    Cách làm thủ công
                  </span>
                  <span className="font-headline text-base font-bold text-[#FCA5A5]">
                    Mất 4–6 tiếng / video
                  </span>
                </div>
                <ul className="mt-5 space-y-3 text-sm text-[#94A3B8]">
                  {MANUAL_PAINS.map((item) => (
                    <li key={item} className="flex items-start gap-2.5">
                      <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#EF4444]" aria-hidden="true" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="rounded-2xl border border-[#FF6B2C]/35 bg-gradient-to-br from-[#141F24] via-[#141925] to-[#1D1619] p-6 shadow-[0_16px_44px_rgba(0,0,0,0.4)]">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="rounded-md border border-[#10B981]/30 bg-[#10B981]/14 px-2.5 py-1 text-xs font-semibold text-[#34D399]">
                    CatClip Studio
                  </span>
                  <span className="font-headline text-base font-bold text-[#34D399]">
                    Chỉ 2 phút / video hoàn chỉnh
                  </span>
                </div>
                <ul className="mt-5 space-y-3 text-sm text-[#E2E8F0]">
                  {CATCLIP_GAINS.map((item) => (
                    <li key={item} className="flex items-start gap-2.5">
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#10B981]" aria-hidden="true" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            <p className="mt-6 flex items-center justify-center gap-2 text-center text-xs text-[#94A3B8]">
              <Info className="h-3.5 w-3.5 shrink-0 text-[#64748B]" aria-hidden="true" />
              <span>
                Đã loại bỏ 100% phí tạo ảnh &amp; video AI theo từng khung hình. Bạn chỉ cần kịch bản đầu vào và máy tính cá nhân để xuất video.
              </span>
            </p>
          </div>
        </section>

        {/* 4. KHO SKILL NGÁCH (Interactive 6-card grid + free starter banner) */}
        <SkillCatalogSection />

        {/* 5. CHỌN CÁCH LÀM PHÙ HỢP NHẤT VỚI BẠN */}
        <section id="web-studio" className="border-y border-[#232C3F]/70 bg-[#0E121B]/50 py-20">
          <div className="mx-auto max-w-[1120px] px-6 lg:px-8">
            <div className="mx-auto max-w-xl text-center">
              <h2 className="font-headline text-2xl font-extrabold tracking-tight text-white sm:text-[2rem]">
                Chọn cách làm phù hợp nhất với bạn
              </h2>
              <p className="mt-2 text-sm text-[#94A3B8]">
                Dù bạn thích tự chủ hoàn toàn trên máy cá nhân hay mở trình duyệt là chạy ngay, CatClip đều hỗ trợ trọn vẹn.
              </p>
            </div>

            <div className="mt-10 grid gap-6 md:grid-cols-2">
              {/* Local Skill */}
              <div className="flex flex-col rounded-2xl border border-[#232C3F] bg-[#141925] p-7">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-[#FF6B2C]/25 bg-[#FF6B2C]/12 text-[#FF6B2C]">
                  <Monitor className="h-5 w-5" aria-hidden="true" />
                </span>
                <h3 className="mt-5 font-headline text-xl font-bold text-white">
                  Dùng Skill chạy trên máy bạn
                </h3>
                <p className="mt-1 text-xs font-semibold text-[#FF8049]">
                  Cài đặt 1 lần • Xuất video không giới hạn số lượng
                </p>
                <p className="mt-3 text-sm leading-relaxed text-[#94A3B8]">
                  Dành cho chủ kênh làm số lượng lớn mỗi ngày, muốn bảo mật kịch bản nội bộ và toàn quyền lưu trữ trên ổ cứng cá nhân.
                </p>
                <ul className="mt-5 flex-1 space-y-2.5 text-sm text-[#CBD5E1]">
                  <li className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#10B981]" aria-hidden="true" />
                    <span>Không giới hạn lượt xuất video mỗi tháng</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#10B981]" aria-hidden="true" />
                    <span>Hỗ trợ cài đặt trực tiếp 1-1 qua UltraViewer / TeamViewer</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#10B981]" aria-hidden="true" />
                    <span>Tùy chỉnh giọng đọc, logo kênh và phụ đề riêng</span>
                  </li>
                </ul>
                <a
                  href="#kho-skill"
                  className="mt-6 inline-flex min-h-[46px] w-full items-center justify-center gap-1.5 rounded-xl border border-[#232C3F] bg-[#1C2333] text-xs font-semibold text-white transition-colors hover:border-[#33415C] hover:bg-[#242D42]"
                >
                  <span>Xem chi tiết gói Skill</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </a>
              </div>

              {/* Web Studio */}
              <div className="flex flex-col rounded-2xl border border-[#FF6B2C]/50 bg-gradient-to-br from-[#1C1618] via-[#141925] to-[#141925] p-7 shadow-[0_18px_50px_rgba(255,107,44,0.12)]">
                <div className="flex items-center justify-between gap-2">
                  <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#FF6B2C] text-white">
                    <Cloud className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <span className="rounded-full border border-[#FF6B2C]/35 bg-[#FF6B2C]/14 px-3 py-1 text-[11px] font-semibold text-[#FF8049]">
                    Không cần máy cấu hình cao
                  </span>
                </div>
                <h3 className="mt-5 font-headline text-xl font-bold text-white">
                  Dùng Web Studio trực tuyến
                </h3>
                <p className="mt-1 text-xs font-semibold text-[#34D399]">
                  Mở trình duyệt là tạo video • Không cần cài đặt
                </p>
                <p className="mt-3 text-sm leading-relaxed text-[#94A3B8]">
                  Dành cho người mới bắt đầu hoặc dùng laptop văn phòng, MacBook mỏng nhẹ muốn dựng video 2D-trên-3D nhanh gọn mọi lúc mọi nơi.
                </p>
                <ul className="mt-5 flex-1 space-y-2.5 text-sm text-[#CBD5E1]">
                  <li className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#10B981]" aria-hidden="true" />
                    <span>Không cần card đồ họa rời, xử lý mượt trên đám mây</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#10B981]" aria-hidden="true" />
                    <span>Giao diện tiếng Việt trực quan, xem trước từng cảnh ngay</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#10B981]" aria-hidden="true" />
                    <span>Truy cập sẵn toàn bộ Kho Skill ngách được cập nhật liên tục</span>
                  </li>
                </ul>
                <Link
                  href="/register"
                  className="mt-6 inline-flex min-h-[46px] w-full items-center justify-center gap-1.5 rounded-xl bg-[#FF6B2C] text-xs font-semibold text-white shadow-[0_6px_20px_rgba(255,107,44,0.28)] transition-colors hover:bg-[#FF8049]"
                >
                  <span>Trải nghiệm Web Studio</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* 6. QUY TRÌNH 3 BƯỚC */}
        <section id="cach-hoat-dong" className="mx-auto max-w-[1120px] px-6 py-20 lg:px-8">
          <div className="mx-auto max-w-xl text-center">
            <h2 className="font-headline text-2xl font-extrabold tracking-tight text-white sm:text-[2rem]">
              Quy trình 3 bước — Ai cũng làm được
            </h2>
            <p className="mt-2 text-sm text-[#94A3B8]">
              Không timeline rối rắm, không phần mềm dựng phim nặng nề. Chỉ mất khoảng 2 phút cho một video hoàn chỉnh.
            </p>
          </div>

          <div className="mt-10 grid items-stretch gap-5 md:grid-cols-3">
            {THREE_STEPS.map((st, idx) => (
              <div key={st.num} className="relative flex">
                <div className="flex flex-1 flex-col rounded-2xl border border-[#232C3F] bg-[#141925] p-6">
                  <div className="flex items-center justify-between">
                    <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#FF6B2C]/30 bg-[#FF6B2C]/14 font-headline text-sm font-bold text-[#FF8049]">
                      {st.num}
                    </span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                        st.timeGreen
                          ? "border border-[#10B981]/30 bg-[#10B981]/14 text-[#34D399]"
                          : "border border-[#232C3F] bg-[#0E121B] text-[#94A3B8]"
                      }`}
                    >
                      {st.time}
                    </span>
                  </div>
                  <h3 className="mt-5 font-headline text-base font-bold text-white">{st.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-[#94A3B8]">{st.desc}</p>
                </div>
                {idx < 2 && (
                  <span
                    aria-hidden="true"
                    className="pointer-events-none absolute -right-4 top-1/2 z-10 hidden h-7 w-7 -translate-y-1/2 items-center justify-center rounded-full border border-[#FF6B2C]/30 bg-[#141925] text-[#FF6B2C] md:flex"
                  >
                    <ArrowRight className="h-3.5 w-3.5" />
                  </span>
                )}
              </div>
            ))}
          </div>
        </section>

        {/* 7. CHẤT LƯỢNG ĐỒNG BỘ TỚI TỪNG CHI TIẾT NHỎ */}
        <section className="mx-auto max-w-[1120px] px-6 pb-20 lg:px-8">
          <div className="max-w-xl">
            <h2 className="font-headline text-2xl font-extrabold tracking-tight text-white sm:text-[2rem]">
              Chất lượng đồng bộ tới từng chi tiết nhỏ
            </h2>
            <p className="mt-2 text-sm text-[#94A3B8]">
              Những điểm giúp video tạo từ CatClip giữ chân người xem tốt hơn hẳn các công cụ ghép ảnh tự động thông thường.
            </p>
          </div>

          <div className="mt-8 grid gap-6 lg:grid-cols-12">
            {/* 3 Lighting thumbnails */}
            <div className="rounded-2xl border border-[#232C3F] bg-[#141925] p-6 lg:col-span-7">
              <span className="text-xs font-semibold text-[#FF8049]">Đồng bộ nhân vật 100%</span>
              <h3 className="mt-1 font-headline text-lg font-bold text-white">
                Cùng một nhân vật, biến hóa linh hoạt 3 sắc thái ánh sáng
              </h3>
              <p className="mt-1.5 text-xs leading-relaxed text-[#94A3B8]">
                Dù chuyển từ cảnh ban ngày tươi sáng sang đêm khuya hay góc nhìn camera an ninh, gương mặt và trang phục vẫn chuẩn xác.
              </p>

              <div className="mt-5 grid grid-cols-3 gap-3">
                {LIGHTING_SAMPLES.map((sample) => (
                  <div
                    key={sample.label}
                    className="relative overflow-hidden rounded-xl border border-[#263044] bg-black"
                  >
                    <img
                      src={sample.src}
                      alt={sample.label}
                      className="aspect-[16/11] w-full object-cover"
                    />
                    <span className="absolute bottom-2 left-2 rounded bg-[#0B0E14]/90 px-2 py-0.5 text-[10px] font-semibold text-white">
                      {sample.label}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {/* 9:16 Safe Zone Diagram */}
            <div className="rounded-2xl border border-[#232C3F] bg-[#141925] p-6 lg:col-span-5">
              <span className="text-xs font-semibold text-[#34D399]">Chuẩn hiển thị điện thoại</span>
              <h3 className="mt-1 font-headline text-lg font-bold text-white">
                Khóa cứng vùng an toàn 9:16
              </h3>
              <p className="mt-1.5 text-xs leading-relaxed text-[#94A3B8]">
                Phụ đề và nhân vật không bao giờ bị nút Like, Comment hay mô tả của TikTok / Shorts che mất.
              </p>

              <div className="mt-5 flex items-center gap-5">
                <div className="flex h-[156px] w-[92px] shrink-0 flex-col justify-between rounded-2xl border-2 border-[#33415C] bg-[#0E121B] p-1.5 text-center text-[9px]">
                  <div className="rounded-md bg-[#EF4444]/15 py-1.5 font-semibold text-[#FCA5A5]">
                    Che UI trên
                  </div>
                  <div className="flex flex-1 flex-col items-center justify-center rounded-md border border-[#10B981]/35 bg-[#10B981]/12 my-1 px-1 text-[#34D399]">
                    <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    <span className="mt-0.5 font-semibold leading-tight">Vùng an toàn khóa cứng</span>
                  </div>
                  <div className="rounded-md bg-[#EF4444]/15 py-1.5 font-semibold text-[#FCA5A5]">
                    Che UI dưới
                  </div>
                </div>

                <div className="space-y-2.5 text-xs">
                  <p className="flex items-center gap-2 text-[#CBD5E1]">
                    <span className="h-2.5 w-2.5 rounded-sm bg-[#EF4444]" aria-hidden="true" />
                    <span>Vùng bị che UI (tự tránh)</span>
                  </p>
                  <p className="flex items-center gap-2 text-[#CBD5E1]">
                    <span className="h-2.5 w-2.5 rounded-sm bg-[#10B981]" aria-hidden="true" />
                    <span>Vùng an toàn khóa cứng</span>
                  </p>
                  <p className="pt-1 text-[11px] leading-relaxed text-[#94A3B8]">
                    Tự động căn giữa khuôn mặt nhân vật và cỡ chữ dễ đọc nhất trên màn hình dọc.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 8. ĐẶT TRAIN SKILL ĐỘC QUYỀN */}
        <section id="train-doc-quyen" className="mx-auto max-w-[1120px] px-6 pb-20 lg:px-8">
          <div className="flex flex-col items-start justify-between gap-6 rounded-2xl border border-[#FACC15]/35 bg-gradient-to-r from-[#1D1A12] via-[#141925] to-[#141925] p-7 sm:flex-row sm:items-center sm:p-9">
            <div className="max-w-xl">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#FACC15]/30 bg-[#FACC15]/10 px-3 py-1 text-[10px] font-bold tracking-wider text-[#FACC15]">
                DỊCH VỤ THIẾT KẾ RIÊNG CHO KÊNH LỚN &amp; TEAM SẢN XUẤT
              </span>
              <h2 className="mt-3 font-headline text-2xl font-extrabold leading-snug text-white sm:text-[1.75rem]">
                Đặt Train Skill Độc Quyền Theo Phong Cách Kênh Của Bạn
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-[#94A3B8]">
                Xây dựng bộ nhân vật riêng biệt, bối cảnh độc bản và nhịp dựng đúng chuẩn kênh YouTube / TikTok mục tiêu. Bàn giao trọn bộ quy trình kèm kỹ thuật viên hỗ trợ 1-1.
              </p>
            </div>
            <a
              href={ZALO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-[48px] shrink-0 items-center gap-2 rounded-xl bg-[#FACC15] px-6 text-sm font-bold text-[#0B0E14] shadow-[0_8px_24px_rgba(250,204,21,0.22)] transition-colors hover:bg-[#FDE047]"
            >
              <span>Đặt lịch tư vấn 1-1</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </a>
          </div>
        </section>

        {/* 9. TESTIMONIALS & CAM KẾT 1-1 */}
        <section className="mx-auto max-w-[1120px] px-6 pb-20 lg:px-8">
          <div className="grid gap-5 lg:grid-cols-3">
            <blockquote className="flex flex-col justify-between rounded-2xl border border-[#232C3F] bg-[#141925] p-6">
              <p className="text-sm leading-relaxed text-[#CBD5E1]">
                &ldquo;Trước đây mình mất cả buổi tối để ghép ảnh AI trên CapCut mà nhân vật cứ biến dạng. Chuyển sang CatClip chỉ cần gõ ý tưởng là ra video đều đặn mỗi ngày.&rdquo;
              </p>
              <footer className="mt-5 flex items-center gap-3">
                <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#FF6B2C]/20 text-xs font-bold text-[#FF8049]">
                  MH
                </span>
                <div>
                  <p className="text-xs font-bold text-white">Minh Hoàng</p>
                  <p className="text-[11px] text-[#94A3B8]">Chủ kênh Shorts Kể Chuyện</p>
                </div>
              </footer>
            </blockquote>

            <blockquote className="flex flex-col justify-between rounded-2xl border border-[#232C3F] bg-[#141925] p-6">
              <p className="text-sm leading-relaxed text-[#CBD5E1]">
                &ldquo;Mình không rành công nghệ nên rất ngại cài đặt phức tạp. May có đội ngũ hỗ trợ vào máy cài sẵn từ A đến Z, giờ chỉ việc gõ nội dung và bấm xuất.&rdquo;
              </p>
              <footer className="mt-5 flex items-center gap-3">
                <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#10B981]/20 text-xs font-bold text-[#34D399]">
                  TL
                </span>
                <div>
                  <p className="text-xs font-bold text-white">Thảo Linh</p>
                  <p className="text-[11px] text-[#94A3B8]">Nhà sáng tạo nội dung Tâm Lý</p>
                </div>
              </footer>
            </blockquote>

            <div className="flex items-center gap-4 rounded-2xl border border-[#10B981]/35 bg-gradient-to-br from-[#0E201D] to-[#141925] p-6">
              <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-white p-1 ring-2 ring-[#10B981]/40">
                <img
                  src="/images/mascot.png"
                  alt="Đội ngũ hỗ trợ CatClip"
                  className="h-full w-full rounded-full object-contain"
                />
              </span>
              <div>
                <p className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#34D399]">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Cam kết đồng hành 1-1
                </p>
                <h3 className="mt-1 font-headline text-base font-bold text-white">
                  Cài đặt xong mới bàn giao
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-[#94A3B8]">
                  Đội ngũ kỹ thuật hỗ trợ trực tiếp qua Zalo &amp; UltraViewer cho đến khi bạn tự xuất được video hoàn chỉnh đầu tiên.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* 10. CÂU HỎI THƯỜNG GẶP */}
        <section id="huong-dan" className="mx-auto max-w-[820px] px-6 pb-20 lg:px-8">
          <div className="text-center">
            <h2 className="font-headline text-2xl font-extrabold tracking-tight text-white sm:text-[2rem]">
              Câu hỏi thường gặp
            </h2>
            <p className="mt-2 text-sm text-[#94A3B8]">
              Giải đáp nhanh cho người mới bắt đầu xây kênh hoạt hình tự động.
            </p>
          </div>

          <div className="mt-8 space-y-3">
            {FAQS.map((item) => (
              <details
                key={item.q}
                open={item.open}
                className="group rounded-xl border border-[#232C3F] bg-[#141925] px-5 py-4"
              >
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 text-sm font-semibold text-white">
                  <span>{item.q}</span>
                  <ChevronDown
                    className="h-4 w-4 shrink-0 text-[#FF6B2C] transition-transform group-open:rotate-180"
                    aria-hidden="true"
                  />
                </summary>
                <p className="mt-3 text-xs leading-relaxed text-[#94A3B8]">{item.a}</p>
              </details>
            ))}
          </div>
        </section>

        {/* 11. FINAL CTA BANNER */}
        <section className="mx-auto max-w-[1120px] px-6 pb-20 lg:px-8">
          <div className="flex flex-col items-start justify-between gap-6 rounded-2xl border border-[#FF6B2C]/35 bg-gradient-to-r from-[#1A1315] via-[#141925] to-[#1D1514] p-7 sm:flex-row sm:items-center sm:px-9">
            <div className="flex items-center gap-4">
              <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-white p-1 ring-2 ring-[#FF6B2C]/40">
                <img
                  src="/images/mascot.png"
                  alt="Mascot CatClip AI"
                  className="h-full w-full rounded-full object-contain"
                />
              </span>
              <div>
                <h2 className="font-headline text-xl font-extrabold text-white sm:text-2xl">
                  Sẵn sàng xuất video hoạt hình đầu tiên trong 2 phút?
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-[#94A3B8]">
                  Tải ngay gói Skill khởi đầu miễn phí hoặc khám phá toàn bộ Kho Skill ngách đang được 850+ chủ kênh tin dùng.
                </p>
              </div>
            </div>
            <Link
              href="/register"
              className="inline-flex min-h-[48px] shrink-0 items-center gap-2 rounded-xl bg-[#FF6B2C] px-6 text-sm font-semibold text-white shadow-[0_6px_24px_rgba(255,107,44,0.32)] transition-colors hover:bg-[#FF8049]"
            >
              <span>Nhận Skill Miễn Phí Ngay</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </section>
      </main>

      {/* 12. 4-COLUMN FOOTER */}
      <footer className="border-t border-[#232C3F] bg-[#0B0E14] pb-10 pt-14">
        <div className="mx-auto max-w-[1200px] px-6 lg:px-8">
          <div className="grid gap-10 sm:grid-cols-2 lg:grid-cols-12">
            <div className="lg:col-span-5">
              <BrandLogo href="/" />
              <p className="mt-4 max-w-xs text-xs leading-relaxed text-[#94A3B8]">
                Nền tảng dựng video hoạt hình 2D-trên-3D tự động cho nhà sáng tạo nội dung YouTube Shorts, TikTok &amp; Reels.
              </p>
              <p className="mt-3 text-[11px] text-[#64748B]">
                Phát triển &amp; hỗ trợ trực tiếp bởi đội ngũ Tuấn Mèo
              </p>
            </div>

            <div className="lg:col-span-2">
              <h3 className="text-xs font-bold text-white">Sản phẩm</h3>
              <ul className="mt-3 space-y-2 text-xs text-[#94A3B8]">
                <li><a href="#kho-skill" className="hover:text-white">Kho Skill Ngách</a></li>
                <li><a href="#web-studio" className="hover:text-white">Web Studio trực tuyến</a></li>
                <li><Link href="/register" className="hover:text-white">Skill dùng thử miễn phí</Link></li>
                <li><a href="#train-doc-quyen" className="hover:text-white">Đặt Train Độc Quyền</a></li>
              </ul>
            </div>

            <div className="lg:col-span-3">
              <h3 className="text-xs font-bold text-white">Hướng dẫn</h3>
              <ul className="mt-3 space-y-2 text-xs text-[#94A3B8]">
                <li><a href="#cach-hoat-dong" className="hover:text-white">Quy trình 3 bước tạo video</a></li>
                <li><a href="#huong-dan" className="hover:text-white">Câu hỏi thường gặp</a></li>
                <li><a href="#web-studio" className="hover:text-white">Yêu cầu cấu hình máy</a></li>
                <li><Link href="/forgot-password" className="hover:text-white">Khôi phục mật khẩu</Link></li>
              </ul>
            </div>

            <div className="lg:col-span-2">
              <h3 className="text-xs font-bold text-white">Hỗ trợ</h3>
              <ul className="mt-3 space-y-2 text-xs text-[#94A3B8]">
                <li>
                  <a href={ZALO_URL} target="_blank" rel="noopener noreferrer" className="hover:text-white">
                    Zalo hỗ trợ kỹ thuật 24/7
                  </a>
                </li>
                <li>
                  <a href={ZALO_URL} target="_blank" rel="noopener noreferrer" className="hover:text-white">
                    Đặt lịch cài đặt 1-1
                  </a>
                </li>
                <li><Link href="/login" className="hover:text-white">Đăng nhập tài khoản</Link></li>
              </ul>
            </div>
          </div>

          <div className="mt-10 flex flex-wrap items-center justify-between gap-4 border-t border-[#232C3F] pt-6 text-[11px] text-[#64748B]">
            <p>© 2026 CatClip AI. Phát triển &amp; hỗ trợ trực tiếp bởi đội ngũ Tuấn Mèo.</p>
            <p>Thiết kế tối ưu cho nhà sáng tạo nội dung Việt Nam</p>
          </div>
        </div>
      </footer>

      {/* Floating Bottom-Right Zalo 24/7 Support Pill */}
      <a
        href={ZALO_URL}
        target="_blank"
        rel="noopener noreferrer"
        className="fixed bottom-5 right-5 z-40 inline-flex items-center gap-2.5 rounded-full border border-[#232C3F] bg-[#141925]/95 py-1.5 pl-1.5 pr-4 shadow-[0_12px_36px_rgba(0,0,0,0.6)] backdrop-blur-md transition-colors hover:border-[#10B981]/50"
      >
        <span className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white p-0.5 ring-1 ring-[#263044]">
          <img
            src="/images/mascot.png"
            alt="Hỗ trợ Zalo 24/7"
            className="h-full w-full rounded-full object-contain"
          />
          <span
            aria-hidden="true"
            className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full bg-[#10B981] ring-2 ring-[#141925]"
          />
        </span>
        <span className="text-left leading-tight">
          <span className="block text-xs font-bold text-white">Hỗ trợ Zalo 24/7</span>
          <span className="block text-[10px] font-medium text-[#34D399]">Đang trực tuyến • Cài 1-1</span>
        </span>
      </a>
    </div>
  );
}
