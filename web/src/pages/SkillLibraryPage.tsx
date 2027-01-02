import {useState} from "react";
import {useQuery} from "@tanstack/react-query";
import {LibraryHeader} from "../components/StudioSkills";

const survival = {
  door:"Cửa căn hộ", stairs:"Cầu thang", hai:"Bàn radio", ferry:"Phà", window:"Cửa sổ",
  gate:"Cổng", school:"Trường học", hall:"Sảnh", forest:"Rừng", beach:"Bãi biển",
};
export const backgrounds:Record<string,string> = {
  garden:"Vườn",road:"Đường làng",court:"Công đường",study:"Thư phòng",library:"Thư viện",
  desk:"Bàn viết",camp:"Doanh trại",gate:"Cổng thành",wall:"Tường thành",hall:"Đại điện",
  forest:"Rừng",river:"Sông",room:"Phòng",temple:"Đền",pier:"Bến thuyền",street:"Phố cổ",
  store:"Kho",market:"Chợ",prison:"Nhà lao",house:"Nhà dân",palace:"Cung điện",
  bedroom:"Phòng ngủ",tea:"Quán trà",paper:"Giấy cổ",
};
type Catalog={locations:string[];cast:Record<string,string>;poses:string[];inserts:string[]};
const categories={background:"Bối cảnh",character:"Nhân vật",pose:"Dáng Miêu tiên sinh",insert:"Minh họa"};
const lights={day:"Ngày",dusk:"Chiều",night:"Đêm",candle:"Ánh nến"};

export default function SkillLibraryPage({history,standalone=false}:{history:boolean; standalone?:boolean}){
  const [kind,setKind]=useState<keyof typeof categories>("background");
  const [light,setLight]=useState("day");
  const [search,setSearch]=useState("");
  const [copied,setCopied]=useState("");
  const catalog=useQuery<Catalog>({queryKey:["history-art"],enabled:history,queryFn:async()=>{
    const result=await fetch("/api/history/sample");
    if(!result.ok)throw Error("Không tải được kho Miêu Sử Quán");
    return result.json();
  }});
  const data=catalog.data;
  const entries=history?(kind==="background"?data?.locations:kind==="character"?Object.keys(data?.cast??{}):kind==="pose"?data?.poses:data?.inserts):Object.keys(survival);
  const names:Record<string,string>=history?(kind==="character"?data?.cast??{}:kind==="background"?backgrounds:{}):survival;
  const results=(entries??[]).filter(code=>(code+" "+(names[code]??"")).toLowerCase().includes(search.trim().toLowerCase()));
  return <section className="space-y-5">
    <LibraryHeader standalone={standalone}/>
    <div className="studio-card space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap gap-3 items-center justify-between">
        {history ? (
          <div className="studio-segmented" role="group" aria-label="Loại tài nguyên">
            {Object.entries(categories).map(([key,name])=><button key={key}
              className={`studio-seg-item ${key===kind?"studio-seg-active":""}`}
              aria-pressed={key===kind} onClick={()=>{setKind(key as keyof typeof categories);setSearch("");setCopied("")}}>{name}</button>)}
          </div>
        ) : <span />}
        <div className="flex flex-wrap gap-2 items-center">
        {history&&<select className="studio-input px-3 py-2 text-sm" aria-label="Ánh sáng" value={light} onChange={e=>setLight(e.target.value)}>
          {Object.entries(lights).map(([k,v])=><option key={k} value={k}>{v}</option>)}
        </select>}
        <input className="studio-input px-3 py-2 text-sm min-w-0" placeholder="Tìm theo tên hoặc mã" aria-label="Tìm tài nguyên" value={search} onChange={e=>setSearch(e.target.value)}/>
        </div>
      </div>
      <p className="text-sm text-[var(--studio-muted)]">{history?"Mẫu dùng trong kịch bản Miêu Sử Quán":"Bối cảnh riêng của Sinh tồn. Các cảnh dùng chung lấy nền từ kho người que."} · {results.length} mẫu</p>
      {catalog.isError?<button className="studio-btn-secondary p-2 rounded-lg" onClick={()=>catalog.refetch()}>Tải lại kho</button>:history&&catalog.isLoading?<p>Đang tải…</p>:!results.length?<p>Không tìm thấy mẫu phù hợp.</p>:null}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-3">
        {results.map(code=>{
          const url=history?"/api/history/art/"+kind+"/"+code+"?light="+light:"/api/library/assets/survival/background/"+code;
          const value=kind==="insert"?"insert="+code:code;
          return <article key={code} className="studio-card overflow-hidden">
            <img src={url} alt={names[code]??code} loading="lazy" className="w-full aspect-video object-contain bg-[var(--studio-surface-2)]"/>
            <div className="p-3 text-sm space-y-1">
              <div className="font-semibold">{names[code]??code}</div>
              <div className="flex flex-wrap gap-2 items-center justify-between">
                <code className="text-xs break-all">{value}</code>
                <button className="text-xs font-semibold text-[var(--studio-accent)]" onClick={async()=>{
                  try{await navigator.clipboard.writeText(value);setCopied(code)}catch{setCopied("error")}
                }}>{copied===code?"Đã chép":"Chép mã"}</button>
              </div>
            </div>
          </article>
        })}
      </div>
      {copied==="error"&&<p role="alert">Chọn và sao chép mã trực tiếp bên dưới hình.</p>}
    </div>
  </section>
}
