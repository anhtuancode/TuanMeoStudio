"""Author-directed cutaways, labels are illustrative, never facsimiles."""
from math import sin
from history_art import INK, CREAM, GOLD, BRICK, MOSS, label, oval, wood, poly, ImageDraw, ImageFilter

TYPES=("scroll","map","links","timeline","cup","book","files","battle","family","landscape")


def draw(bg,s,t):
    kind=s["insert"]
    if kind=="landscape":
        return bg.copy()
    im=bg.filter(ImageFilter.BoxBlur(3)) if s["bg"]!="paper" else bg.copy()
    d=ImageDraw.Draw(im)
    items=s["note"].split("~")
    u=t/s["duration"]
    if kind=="cup":
        wood(d,0,466,1280,255)
        oval(d,658,513,224,32,"#543630")
        oval(d,640,480,211,36,"#d0e0c9",INK,4)
        oval(d,640,469,174,19,"#679592",INK,3)
        d.pieslice((492,190,788,485),0,180,CREAM,INK,5)
        d.arc((510,227,770,469),4,176,"#427277",9)
        oval(d,640,337,147,33,"#a6c7be",INK,4)
        oval(d,640,344,132,19,"#7e5031")
        for j in range(3):
            d.line([(582+54*j+9*sin(i*.056+t*3+j),295-i) for i in range(123)],"#efe3cb",4)
        label(d,640,554,"VÍ DỤ GIẢ ĐỊNH",28,CREAM)
        return im
    y=round(12*(1-u))
    d.rounded_rectangle((124,140+y,1166,567+y),14,"#725344")
    d.rounded_rectangle((111,128+y,1154,552+y),14,"#f8e8c5",INK,4)
    d.rectangle((137,149+y,1129,532+y),None,"#ac8252",2)
    if kind=="book":
        d.line((640,130+y,640,547+y),"#b58d61",9)
        for x in (390,890):
            for i in range(8):
                d.line((x-170,320+i*21,x+155-i%3*30,320+i*21),"#cead78",3)
        for j,v in enumerate(items[:2]):
            label(d,390+j*500,252,v,min(46,680//len(v)),BRICK,True)
            if t>j*2:
                x=220+500*j
                d.line((x,289,x+int(320*min(1,(t-j*2)/2)),289),BRICK,5)
    elif kind in ("timeline","links","map","family","battle"):
        if kind in ("map","battle"):
            for i in range(30):
                x=187+(i*47)%902
                h=55+22*sin(i)
                poly(d,[(x-27,265),(x,265-h),(x+34,265)],"#c9c09a",None)
            d.line([(x,402+29*sin(x*.016)) for x in range(145,1126)],"#75a399",15)
            label(d,640,176,"SƠ ĐỒ MINH HỌA  ·  KHÔNG THEO TỈ LỆ",17,MOSS)
        for i,name in enumerate(items):
            x=round(270+i*730/max(1,len(items)-1))
            pos=342 if kind!="family" else 241 if i==0 else 399
            if i:
                v=max(0,min(1,(u*1.5-(i-1)/len(items))*len(items)))
                if v:
                    line=BRICK if kind=="battle" else MOSS
                    start=(270,241) if kind=="family" else (last,342)
                    tip=(round(start[0]+v*(x-start[0])),round(start[1]+v*(pos-start[1])))
                    d.line((start,tip),line,7)
                    poly(d,[tip,(tip[0]-20,tip[1]-11),(tip[0]-20,tip[1]+11)],line,None)
                if v<1:
                    break
            last=x
            oval(d,x,pos,24,24,BRICK,GOLD,4)
            label(d,x,pos,str(i+1),19,CREAM)
            label(d,x,pos+65 if kind not in ("map","battle") else 479,name,min(30,362//len(name)),INK,True)
    elif kind=="files":
        for i,v in enumerate(items):
            width=920/len(items)
            x=640+(i-(len(items)-1)/2)*width
            offset=round(36*(1-min(1,max(0,t-i*.6))))
            d.rounded_rectangle((x-width*.46,215+offset,x+width*.46,470+offset),12,CREAM,MOSS,3)
            label(d,x,271+offset,f"0{i+1}",28,BRICK)
            label(d,x,360+offset,v,min(33,int(width*1.4/len(v))),INK,True)
            if t>1+i*.8:
                d.line((x-61,408+offset,x+61,408+offset),GOLD,5)
    else:
        for x in (92,1124):
            wood(d,x,112,46,473)
        label(d,640,258,items[0],min(65,1360//len(items[0])),BRICK,True)
        d.line((275,315,1005,315),GOLD,3)
        for i,v in enumerate(items[1:]):
            if t>.6+i:
                label(d,640,376+50*i,v,min(41,1130//len(v)),INK,True)
        if t>2:
            size=42+round(20*max(0,1-(t-2)*5))
            d.rectangle((1030-size,460-size,1030+size,460+size),BRICK)
            label(d,1030,460,"SỬ",32,CREAM,True)
    return im
