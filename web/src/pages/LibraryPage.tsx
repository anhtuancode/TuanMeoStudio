import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import type { LibraryAsset } from "../types";

export default function LibraryPage({ choose, saveSource }: {
  choose?: (items: LibraryAsset[]) => void;
  saveSource?: { project: string; scene: string; shot: string };
}) {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [view, setView] = useState("");
  const [group, setGroup] = useState("");
  const [hidden, setHidden] = useState(false);
  const [offset, setOffset] = useState(0);
  const params = new URLSearchParams({ q:search, group, view, state: choose ? "approved" : hidden ? "hidden" : "visible",
                                      offset: String(offset) });
  const assets = useQuery({ queryKey:["library",params.toString()], queryFn: () => api.libraryAssets(params.toString()) });
  const catalog = useQuery({ queryKey:["library-catalog-2d"], queryFn: api.libraryCatalog2D });
  const items = assets.data?.items ?? [];
  const refresh = () => qc.invalidateQueries({queryKey:["library"]});
  const save = useMutation({ mutationFn: api.addBackground, onSuccess: refresh });
  const seed = useMutation({ mutationFn: () => api.seedBuiltinLocations({ view: "wide", lighting: "cool_studio" }), onSuccess: refresh });
  const edit = useMutation({
    mutationFn: ({ id, state, tags }: {id: string; state?: string; tags?: string}) => api.editBackground(id, {state,tags}),
    onSuccess: refresh,
  });
  const error = assets.error || save.error || edit.error || seed.error;
  return <section className="space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-2">
      {!choose && <h1 className="text-xl font-bold">Kho tài nguyên 2D</h1>}
      {catalog.data && (
        <span className="text-xs px-3 py-1.5 rounded-full bg-[var(--studio-surface-2)] border border-[var(--studio-border)]">
          {catalog.data.total_locations} địa điểm · {catalog.data.total_bg_combinations} tổ hợp nền · {catalog.data.expressions.length} biểu cảm · {catalog.data.actions.length} hành động
        </span>
      )}
      <button type="button" disabled={seed.isPending} onClick={() => seed.mutate()}
        className="studio-btn-primary px-3 py-1.5 rounded-lg text-xs font-semibold">
        {seed.isPending ? "Đang nạp 30 địa điểm…" : "Nạp 30 địa điểm 2D có sẵn (0đ)"}
      </button>
    </div>
    {seed.data && <p className="text-xs text-emerald-700">Đã nạp mới {seed.data.seeded}/{seed.data.total_locations} địa điểm (tổng {seed.data.total_approved} nền đã duyệt).</p>}
    {(!choose || saveSource) && <details className="studio-card p-4">
      <summary className="cursor-pointer font-semibold">{saveSource ? "Lưu nền của góc này" : "Nhập nền 2D"}</summary>
      <form className="flex flex-wrap gap-2 mt-3" onSubmit={e => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        if (saveSource) for (const [key,val] of Object.entries(saveSource)) data.set(key,val);
        save.mutate(data);
      }}>
        {!saveSource && <input type="file" name="file" required accept="image/png,image/jpeg,image/webp" />}
        <input name="name" required placeholder="Tên nền" className="studio-input p-2" />
        <input name="group" required placeholder="Địa điểm" className="studio-input p-2" />
        <select name="view" aria-label="Góc vẽ" className="studio-input p-2">
          <option value="front">Chính diện</option><option value="side">Ngang</option>
          <option value="wide">Toàn cảnh</option><option value="detail">Cận vật</option>
          <option value="window">Qua cửa</option>
        </select>
        <input name="tags" placeholder="Từ khóa" className="studio-input p-2" />
        <button disabled={save.isPending} className="studio-btn-primary px-3 py-2 rounded-lg">Lưu vào kho</button>
      </form>
      {save.isSuccess && <p className="text-sm">Đã lưu. Kiểm tra nền sạch trong Kho tài nguyên trước khi dùng.</p>}
    </details>}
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
      {!choose && <label><input type="checkbox" checked={hidden} onChange={e => { setHidden(e.target.checked); setOffset(0); }} /> Đã ẩn</label>}
    </div>
    {error && <p role="alert">{error.message}</p>}
    {assets.isSuccess && !items.length && <p>Chưa có nền phù hợp.</p>}
    <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
      {items.map(item => <div key={item.id} className="studio-card p-3 space-y-2 text-xs">
        <img className="aspect-[9/16] w-full object-contain rounded-lg" src={item.url} alt={item.name} />
        <p className="font-semibold break-words">{item.name}</p>
        <p>{item.location} · {item.view} · {item.uses} lượt</p>
        {item.last_used && <p>Dùng gần nhất {new Date(item.last_used).toLocaleDateString("vi-VN")}</p>}
        {choose ? <button className="studio-btn-primary p-2 rounded-lg" onClick={() => choose([item])}>Dùng nền</button> : <>
          <input className="studio-input p-2 w-full" aria-label="Từ khóa" defaultValue={item.tags}
            onBlur={e => {if (e.target.value !== item.tags) edit.mutate({id:item.id,tags:e.target.value});}} />
          {item.state !== "approved" && <button className="studio-btn-primary p-2 rounded-lg"
            onClick={() => edit.mutate({id:item.id,state:"approved"})}>Duyệt nền sạch 2D</button>}
          {!hidden && <button onClick={() => edit.mutate({id:item.id,state:"hidden"})}>Ẩn</button>}
        </>}
      </div>)}
    </div>
    {offset > 0 && <button onClick={() => setOffset(offset-48)}>Trang trước</button>}
    {items.length === 48 && <button onClick={() => setOffset(offset+48)}>Trang sau</button>}
  </section>;
}
