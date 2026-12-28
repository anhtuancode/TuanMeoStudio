export interface StyleDisplayMeta {
  title: string;
  subtitle: string;
  badge?: string;
  priority?: number;
  gradient: string;
  accent: string;
  samplePalette: string[];
  thumbnail?: string;
}

// Channel brand "Người Que Giải Mã": stickman is the only active style.
const PRESET_MAP: Record<string, StyleDisplayMeta> = {
  stickman_2d_on_3d: {
    title: "Người Que Giải Mã (2D Cartoon)",
    subtitle: "Nhân vật chính: Người Que kính tròn, áo hoodie cam",
    badge: "Thương hiệu kênh",
    priority: 1,
    gradient: "from-[#0F172A] via-[#1E293B] to-[#F97316]",
    accent: "#F97316",
    samplePalette: ["#F97316", "#FFFFFF", "#0F172A"],
    thumbnail: "/style-thumbs/stickman_2d_on_3d.jpg",
  },
};

export function sortStylesByPriority<T extends { name: string }>(styles: T[]): T[] {
  return [...styles].sort((a, b) => {
    const pa = PRESET_MAP[a.name.trim().toLowerCase()]?.priority ?? 99;
    const pb = PRESET_MAP[b.name.trim().toLowerCase()]?.priority ?? 99;
    if (pa !== pb) return pa - pb;
    return a.name.localeCompare(b.name);
  });
}

export function getStyleDisplayMeta(name?: string | null): StyleDisplayMeta {
  const key = (name || "").trim().toLowerCase();
  if (key && PRESET_MAP[key]) return PRESET_MAP[key];
  if (!key || key === "unknown") {
    return {
      title: "Chưa gắn phong cách",
      subtitle: "Chọn phong cách cho video",
      gradient: "from-[#64748B] to-[#94A3B8]",
      accent: "#64748B",
      samplePalette: ["#64748B", "#94A3B8", "#E2E8F0"],
    };
  }
  const readable = (name || "")
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
  return {
    title: readable,
    subtitle: "Phong cách tùy chỉnh",
    gradient: "from-[#4F46E5] via-[#6366F1] to-[#818CF8]",
    accent: "#4F46E5",
    samplePalette: ["#4F46E5", "#6366F1", "#E2E8F0"],
  };
}

export function formatAppVersion(raw?: string | null): string {
  if (!raw) return "v6.0";
  const parts = raw.replace(/^v/i, "").split(".");
  if (parts.length >= 2) return `v${parts[0]}.${parts[1]}`;
  return `v${raw.replace(/^v/i, "")}`;
}
