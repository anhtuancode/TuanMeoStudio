import type { Metadata } from "next";
import { Be_Vietnam_Pro, Inter, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";

const beVietnamPro = Be_Vietnam_Pro({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-vietnam",
  display: "swap",
});

const plusJakartaSans = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["600", "700", "800"],
  variable: "--font-jakarta",
  display: "swap",
});

const inter = Inter({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: "CatClip AI — Tạo Video Hoạt Hình 2D-trên-3D Tự Động Cho Nhà Sáng Tạo",
  description:
    "Nền tảng tự động hóa kênh YouTube với AI và kho Skill hoạt hình 2D-trên-3D. Đăng ký miễn phí để nhận ngay 1 Skill Hoạt Hình Shorts 9:16.",
  icons: {
    icon: "/images/logo-mark.png",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="vi"
      className={`dark scroll-smooth ${beVietnamPro.variable} ${plusJakartaSans.variable} ${inter.variable}`}
    >
      <body className="min-h-dvh bg-[#0B0E14] text-[#CBD5E1] font-body antialiased selection:bg-[#FF6B2C] selection:text-white">
        {children}
      </body>
    </html>
  );
}
