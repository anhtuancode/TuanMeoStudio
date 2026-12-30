"""Animated product comparisons on a 540×960 logical canvas."""
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

INK = "#102339"
CLOUD = "#fcf7ed"
GOLD = "#ffcc54"
RED = "#fc6260"
MINT = "#49e4cf"


@lru_cache(maxsize=32)
def font(size):
    try:
        return ImageFont.truetype("arialbd.ttf",size)
    except OSError:
        return ImageFont.truetype("DejaVuSans-Bold.ttf",size)


def label(d, text, x, y, size=32, color=CLOUD, width=390):
    while size>14 and d.textlength(text,font=font(size))>width:
        size-=1
    d.text((x,y),text,font=font(size),anchor="mm",fill=color)


def cup(d,x,y,index,price,active):
    h = (94,132,165)[index]
    c = (CLOUD,"#ff953b","#4ecafa")[index]
    if active:
        d.rounded_rectangle((x-58,y-h-16,x+58,y+62),18,"#243c50",GOLD,4)
    d.polygon([(x-42,y-h),(x+42,y-h),(x+31,y),(x-31,y)],c)
    d.rounded_rectangle((x-46,y-h-6,x+46,y-h+7),6,CLOUD)
    label(d,"SML"[index],x,y-h//2,28,INK)
    label(d,f"{price}K",x,y+31,28,GOLD if active else CLOUD)


def shirt(d,x,y):
    d.polygon([(x-33,y),(x-87,y+23),(x-99,y+80),(x-75,y+106),(x-65,y+85),
               (x-65,y+190),(x+65,y+190),(x+65,y+85),(x+75,y+106),(x+99,y+80),
               (x+87,y+23),(x+33,y)],"#ff9b44",CLOUD,4)
    d.arc((x-35,y-25,x+35,y+32),0,180,INK,7)
    d.line((x-62,y+170,x+62,y+170),CLOUD,3)


def graphic(d, cfg, u):
    k,vals = cfg["kind"][3:], cfg["values"]
    d.rounded_rectangle((46,120,480,448),24,INK,"#47687d",3)
    if cfg["product"]=="cup":
        title = {"menu":"CHỌN CỠ LY","upgrade":"NÂNG CỠ","decoy":"CHIM MỒI","hide":"CHE LY GIỮA","difference":"CHI THÊM"}[k]
        label(d,title,263,150,26,MINT)
        if k in ("upgrade","difference"):
            start,end = vals
            cup(d,150,353,1 if k=="upgrade" else 0,start,False)
            cup(d,378,353,2,end,True)
            label(d,"+"+str(end-start)+"K",261,274,32,GOLD,108)
            d.line((220,310,300,310),MINT,6)
            d.polygon([(309,310),(291,299),(291,321)],MINT)
        else:
            for i,v in enumerate(vals):
                if cfg["motion"]=="reveal" and u<i*.16:
                    continue
                cup(d,125+i*138,354,i,v,i==2 and k!="hide" or i==0 and k=="hide")
            if k=="decoy" and u>.14:
                d.line((310,285,340,285),RED,7)
                d.polygon([(349,285),(330,273),(330,297)],RED)
                d.rounded_rectangle((211,254,315,305),9,"#ae2b39")
                label(d,"MỒI",263,280,24)
            if k=="hide" and u>.16:
                d.line((211,214,315,391),RED,10)
                d.line((211,391,315,214),RED,10)
    elif k=="history":
        label(d,"LỊCH SỬ GIÁ",263,157,29,MINT)
        xs = [114,263,411]
        ys = [331-round((v-min(vals))*95/max(1,max(vals)-min(vals))) for v in vals]
        for i,(x,y) in enumerate(zip(xs,ys)):
            if u<i*.18:
                continue
            if i:
                d.line((xs[i-1],ys[i-1],x,y),MINT,5)
            d.ellipse((x-8,y-8,x+8,y+8),GOLD)
            label(d,f"{vals[i]}K",x,y-33,28,GOLD)
        for x,word in zip(xs,["Tuần trước","Niêm yết","Giá cuối"]):
            label(d,word,x,403,20,CLOUD,130)
    elif k=="shops":
        label(d,"SO SÁNH CÙNG MẪU",263,162,27,MINT)
        for i,v in enumerate(vals):
            x=157+i*214
            label(d,"SHOP "+"AB"[i],x,233,27)
            label(d,f"{v}K",x,305,44,GOLD if v==min(vals) else CLOUD)
            if v==min(vals) and u>.22:
                d.line((x-22,374,x-6,392,x+27,351),MINT,9)
    elif k=="anchor":
        y=218+round(60*min(1,u*2))
        label(d,f"{vals[0]}K",263,165,48,GOLD)
        d.line((263,194,263,y+105),CLOUD,8)
        d.ellipse((241,y-24,285,y+20),outline=CLOUD,width=8)
        d.line((224,y+38,302,y+38),CLOUD,12)
        d.arc((184,y+10,342,y+128),0,180,CLOUD,12)
        for x in (184,342):
            d.polygon([(x,y+49),(x-17,y+84),(x+17,y+84)],CLOUD)
    elif k=="tap":
        d.rounded_rectangle((122,143,404,423),32,"#20485d",CLOUD,4)
        label(d,f"{vals[0]}K",263,202,46,GOLD)
        d.rounded_rectangle((154,279,372,355),18,MINT)
        label(d,"MUA NGAY" if u<.53 else "ĐÃ MUA",263,317,29,INK)
        y=round(405-85*min(1,u*2.2))
        d.rounded_rectangle((273,y,303,y+55),14,"#ffcfaf",INK,3)
        if .43<=u<.67:
            d.ellipse((247,279,327,359),outline=GOLD,width=4)
    else:
        if not cfg['hook'] and k=='sale':
            d.rounded_rectangle((70,137,278,427),22,'#25415a',CLOUD,3)
            d.line((140,151,213,151),CLOUD,4)
        shirt(d,172,183)
        if k=="sale":
            label(d,f"{vals[0]}K",364,229,37,CLOUD,148)
            if u>.06:
                d.line((298,242,430,216),RED,7)
        elif k=="final_price":
            label(d,"GIÁ CUỐI",365,225,24,MINT,148)
        label(d,f"{vals[-1]}K",364,321,46,GOLD,154)
        if k=="sale":
            pct=round(100*(1-vals[-1]/vals[0]))
            label(d,f"−{pct}%",365,382,28,MINT,140)


@lru_cache(maxsize=42)
def sprite(role, expression, facing, pose, talking, height):
    from stickman_compositor import render_stickman_rgba
    spec = dict(character_archetype=role,expression=expression,pose=pose,facing=facing)
    return render_stickman_rgba(spec,target_height=height,supersample=2,talk_open=talking)


def frame(backdrop,cfg,index,count,fps):
    import math
    u=index/max(1,count-1)
    out=backdrop.resize((540,960)).convert("RGB")
    d=ImageDraw.Draw(out)
    graphic(d,cfg,u)
    two=cfg["actor"]=="pair"
    kind=cfg["kind"]
    pose="panicking" if cfg["hook"] else "pointing_up" if kind in ("az_decoy","az_hide","az_shops","az_history") else "shrug" if kind in ("az_anchor","az_difference") else "standing"
    actor=sprite("host_cam",cfg["expression"] if u>.2 or cfg["hook"] else "neutral",
                 "right" if two else "front",pose,index%8<3,220 if two else 248 if cfg["hook"] else 231)
    x=143 if two else 158 if pose=='pointing_up' else 340 if kind in ('az_tap','az_anchor') else 252
    y=667-actor.height-round(4*math.sin(index/fps*5))
    if cfg["hook"]:
        y+=round(18*max(0,1-index/(fps*.35)))
    out.paste(actor,(x-actor.width//2,y),actor)
    if two:
        seller=sprite("boss_suit","smug","left","standing",False,215)
        out.paste(seller,(374-seller.width//2,667-seller.height),seller)
    return out.resize(backdrop.size,Image.Resampling.BILINEAR)
