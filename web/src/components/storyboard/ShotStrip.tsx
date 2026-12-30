import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import LibraryPage from "../../pages/LibraryPage";
import { api } from "../../api";
import type { SceneItem, Shot } from "../../types";
import type { ToastTone } from "../Toast";

export function ShotStrip({ slug, scene, frames, onNotify, onChange, disabled, initialShot }: {
  initialShot?: string;
  slug: string;
  scene: SceneItem;
  frames?: number[];
  onNotify: (message: string, tone?: ToastTone) => void;
  onChange: () => void;
  disabled: boolean;
}) {
  const qc = useQueryClient();
  const [library, setLibrary] = useState(false);
  const [selected, setSelected] = useState(initialShot ?? "");
  const [drag, setDrag] = useState<number>();
  const [point, setPoint] = useState("seat");
  const [action, setAction] = useState("walk");
  const [duration, setDuration] = useState(1);
  const [actor, setActor] = useState(scene.stickman_overlay?.[0]?.character_id ?? "host");
  const tracks = scene.action_tracks ?? [];
  const editTracks = useMutation({
    mutationFn: (action_tracks: typeof tracks) => api.patchScene(slug,scene.id,{action_tracks}),
    onSuccess: async () => { onChange(); await qc.invalidateQueries({queryKey:["project",slug]}); },
    onError: err => onNotify(err.message,"error"),
  });
  const [corner, setCorner] = useState<number[]>();
  const shots = scene.shots ?? [];
  const index = Math.max(0, shots.findIndex(s => s.id === selected));
  const active = shots[index];
  const save = useMutation({
    mutationFn: async (next: Shot[]) => api.patchScene(slug, scene.id, {
      shots: next, shot_revision: scene.shot_revision,
    }),
    onSuccess: async () => {
      onChange();
      await qc.invalidateQueries({ queryKey: ["project", slug] });
    },
    onError: err => onNotify(err.message, "error"),
  });
  const upload = useMutation({
    mutationFn: async ({ files, replace }: { files: File[]; replace: boolean }) => {
      const added: Shot[] = [];
      for (const file of files) {
        const { image } = await api.uploadShotImage(slug, scene.id, file);
        added.push({ id: crypto.randomUUID(), image, motion: "static" });
      }
      const next = [...shots];
      if (replace) next[index] = { ...active, image: added[0].image, asset_id: undefined };
      else next.push(...added);
      await save.mutateAsync(next);
      if (!replace) setSelected(added[0].id);
    },
    onError: err => onNotify(err.message, "error"),
  });
  const location = useMutation({
    mutationFn: (location_id: string) => api.patchScene(slug, scene.id, {location_id}),
    onSuccess: () => qc.invalidateQueries({queryKey:["project",slug]}),
    onError: err => onNotify(err.message, "error"),
  });
  const suggest = useMutation({
    mutationFn: () => api.suggestShots(slug, scene.id, shots.length > 0),
    onError: err => onNotify(err.message, "error"),
  });
  const busy = disabled || editTracks.isPending || save.isPending || upload.isPending || suggest.isPending || location.isPending;
  const update = (change: Partial<Shot>) => save.mutate(shots.map((s, i) => i === index ? { ...s, ...change } : s));
  const move = (from: number, to: number) => {
    if (busy || from === to || to < 0 || to >= shots.length) return;
    const next = [...shots];
    next.splice(to, 0, ...next.splice(from, 1));
    save.mutate(next);
  };
  const picker = (replace: boolean) => (
    <label className="studio-btn-secondary rounded-lg px-3 py-2 cursor-pointer text-xs">
      {replace ? "Đổi ảnh góc" : "Thêm góc"}
      <input type="file" className="sr-only" accept="image/png,image/jpeg,image/webp"
        disabled={busy} multiple={!replace} onChange={e => {
          const files = Array.from(e.target.files ?? []);
          if (files.length) upload.mutate({ files, replace });
          e.target.value = "";
        }} />
    </label>
  );
  return (
    <section className="space-y-3 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <strong>Góc quay {shots.length > 0 && <span>· {shots.length}</span>}</strong>
        <input className="studio-input w-36 p-2 text-xs" placeholder="Địa điểm" aria-label="Địa điểm cảnh"
          disabled={busy} defaultValue={scene.location_id} onBlur={e => {
            const value = e.target.value.trim();
            if (value !== (scene.location_id ?? "")) location.mutate(value);
          }} />
        {picker(false)}
        <button type="button" disabled={busy} className="studio-btn-secondary rounded-lg px-3 py-2 text-xs"
          onClick={() => suggest.mutate()}>{shots.length ? "Gợi ý lại" : "Gợi ý góc từ kho"}</button>
        <button type="button" disabled={busy} className="studio-btn-secondary rounded-lg px-3 py-2 text-xs"
          onClick={() => setLibrary(!library)}>{library ? "Đóng kho" : "Chọn từ kho"}</button>
        {upload.isPending && <span role="status">Đang nhập ảnh…</span>}
        {scene.render_source === "clip" && shots.length > 0 && <span>Đang dùng clip</span>}
      </div>
      {suggest.data && <div className="space-y-2 rounded-xl bg-slate-50 p-3">
        {!suggest.data.shots.length ? <p>Chưa có nền phù hợp. Chọn từ kho hoặc thêm ảnh.</p> : <>
          {suggest.data.shots.map((shot, i) => <div key={shot.id} className="flex items-center gap-2">
            {shot.asset_id && <img className="h-12 rounded" src={`/api/library/assets/${shot.asset_id}/thumbnail`} alt="" />}
            <span>{suggest.data!.labels[i]} · {shot.view_id} {shot.locked && "· Đã khóa"}</span>
            {!shot.locked && <button type="button" disabled={busy} onClick={() => {
              save.mutate([...shots.filter(s => s.id !== shot.id), shot]);
              suggest.reset();
            }}>Thêm góc này</button>}
          </div>)}
          <button type="button" disabled={busy} className="studio-btn-primary rounded-lg p-2"
            onClick={() => { save.mutate(suggest.data!.shots); suggest.reset(); }}>Áp dụng cả bộ</button>
        </>}
        <button type="button" onClick={() => suggest.reset()} className="ml-2">Đóng</button>
      </div>}
      {library && <LibraryPage
        saveSource={active?.layered ? {project:slug, scene:scene.id, shot:active.id} : undefined}
        choose={items => {
          const added = items.map(item => ({id:crypto.randomUUID(), image:"", asset_id:item.id, motion:"static"}));
          save.mutate([...shots, ...added]);
          setLibrary(false);
        }} />}
      {active && <>
        <div className="flex gap-2 overflow-x-auto py-1">
          {shots.map((shot, i) => (
            <button type="button" key={shot.id} draggable={!busy} onDragStart={() => setDrag(i)}
              onDragEnd={() => setDrag(undefined)} onDragOver={e => e.preventDefault()}
              onDrop={e => { e.preventDefault(); if (drag !== undefined) move(drag, i); }}
              onClick={() => { setSelected(shot.id); setCorner(undefined); }} aria-pressed={i === index}
              className={`shrink-0 w-20 rounded-xl border p-1 text-xs ${i === index ? "border-orange-500 bg-orange-50" : "border-slate-200"}`}>
              {scene.shot_urls?.[i] ? <img src={scene.shot_urls[i]!} alt="" className="aspect-[9/16] w-full rounded-lg object-cover" />
                : <span className="text-red-600">Thiếu hình</span>}
              <span className="block py-1">{i+1} {frames?.[i] ? `· ${(frames[i]/30).toFixed(2)}s` : ""}</span>
            </button>
          ))}
        </div>
        <details className="space-y-2 text-xs">
          <summary className="cursor-pointer">Kiểm tra hình và đạo cụ</summary>
          <label className="flex items-center gap-2">Đạo cụ trong góc
            <input key={active.id} className="studio-input p-2" disabled={busy}
              defaultValue={active.props?.join(", ")} placeholder="Ví dụ: phone, wallet"
              onBlur={e => {
                const props = e.target.value.split(",").map(s => s.trim()).filter(Boolean);
                if (props.join(",") !== (active.props ?? []).join(",")) update({props});
              }} />
          </label>
          <label className="flex gap-2"><input type="checkbox" disabled={busy} checked={!!active.allow_blank}
            onChange={e => update({allow_blank: e.target.checked})} />Dùng nền trắng có chủ đích</label>
        </details>
        {active.layered && <details className="space-y-2">
          <summary className="cursor-pointer font-medium">Xe và hiệu ứng</summary>
          <div className="flex gap-2 flex-wrap text-xs">
            <select className="studio-input p-2" aria-label="Xe" value={active.vehicle?.mode ?? ""}
              onChange={e => update({vehicle:e.target.value ? {mode:e.target.value as "tracking"|"exterior",speed:.15} : undefined})}>
              <option value="">Không có xe</option><option value="tracking">Camera bám xe</option>
              <option value="exterior">Xe đi ngang</option>
            </select>
            {active.vehicle && <label>Mở cửa lúc
              <input type="number" className="studio-input p-2 w-20" min="0" step=".1" defaultValue={active.vehicle.door}
                onBlur={e => update({vehicle:{...active.vehicle!, door:e.target.value ? Number(e.target.value) : undefined}})} />
            </label>}
            <select className="studio-input p-2" aria-label="Hiệu ứng" value={active.effect ?? ""}
              onChange={e => update({effect:e.target.value || undefined})}>
              <option value="">Không hiệu ứng</option><option value="steam">Hơi nóng</option>
              <option value="smoke">Khói</option><option value="dust">Bụi</option>
            </select>
            {(scene.stickman_overlay?.length ?? 0) > 1 && <label>Trao ly lúc
              <input type="number" className="studio-input p-2 w-20" min="0" step=".1" defaultValue={active.transfer?.time}
                onBlur={e => update({transfer:e.target.value === "" ? undefined : {
                  from:scene.stickman_overlay![0].character_id,to:scene.stickman_overlay![1].character_id,time:Number(e.target.value)
                }})} />
            </label>}
          </div>
        </details>}
        {active.layered && <details className="space-y-2">
          <summary className="cursor-pointer font-medium">Hành động của cảnh</summary>
          <div className="flex items-center gap-2 flex-wrap text-xs">
            <select aria-label="Nhân vật" className="studio-input p-2" value={actor} onChange={e => setActor(e.target.value)}>
              {scene.stickman_overlay?.map(a => <option key={a.character_id}>{a.character_id}</option>)}
            </select>
            <select aria-label="Hành động" className="studio-input p-2" value={action} onChange={e => setAction(e.target.value)}>
              <optgroup label="Di chuyển">
                <option value="idle">Chờ</option><option value="walk">Đi bộ</option><option value="run">Chạy</option>
                <option value="sprint">Tăng tốc</option><option value="stop">Dừng</option><option value="turn_around">Quay người</option>
                <option value="slide_in">Trượt vào</option>
              </optgroup>
              <optgroup label="Sinh hoạt">
                <option value="sit_down">Ngồi xuống</option><option value="stand_up">Đứng lên</option><option value="lie_down">Nằm</option>
                <option value="chin_rest">Chống cằm</option><option value="stretch">Vươn vai</option><option value="jump">Nhảy</option>
                <option value="slump_collapse">Gục xuống</option>
              </optgroup>
              <optgroup label="Ăn uống">
                <option value="hold_cup">Cầm ly</option><option value="drink">Uống</option><option value="chew">Nhai</option>
                <option value="choke">Sặc</option><option value="set_cup">Đặt ly</option><option value="spill_drink">Làm đổ nước</option>
              </optgroup>
              <optgroup label="Mua sắm">
                <option value="pick_item">Lấy hàng</option><option value="drop_in_cart">Bỏ giỏ</option><option value="scan_qr">Quét mã QR</option>
                <option value="tap_pay">Chạm thanh toán</option><option value="carry_bags">Xách túi</option><option value="open_box">Mở hộp</option>
                <option value="return_item">Trả hàng</option>
              </optgroup>
              <optgroup label="Công nghệ">
                <option value="use_phone">Dùng điện thoại</option><option value="tap_phone">Bấm điện thoại</option><option value="scroll_phone">Lướt màn hình</option>
                <option value="type_laptop">Gõ laptop</option><option value="stare_screen">Nhìn màn hình</option><option value="drop_phone">Rơi điện thoại</option>
              </optgroup>
              <optgroup label="Tài chính">
                <option value="pull_wallet">Rút ví</option><option value="count_money">Đếm tiền</option><option value="hand_cash">Đưa tiền</option>
                <option value="receive_bill">Nhận hóa đơn</option><option value="check_empty_wallet">Xem ví trống</option><option value="swipe_card">Quẹt thẻ</option>
                <option value="clutch_wallet">Ôm chặt ví</option>
              </optgroup>
              <optgroup label="Phương tiện">
                <option value="open_car_door">Mở cửa xe</option><option value="sit_in_car">Ngồi trong xe</option><option value="drive_car">Lái xe</option>
                <option value="brake_hard">Phanh gấp</option><option value="exit_car">Bước xuống xe</option>
              </optgroup>
              <optgroup label="Hội thoại">
                <option value="point">Chỉ tay</option><option value="cross_arms">Khoanh tay</option><option value="nod">Gật đầu</option>
                <option value="shake_head">Lắc đầu</option><option value="shrug">Nhún vai</option><option value="wave">Vẫy tay</option>
                <option value="check_watch">Xem đồng hồ</option>
              </optgroup>
              <optgroup label="Phản ứng">
                <option value="shock">Giật mình</option><option value="step_back">Lùi lại</option><option value="facepalm">Vỗ trán</option>
                <option value="hands_on_head">Ôm đầu</option><option value="fall_back">Ngã ngửa</option><option value="flee">Bỏ chạy</option>
                <option value="grab">Cầm đồ</option><option value="release">Đặt xuống</option>
              </optgroup>
            </select>
            <label>Giây <input className="studio-input p-2 w-20" type="number" step=".1" min=".1" value={duration}
              onChange={e => setDuration(Number(e.target.value))} /></label>
            <button type="button" disabled={busy || duration <= 0} className="studio-btn-secondary p-2 rounded-lg"
              onClick={() => {
                const start = Math.max(0,...tracks.filter(t => t.actor===actor).map(t => t.end));
                editTracks.mutate([...tracks,{actor,action,start,end:Math.round((start+duration)*100)/100}]);
              }}>Thêm hành động</button>
          </div>
          {tracks.map((t,i) => <div key={i} className="flex gap-2 text-xs">
            <span>{t.actor} · {t.start}–{t.end}s · {t.action}</span>
            {t.action === "grab" && <select aria-label="Vật cầm" disabled={busy} value={t.prop ?? "coffee"}
              onChange={e => editTracks.mutate(tracks.map((item, n) => n === i
                ? {...item, prop: e.target.value as NonNullable<typeof t.prop>} : item))}>
              <option value="coffee">Ly cà phê</option><option value="phone">Điện thoại</option>
              <option value="wallet">Ví tiền</option><option value="money">Tiền mặt</option>
              <option value="receipt">Hóa đơn</option><option value="box">Hộp hàng</option>
              <option value="bag">Túi mua sắm</option><option value="card">Thẻ ngân hàng</option>
              <option value="laptop">Laptop</option><option value="watch">Đồng hồ</option>
            </select>}
            <button type="button" disabled={busy} onClick={() => editTracks.mutate(tracks.filter((_,n) => n!==i))}>Bỏ</button>
          </div>)}
        </details>}
        {scene.shot_urls?.[index] && <details>
          <summary className="cursor-pointer font-medium">Điểm tương tác và lớp che</summary>
          <select className="studio-input p-2 my-2" value={active.layered ? point : "focus"} onChange={e => { setPoint(e.target.value); setCorner(undefined); }}>
            <option value="focus">Vùng thao tác · chọn hai góc</option>
            {active.layered && <>
            <option value="seat">Mặt ghế</option><option value="floor">Chân đứng</option>
            <option value="table">Mặt bàn</option><option value="cup">Vị trí ly</option>
            <option value="wheel">Vô lăng</option><option value="door">Cửa</option>
            <option value="mask">Vùng che · chọn hai góc</option><option value="window">Cửa sổ · chọn hai góc</option>
            </>}
          </select>
          <div className="relative max-w-64">
            <img alt="Chọn vị trí trên nền" src={scene.shot_urls[index]!} className="w-full cursor-crosshair"
              onClick={e => {
                if (busy) return;
                const rect = e.currentTarget.getBoundingClientRect();
                const coord = [(e.clientX-rect.left)/rect.width,(e.clientY-rect.top)/rect.height];
                const field = active.layered ? point : "focus";
                if (field === "mask" || field === "window" || field === "focus") {
                  if (!corner) { setCorner(coord); return; }
                  update({[field]: [Math.min(corner[0],coord[0]),Math.min(corner[1],coord[1]),
                    Math.max(corner[0],coord[0]), Math.max(corner[1],coord[1])]});
                  setCorner(undefined);
                } else update({anchors:{...active.anchors,[point]:coord}});
              }} />
            {[active.mask, active.window, active.focus].map((box, i) => box && <div key={i} className="absolute pointer-events-none border-2 border-orange-500 bg-orange-300/25"
              style={{left:box[0]*100+"%",top:box[1]*100+"%",width:(box[2]-box[0])*100+"%",height:(box[3]-box[1])*100+"%"}} />)}
            {Object.entries(active.anchors ?? {}).map(([name, p]) => <span key={name} className="absolute pointer-events-none bg-orange-500 text-white rounded px-1 text-xs"
              style={{left:p[0]*100+"%",top:p[1]*100+"%"}}>{name}</span>)}
          </div>
        </details>}
        <fieldset disabled={busy} key={active.id} className="flex flex-wrap gap-2 items-end text-xs">
          <label className="flex items-center gap-1">
            <input type="checkbox" checked={!!active.layered} onChange={e => update({layered:e.target.checked})} />
            Nền sạch · ghép nhân vật
          </label>
          <label>Cỡ cảnh
            <select className="studio-input block p-2 mt-1" value={active.shot_type ?? "medium_scene"}
              onChange={e => update({shot_type:e.target.value})}>
              <option value="wide_world">Toàn cảnh</option><option value="medium_scene">Trung cảnh</option>
              <option value="close_reaction">Cận mặt</option><option value="macro_object_only">Cận vật</option>
            </select>
          </label>
          <label>Camera
            <select className="studio-input block p-2 mt-1" value={active.motion ?? "static"} onChange={e => update({ motion: e.target.value })}>
              <option value="static">Tĩnh</option><option value="slow_zoom_in">Tiến gần</option>
              <option value="zoom_out">Lùi xa</option><option value="pan_left">Lướt trái</option>
              <option value="pan_right">Lướt phải</option>
            </select>
          </label>
          {index > 0 && <label>Cắt trước cụm lời
            <input className="studio-input block mt-1 p-2" defaultValue={active.cut_before?.phrase}
              placeholder="Tự canh theo lời" onBlur={e => {
                const phrase = e.target.value.trim();
                if (phrase !== (active.cut_before?.phrase ?? "")) update({ cut_before: { phrase } });
              }} />
          </label>}
          <button type="button" disabled={!index} onClick={() => move(index,index-1)}>← Trước</button>
          <button type="button" disabled={index === shots.length-1} onClick={() => move(index,index+1)}>Sau →</button>
          {picker(true)}
          <button type="button" className="text-red-700" onClick={() => save.mutate(shots.filter(s => s.id !== active.id))}>Bỏ góc</button>
          <label className="flex gap-1"><input type="checkbox" checked={!!active.locked} onChange={e => update({ locked:e.target.checked })} />Khóa góc</label>
        </fieldset>
      </>}
    </section>
  );
}
