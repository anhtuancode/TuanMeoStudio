import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { LibraryHeader } from "../components/StudioSkills";
import { api } from "../api";
import type { LibraryAsset } from "../types";

type TabKey = "locations" | "expressions" | "views" | "actions" | "cast" | "props";

const GROUP_LABELS: Record<string, string> = {
  normal: "Bình thường",
  happy: "Vui vẻ",
  worried: "Lo lắng",
  surprised: "Bất ngờ",
  angry: "Tức giận",
  disappointed: "Thất vọng",
  thinking: "Suy nghĩ",
  comedy: "Hài hước",
  movement: "Di chuyển",
  daily: "Sinh hoạt",
  food: "Ăn uống",
  shopping: "Mua sắm",
  tech: "Công nghệ",
  finance: "Tài chính",
  vehicle: "Phương tiện",
  dialogue: "Hội thoại",
  reaction: "Phản ứng",
};

const VIEW_LABELS: Record<string, string> = {
  front: "Chính diện",
  three_quarter_left: "Nghiêng 45° trái",
  three_quarter_right: "Nghiêng 45° phải",
  side_left: "Nghiêng 90° trái",
  side_right: "Nghiêng 90° phải",
  back: "Quay lưng",
  top_down: "Nhìn từ trên xuống",
  low_angle: "Nhìn từ dưới lên",
};

const CAST_LABELS: Record<string, string> = {
  host_cam: "Dẫn chuyện · Hoodie cam",
  colleague_showoff: "Đồng nghiệp · Thích thể hiện",
  boss_suit: "Sếp · Vest xanh",
  cashier_calm: "Thu ngân · Tạp dề",
  shipper_fast: "Shipper · Đồng phục xanh",
  seller_slick: "Người bán hàng · Áo khoác",
  rich_guy: "Ông nhà giàu · Mũ cao",
  friend_blue: "Bạn thân · Áo xanh",
  guard_strict: "Bác bảo vệ · Đồng phục",
  bank_teller: "Nhân viên ngân hàng · Vest",
  expert_coat: "Chuyên gia · Áo blouse",
  villain_dark: "Phản diện · Áo đen",
  brain_staff: "Nhân viên não bộ · Hồng",
  crowd_npc: "Đám đông nền",
};

const PROP_LABELS: Record<string, string> = {
  coffee: "Ly cà phê",
  phone: "Điện thoại",
  wallet: "Ví tiền",
  money: "Tiền mặt",
  receipt: "Hóa đơn",
  box: "Hộp hàng",
  bag: "Túi mua sắm",
  card: "Thẻ ngân hàng",
  laptop: "Laptop",
  watch: "Đồng hồ",
  cup_sml: "Bộ ly S / M / L",
  price_tag: "Thẻ giá / Sale",
  stamp_red: "Mộc dấu đỏ",
  magnifying_glass: "Kính lúp",
  megaphone: "Loa phóng thanh",
  stopwatch: "Đồng hồ bấm giờ",
  brain_bulb: "Bóng đèn ý tưởng",
  calendar_alert: "Thẻ lịch báo đỏ",
};

export default function LibraryPage({ choose, saveSource }: {
  choose?: (items: LibraryAsset[]) => void;
  saveSource?: { project: string; scene: string; shot: string };
}) {
  const qc = useQueryClient();
  const [tab, setTab] = useState<TabKey>("locations");
  const [search, setSearch] = useState("");
  const [view, setView] = useState("");
  const [group, setGroup] = useState("");
  const [catFilter, setCatFilter] = useState("");
  const [seedView, setSeedView] = useState("wide");
  const [hidden, setHidden] = useState(false);
  const [offset, setOffset] = useState(0);

  const params = new URLSearchParams({
    q: search,
    group,
    view,
    state: choose ? "approved" : hidden ? "hidden" : "visible",
    offset: String(offset),
  });
  const assets = useQuery({ queryKey: ["library", params.toString()], queryFn: () => api.libraryAssets(params.toString()) });
  const catalog = useQuery({ queryKey: ["library-catalog-2d"], queryFn: api.libraryCatalog2D });
  const items = assets.data?.items ?? [];
  const cat = catalog.data;

  const refresh = () => qc.invalidateQueries({ queryKey: ["library"] });
  const save = useMutation({ mutationFn: api.addBackground, onSuccess: refresh });
  const seed = useMutation({
    mutationFn: () => api.seedBuiltinLocations({ view: seedView, lighting: "cool_studio" }),
    onSuccess: refresh,
  });
  const edit = useMutation({
    mutationFn: ({ id, state, tags }: { id: string; state?: string; tags?: string }) => api.editBackground(id, { state, tags }),
    onSuccess: refresh,
  });
  const error = assets.error || save.error || edit.error || seed.error;

  const norm = (s: string) => s.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replaceAll("đ", "d");
  const matchQ = (txt: string) => !search.trim() || norm(txt).includes(norm(search));

  return (
    <section className="space-y-4">
      {!choose && <LibraryHeader/>}
      <div className="flex flex-wrap items-center justify-between gap-2">
        {cat && (
          <span className="text-xs px-3 py-1.5 rounded-full bg-[var(--studio-surface-2)] border border-[var(--studio-border)]">
            {cat.total_locations} địa điểm · {cat.total_bg_combinations} tổ hợp nền · {cat.expressions.length} biểu cảm · {cat.actions.length} hành động · {cat.cast.length} vai
          </span>
        )}
        <div className="flex flex-wrap items-center gap-2">
          {!choose && (
            <select aria-label="Góc nạp sẵn" className="studio-input px-2 py-1.5 text-xs" value={seedView} onChange={e => setSeedView(e.target.value)}>
              <option value="wide">Góc: Toàn cảnh</option>
              <option value="exterior">Góc: Mặt tiền</option>
              <option value="counter_or_desk">Góc: Quầy / Bàn</option>
              <option value="over_shoulder">Góc: Qua vai</option>
              <option value="top_down">Góc: Từ trên xuống</option>
              <option value="window_side">Góc: Cạnh cửa sổ</option>
            </select>
          )}
          <button
            type="button"
            disabled={seed.isPending}
            onClick={() => seed.mutate()}
            className="studio-btn-primary px-3 py-1.5 rounded-lg text-xs font-semibold"
          >
            {seed.isPending ? "Đang đồng bộ…" : "Đồng bộ 30 địa điểm 2D (0đ)"}
          </button>
        </div>
      </div>

      {seed.data && (
        <p className="text-xs text-emerald-700 font-medium">
          Đã đồng bộ thêm {seed.data.seeded}/{seed.data.total_locations} địa điểm (tổng {seed.data.total_approved} nền đã duyệt trong kho).
        </p>
      )}
      {error && <p role="alert" className="text-sm text-red-700">{error.message}</p>}

      {!choose && cat && (
        <div className="flex flex-wrap gap-2">
          {([
            ["locations", `Địa điểm nền · ${items.length || cat.total_locations}`],
            ["expressions", `Biểu cảm · ${cat.expressions.length}`],
            ["views", `Góc nhân vật · ${cat.character_views.length}`],
            ["actions", `Hành động · ${cat.actions.length}`],
            ["cast", `Nhân vật · ${cat.cast.length}`],
            ["props", `Đạo cụ · ${cat.props.length}`],
          ] as [TabKey, string][]).map(([k, label]) => (
            <button
              key={k}
              type="button"
              aria-pressed={tab === k}
              onClick={() => { setTab(k); setCatFilter(""); setSearch(""); }}
              className={tab === k
                ? "studio-btn-primary rounded-xl px-3 py-2 text-xs font-semibold"
                : "studio-card px-3 py-2 text-xs font-medium"}
            >
              {label}
            </button>
          ))}
        </div>
      )}

      {(choose || tab === "locations") && (
        <>
          {(!choose || saveSource) && (
            <details className="studio-card p-4">
              <summary className="cursor-pointer font-semibold">{saveSource ? "Lưu nền của góc này" : "Nhập nền 2D"}</summary>
              <form className="flex flex-wrap gap-2 mt-3" onSubmit={e => {
                e.preventDefault();
                const data = new FormData(e.currentTarget);
                if (saveSource) for (const [key, val] of Object.entries(saveSource)) data.set(key, val);
                save.mutate(data);
              }}>
                {!saveSource && <input type="file" name="file" required accept="image/png,image/jpeg,image/webp" />}
                <input name="name" required placeholder="Tên nền" className="studio-input p-2" />
                <input name="group" required placeholder="Địa điểm" className="studio-input p-2" />
                <select name="view" aria-label="Góc vẽ" className="studio-input p-2">
                  <option value="wide">Toàn cảnh</option><option value="front">Chính diện</option>
                  <option value="side">Ngang</option><option value="detail">Cận vật</option><option value="window">Qua cửa</option>
                </select>
                <input name="tags" placeholder="Từ khóa" className="studio-input p-2" />
                <button disabled={save.isPending} className="studio-btn-primary px-3 py-2 rounded-lg">Lưu vào kho</button>
              </form>
              {save.isSuccess && <p className="text-sm">Đã lưu. Kiểm tra nền sạch trong Kho tài nguyên trước khi dùng.</p>}
            </details>
          )}
          <div className="flex flex-wrap gap-2 text-sm">
            <input className="studio-input p-2" placeholder="Tìm nền hoặc từ khóa" value={search}
              onChange={e => { setSearch(e.target.value); setOffset(0); }} />
            <input className="studio-input p-2" placeholder="Địa điểm" value={group}
              onChange={e => { setGroup(e.target.value); setOffset(0); }} />
            <select aria-label="Lọc góc vẽ" className="studio-input p-2" value={view}
              onChange={e => { setView(e.target.value); setOffset(0); }}>
              <option value="">Mọi góc</option>
              <option value="exterior">Mặt tiền</option><option value="wide">Toàn cảnh</option>
              <option value="counter_or_desk">Quầy / Bàn</option><option value="over_shoulder">Qua vai</option>
              <option value="top_down">Từ trên xuống</option><option value="window_side">Cạnh cửa sổ</option>
              <option value="front">Chính diện</option><option value="side">Ngang</option>
              <option value="window">Qua cửa</option><option value="detail">Cận vật</option>
            </select>
            {!choose && (
              <label className="flex items-center gap-1.5">
                <input type="checkbox" checked={hidden} onChange={e => { setHidden(e.target.checked); setOffset(0); }} /> Đã ẩn
              </label>
            )}
          </div>
          {assets.isSuccess && !items.length && (
            <p className="text-sm text-[var(--studio-muted)]">
              Chưa có nền phù hợp. Bấm <strong>“Đồng bộ 30 địa điểm 2D (0đ)”</strong> ở góc trên để nạp ngay.
            </p>
          )}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
            {items.map(item => (
              <div key={item.id} className="studio-card p-3 space-y-2 text-xs">
                <img className="aspect-[9/16] w-full object-contain rounded-lg bg-slate-900/5" src={item.url} alt={item.name} loading="lazy" />
                <p className="font-semibold break-words">{item.name}</p>
                <p>{item.location} · {item.view} · {item.uses} lượt</p>
                {item.last_used && <p>Dùng gần nhất {new Date(item.last_used).toLocaleDateString("vi-VN")}</p>}
                {choose ? (
                  <button className="studio-btn-primary p-2 rounded-lg" onClick={() => choose([item])}>Dùng nền</button>
                ) : (
                  <>
                    <input className="studio-input p-2 w-full" aria-label="Từ khóa" defaultValue={item.tags}
                      onBlur={e => { if (e.target.value !== item.tags) edit.mutate({ id: item.id, tags: e.target.value }); }} />
                    {item.state !== "approved" && (
                      <button className="studio-btn-primary p-2 rounded-lg" onClick={() => edit.mutate({ id: item.id, state: "approved" })}>
                        Duyệt nền sạch 2D
                      </button>
                    )}
                    {!hidden && <button onClick={() => edit.mutate({ id: item.id, state: "hidden" })}>Ẩn</button>}
                  </>
                )}
              </div>
            ))}
          </div>
          {offset > 0 && <button onClick={() => setOffset(offset - 48)}>Trang trước</button>}
          {items.length === 48 && <button onClick={() => setOffset(offset + 48)}>Trang sau</button>}
        </>
      )}

      {!choose && cat && tab === "expressions" && (
        <div className="space-y-3">
          <div className="flex flex-wrap gap-2 text-xs">
            <input className="studio-input p-2" placeholder="Tìm biểu cảm…" value={search} onChange={e => setSearch(e.target.value)} />
            <select aria-label="Nhóm biểu cảm" className="studio-input p-2" value={catFilter} onChange={e => setCatFilter(e.target.value)}>
              <option value="">Tất cả nhóm (8)</option>
              {Object.keys(cat.expressions_by_group).map(g => <option key={g} value={g}>{GROUP_LABELS[g] ?? g}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
            {Object.entries(cat.expressions_by_group)
              .filter(([g]) => !catFilter || g === catFilter)
              .flatMap(([g, names]) => names.filter(n => matchQ(`${n} ${GROUP_LABELS[g] ?? g}`)).map(n => (
                <div key={n} className="studio-card p-2 text-center text-xs space-y-1">
                  <img className="w-full rounded-lg bg-[#122234]" loading="lazy" src={`/api/library/assets/preview/expression/${n}?v=m6`} alt={n} />
                  <p className="font-semibold break-words">{n}</p>
                  <p className="text-[11px] text-[var(--studio-muted)]">{GROUP_LABELS[g] ?? g}</p>
                </div>
              )))}
          </div>
        </div>
      )}

      {!choose && cat && tab === "views" && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {cat.character_views.map(v => (
            <div key={v} className="studio-card p-2 text-center text-xs space-y-1">
              <img className="w-full rounded-lg bg-[#122234]" loading="lazy" src={`/api/library/assets/preview/view/${v}?v=m6`} alt={v} />
              <p className="font-semibold">{VIEW_LABELS[v] ?? v}</p>
              <p className="text-[11px] text-[var(--studio-muted)]">{v}</p>
            </div>
          ))}
        </div>
      )}

      {!choose && cat && tab === "actions" && (
        <div className="space-y-3">
          <div className="flex flex-wrap gap-2 text-xs">
            <input className="studio-input p-2" placeholder="Tìm hành động…" value={search} onChange={e => setSearch(e.target.value)} />
            <select aria-label="Nhóm hành động" className="studio-input p-2" value={catFilter} onChange={e => setCatFilter(e.target.value)}>
              <option value="">Tất cả nhóm (9)</option>
              {Object.keys(cat.actions_by_group).map(g => <option key={g} value={g}>{GROUP_LABELS[g] ?? g}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-5 lg:grid-cols-6 gap-3">
            {Object.entries(cat.actions_by_group)
              .filter(([g]) => !catFilter || g === catFilter)
              .flatMap(([g, names]) => names.filter(n => matchQ(`${n} ${GROUP_LABELS[g] ?? g}`)).map(n => (
                <div key={n} className="studio-card p-2 text-center text-xs space-y-1">
                  <img className="w-full rounded-lg bg-[#122234]" loading="lazy" src={`/api/library/assets/preview/action/${n}?v=m6`} alt={n} />
                  <p className="font-semibold break-words">{n}</p>
                  <p className="text-[11px] text-[var(--studio-muted)]">{GROUP_LABELS[g] ?? g}</p>
                </div>
              )))}
          </div>
        </div>
      )}

      {!choose && cat && tab === "cast" && (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
          {cat.cast.map(role => (
            <div key={role} className="studio-card p-2 text-center text-xs space-y-1">
              <img className="w-full rounded-lg bg-[#122234]" loading="lazy" src={`/api/library/assets/preview/cast/${role}?v=m6`} alt={role} />
              <p className="font-semibold">{CAST_LABELS[role] ?? role}</p>
              <p className="text-[11px] text-[var(--studio-muted)]">{role}</p>
            </div>
          ))}
        </div>
      )}

      {!choose && cat && tab === "props" && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          {cat.props.map(prop => (
            <div key={prop} className="studio-card p-3 text-center text-xs space-y-1.5">
              <img className="w-full rounded-lg bg-[#122234]" loading="lazy" src={`/api/library/assets/preview/prop/${prop}?v=m6`} alt={prop} />
              <p className="font-semibold">{PROP_LABELS[prop] ?? prop}</p>
              <p className="text-[11px] text-[var(--studio-muted)]">{prop}</p>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
