import {useState} from "react";

type Issue = "idea"|"slug"|"sources"|"names"|"script"|"title"|"hook"|"minutes";
const guides:Record<Issue,string>={
  idea:"Nhập ý tưởng hoặc dán lời kể vào ô nội dung. Với Sinh tồn, mỗi dòng là một cảnh.",
  slug:"Kiểm tra mã dự án, dùng tên khác nếu đã trùng.",
  sources:"Kiểm tra mã ở cuối phần chỉ dẫn trước dấu |. Mỗi mã cần có nội dung trong bảng nguồn. Ví dụ { \"Q\": \"Bình luận\" }.",
  names:"Dùng cặp tên và cách đọc trong JSON. Để trống từ điển bằng {}.",
  script:"Mỗi hồi bắt đầu bằng #. Kiểm tra thứ tự mã cảnh và dấu | trước lời kể.",
  title:"Nhập tên tập từ 1 đến 128 ký tự.",
  hook:"Nhập chữ ảnh bìa từ 1 đến 26 ký tự.",
  minutes:"Chọn thời lượng phù hợp với lượng lời kể. Có thể dựng thử trước khi dựng cả tập.",
};
function load(skill:string){
  try{
    const data=JSON.parse(localStorage.getItem("studio.help."+skill)??"{}");
    return Object.fromEntries(Object.keys(guides).map(k=>[k,Number.isInteger(data[k])?Math.min(99,Math.max(0,data[k])):0])) as Record<Issue,number>;
  }catch{return {} as Record<Issue,number>}
}

export function useSkillHelp(skill:string){
  const [counts,setCounts]=useState(()=>load(skill));
  const [issue,setIssue]=useState<Issue>();
  function report(message:string){
    const detected:Issue|undefined=/nguồn|sources/i.test(message)?"sources":
      /slug|mã dự án|trùng tên/i.test(message)?"slug":/phát âm|names/i.test(message)?"names":
      /ý tưởng|idea|lời kể/i.test(message)?"idea":
      /title|tên tập/i.test(message)?"title":/hook|ảnh bìa/i.test(message)?"hook":
      /phút|minutes/i.test(message)?"minutes":/dòng|cảnh|hồi|kịch bản|script|đạo cụ|nhân vật/i.test(message)?"script":undefined;
    const key=skill==="history"?(detected==="idea"?"script":detected):
      detected==="script"?"idea":detected==="idea"||detected==="slug"?detected:undefined;
    setIssue(key);
    if(!key)return;
    const next={...counts,[key]:Math.min(99,(counts[key]||0)+1)};
    setCounts(next);
    try{localStorage.setItem("studio.help."+skill,JSON.stringify(next))}catch{}
    focus(key,Number(message.match(/(?:cảnh|dòng) (\d+)/i)?.[1]));
  }
  function focus(key:Issue,sceneNumber?:number){
    const target=document.getElementById(key==="idea"?"idea":skill+"-"+key);
    const panel=target?.closest("details");
    if(panel)panel.open=true;
    target?.focus();
    target?.scrollIntoView({block:"center"});
    if(skill==="history"&&key==="script"&&sceneNumber&&target instanceof HTMLTextAreaElement){
      let start=0,index=0;
      for(const row of target.value.split("\n")){
        if(row.trim()&&!row.trim().startsWith("#")&&++index===sceneNumber){
          target.setSelectionRange(start,start+row.length);
          target.scrollTop=Math.max(0,target.scrollHeight*start/target.value.length-target.clientHeight/2);
          break;
        }
        start+=row.length+1;
      }
    }
  }
  const common=(Object.keys(guides) as Issue[]).filter(k=>counts[k]>=2).sort((a,b)=>counts[b]-counts[a])[0];
  function reset(){
    setIssue(undefined);
    setCounts({} as Record<Issue,number>);
    try{localStorage.removeItem("studio.help."+skill)}catch{}
  }
  return {report,focus,issue,clear:()=>setIssue(undefined),reset,common,guide:guides[issue??common]};
}
