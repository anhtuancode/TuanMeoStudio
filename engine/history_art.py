"""Layered paper theatre. Coordinates are in a 1280 x 720 design space."""
from functools import lru_cache
from math import sin, cos, pi
import random
from history_costume import costume,trim
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageColor, ImageFilter

INK,BRICK,GOLD,CREAM,MOSS = "#2c221e","#8c3b3b","#d4a359","#faf3e0","#224a36"
LOCATIONS = "garden road court study library desk camp gate wall hall forest river room temple pier street store market prison house palace bedroom tea paper".split()
DAY = "day dusk night candle".split()
ACTIONS = "walk run hop retreat talk nod shake point shock tremble cry laugh hold give receive drop drink book write sleep kneel bow fall ghost".split()
POSES = "neutral explain book think eureka shock suspicious smug sad cta peek facepalm detective map scroll whisper".split()
CAST = {
    "host":("Miêu tiên sinh",BRICK,"cat"),
    "trai":("Nguyễn Trãi","#265455","scholar"),
    "lo":("Nguyễn Thị Lộ","#903e48","bun"),
    "king":("Lê Thái Tông","#ba712c","king"),
    "thanh":("Lê Thánh Tông","#994532","king"),
    "guard":("Quân sĩ","#536a82","guard"),
    "guard2":("Quân sĩ","#925038","guard"),
    "elder":("Người xưa","#7c6946","old"),
}
OUTSIDE = set("garden road camp gate wall forest river temple pier street market".split())


@lru_cache(80)
def font(size, bold=True, serif=False):
    face = ("timesbd" if bold else "times") if serif else ("segoeuib" if bold else "segoeui")
    return ImageFont.truetype(face+".ttf",size)


def label(d,x,y,s,size=24,color=INK,serif=False,anchor="mm"):
    d.text((x,y),s,font=font(size,True,serif),fill=color,anchor=anchor)


def oval(d,x,y,w,h,c,edge=None,width=3):
    d.ellipse((x-w,y-h,x+w,y+h),c,edge,width)


def poly(d,p,c,edge=INK,w=3):
    d.polygon(p,c)
    if edge:
        d.line(p+[p[0]],edge,w,joint="curve")


def wood(d,x,y,w,h,c="#753d2a"):
    d.rectangle((x,y,x+w,y+h),c,INK,3)
    d.line((x+4,y+4,x+w-4,y+4),"#d4985c",2)
    d.line((x+4,y+h-6,x+w-4,y+h-6),"#482b26",3)


def roof(d,x,y,w,h):
    for side in [-1,1]:
        p=[(x,y-h),(x+side*w*.72,y-16),(x+side*w,y-40),(x+side*w*.90,y+8),(x,y+20)]
        poly(d,p,"#453c40")
        for k in range(1,17):
            u=k/17
            d.line((x+side*u*w*.65,y-h+u*(h-16),x+side*u*w*.89,y+16-8*u),"#85665a",3)
    d.line([(x-w,y-40),(x-w*.75,y-12),(x,y-h),(x+w*.75,y-12),(x+w,y-40)],"#ce9155",5)


def shrine(d,x,y,w):
    h=w*.47
    wood(d,x-w*.72,y-h,w*1.44,h)
    for j in range(-3,4):
        xx=x+j*w*.2
        wood(d,xx-w*.065,y-h*.85,w*.13,h*.84,"#432e2b")
        d.line((xx,y-h*.85,xx,y-2),GOLD,2)
    roof(d,x,y-h,w,h*.65)
    for k in range(3):
        d.rectangle((x-w*(.65+.06*k),y+k*8,x+w*(.65+.06*k),y+k*8+8),"#ad9372",INK)


def tree(d,r,x,y,s,fruit=False):
    for i in [-1,0,1]:
        dx=i*s*.60
        p=[(x,y),(x-19,y-s*.42),(x+dx,y-s*.95)]
        d.line(p,"#473029",int(s*.15),joint="curve")
        d.line(p,"#865435",int(s*.08),joint="curve")
        for j in range(48):
            xx=x+dx+r.uniform(-.5,.5)*s
            yy=y-s*.96+r.uniform(-.34,.23)*s
            oval(d,xx,yy,s*.22,s*.18,["#34493a","#445941","#627343","#89924f"][j//12])
        if fruit:
            for _ in range(12):
                xx=x+dx+r.randint(-110,110)
                yy=y-s*.79+r.randint(-55,40)
                for a,b in [(0,0),(12,2),(5,12)]:
                    oval(d,xx+a,yy+b,8,9,"#b54631","#743423",1)
                    oval(d,xx+a-2,yy+b-3,2,2,"#f49e52")


def lantern(d,x,y):
    d.line((x,y-160,x,y),INK,3)
    oval(d,x,y,34,46,"#aa3926",INK)
    for w in [23,11]:
        oval(d,x,y,w,44,"#d55429",GOLD,2)
    for v in [-1,1]:
        wood(d,x-16,y+v*42-5,32,10)
    for i in range(-3,4):
        d.line((x+i*2,y+47,x+i*2,y+73),GOLD,2)


def backdrop(bg,light):
    r=random.Random(bg)
    im=Image.new("RGB",(1280,720),"#f4ebd9")
    d=ImageDraw.Draw(im)
    if bg=="paper":
        for i in range(5400):
            x,y=r.randrange(1280),r.randrange(720)
            d.line((x,y,x+r.randrange(2,10),y),r.choice(["#ebdcc0","#faf1de"]))
        for a in [18,25,36]:
            d.rectangle((a,a,1279-a,719-a),None, "#b48b52",2)
        for x in [60,1220]:
            for y in [60,660]:
                for a in [25,17,9]:
                    d.rectangle((x-a,y-a,x+a,y+a),None,BRICK,2)
        return im
    if bg in OUTSIDE:
        colors={"day":("#a6c8c3","#fff0c3"),"dusk":("#bb7d6c","#ffd887"),
                "night":("#27314d","#8693a0"),"candle":("#705353","#ecc18b")}
        im=ImageOps.colorize(Image.linear_gradient("L").resize(im.size),*colors[light])
        d=ImageDraw.Draw(im)
        oval(d,890,156,76,76,"#fceac0")
        for j,c in enumerate(["#9eaa96","#7b907b","#4b6b5d"]):
            pts=[(x,295+j*69+58*sin(x/90+j)+27*sin(x/45)+r.randint(-7,7)) for x in range(0,1290,8)]
            poly(d,pts+[(1280,560),(0,560)],c,None)
        if bg in ("river","pier","garden","temple"):
            d.rectangle((0,409,1280,603),"#80a09a")
            for i in range(200):
                x,y=r.randrange(1280),r.randrange(415,580)
                d.line((x,y,x+r.randint(6,95),y),r.choice(["#cfcd9f","#52746f"]),2)
        d.rectangle((0,535,1280,720),"#cda776")
        for i in range(110):
            x,y=r.randrange(1280),r.randrange(541,720)
            d.line((x,y,x+r.randrange(8,80),y),r.choice(["#ae895e","#e2c290"]),2)
        if bg in ("river","pier"):
            poly(d,[(455,456),(960,456),(903,498),(511,498)],"#784735")
            wood(d,568,385,230,70)
            roof(d,685,384,156,71)
            if bg=="pier":
                for i in range(8):
                    wood(d,0,508+i*18,830,18)
        if bg in ("gate","wall","street","market","temple"):
            if bg in ("gate","wall"):
                d.rectangle((0,311,1280,530),"#89735d")
                for i in range(6):
                    for j in range(-1,17):
                        d.rectangle((j*88+i%2*44,320+i*35,j*88+i%2*44+88,355+i*35),None,"#645343",2)
            shrine(d,640 if bg!="temple" else 830,507,390 if bg!="street" else 255)
            if bg in ("street","market"):
                for x in [75,1205]:
                    shrine(d,x,531,251)
                    lantern(d,x,364)
            if bg=="market":
                for x in [155,1140]:
                    wood(d,x-125,483,250,85)
                    for j in range(18):
                        oval(d,x+r.randint(-90,90),r.randint(455,485),15,13,r.choice([BRICK,GOLD,MOSS]),INK,1)
        if bg=="camp":
            for x in [238,642,1046]:
                poly(d,[(x-176,512),(x,306),(x+175,512)],"#ebcb92")
                poly(d,[(x-55,512),(x,396),(x+54,512)],"#654939")
                d.line((x,333,x,158),INK,6)
                poly(d,[(x,162),(x+153,214),(x,257)],BRICK)
                oval(d,x+51,211,16,16,GOLD)
        if bg in ("road","forest","garden"):
            poly(d,[(600,445),(690,445),(1030,720),(154,720)],"#dfbe85",None)
            for x,s in [(301,203),(1090,251),(55,376)]:
                tree(d,r,x,535,s,bg=="garden")
        if bg in ("river","temple","forest","pier"):
            tree(d,r,72,567,318)
        for j in range(100):
            x=r.choice([r.randrange(160),r.randrange(1110,1280)])
            y=r.randrange(520,578)
            d.line((x,y,x+r.randint(-22,22),y-r.randint(10,54)),r.choice([MOSS,"#72934c"]),3)
    else:
        d.rectangle((0,0,1280,720),"#d8ac79")
        for y in range(488,720,31):
            wood(d,0,y,1280,32,"#a87149")
        for x in range(-900,2300,160):
            d.line((640+(x-640)*.44,488,x,720),"#66422f",2)
        for x in (128,944):
            wood(d,x,112,208,279)
            d.rectangle((x+12,124,x+196,375),"#85a09d" if light=="day" else "#3c4862")
            for i in range(7):
                d.line((x+12+i*30,124,x+12+i*30,375),INK,5)
            for i in range(4):
                d.line((x+12,145+i*65,x+196,145+i*65),INK,5)
        if bg in ("study","library","desk","store"):
            for x in ([48,870] if bg!="library" else [46,451,856]):
                for i in range(4):
                    wood(d,x,130+i*90,373,93,"#52322c")
                    for j in range(12):
                        xx=x+9+j*30
                        h=r.randint(42,74)
                        c=r.choice([MOSS,"#6e5361",BRICK,"#cd9866"])
                        d.rectangle((xx,214+i*90-h,xx+26,214+i*90),c,INK,2)
                        d.rectangle((xx+4,222+i*90-h,xx+20,239+i*90-h),CREAM)
        if bg in ("hall","court","palace"):
            wood(d,407,94,466,359,BRICK)
            for k in range(10):
                oval(d,640,278,157-k*5,157-k*5,None,GOLD,1)
            for k in range(16):
                a=k*pi/8
                oval(d,640+100*cos(a),278+100*sin(a),15,15,GOLD)
            poly(d,[(640+(63 if j%2==0 else 22)*cos(j*pi/8),278+(63 if j%2==0 else 22)*sin(j*pi/8)) for j in range(16)],GOLD,None)
        if bg in ("room","house","bedroom"):
            wood(d,615,410,582,104)
            d.rounded_rectangle((629,360,1192,425),18,"#ede0b2",INK,3)
            for x in (604,1170):
                wood(d,x,72,24,434)
                poly(d,[(x-48,80),(x+52,80),(x+14,290),(x+54,427),(x-29,427),(x-9,287)],BRICK)
        if bg=="prison":
            for x in range(0,1280,64):
                wood(d,x,70,21,421,"#4c4038")
        if bg=="tea":
            for x in (150,890):
                wood(d,x,420,242,38)
                for dx in (10,202):
                    wood(d,x+dx,458,26,68)
                oval(d,x+121,394,44,30,"#85aca1",INK)
        for x in [28,1211]:
            wood(d,x,0,46,553)
        wood(d,0,10,1280,68)
        for x in [150,1130]:
            lantern(d,x,160)
    if light!="day":
        dark={"dusk":"#8c4234","night":"#13213f","candle":"#331710"}[light]
        dim=Image.blend(im,Image.new("RGB",im.size,dark),.27 if light=="dusk" else .57)
        lamp=Image.radial_gradient("L").resize((820,820)).point(lambda v:max(0,245-1.55*v))
        warm=Image.blend(im,Image.new("RGB",im.size,"#ffab48"),.22)
        mask=Image.new("L",im.size)
        mask.paste(lamp,((476 if bg in OUTSIDE else -80),-140))
        im=Image.composite(warm,dim,mask)
    return im


@lru_cache(360)
def puppet(who,pose,blink=False,mouth=0,side=1,light="day",prop=""):
    name,cloth,kind=CAST.get(who) or costume(who)
    im=Image.new("RGBA",(350,420))
    d=ImageDraw.Draw(im)
    skin="#f9d397" if kind=="cat" else "#ffd8b1"
    cat=kind=="cat"
    hair="#d6cbc0" if kind=="old" else INK
    # Robe extends behind the face to eliminate a separate neck joint.
    d.rounded_rectangle((89,170,261,393),62,cloth,INK,6)
    poly(d,[(101,224),(127,196),(245,309),(234,331)],CREAM,INK,4)
    poly(d,[(242,210),(255,235),(121,352),(96,340)],"#f1d8a3",INK,4)
    d.rounded_rectangle((88,316,262,344),9,"#542b26",INK,4)
    d.rounded_rectangle((153,315,198,345),7,GOLD,INK,4)
    d.arc((99,323,251,381),20,160,GOLD,4)
    if kind=="bun":
        oval(d,163,72,63,62,INK)
        d.line((105,40,243,68),GOLD,7)
        for j in range(3):
            oval(d,235+j*8,65+j*6,10,10,"#f6988c",INK)
    if cat:
        for x,s in ((92,-1),(258,1)):
            poly(d,[(x-s*45,94),(x+s*53,12),(x+s*38,149)],skin,INK,6)
            poly(d,[(x-s*21,91),(x+s*43,36),(x+s*31,111)],"#da8871",None)
    else:
        for x in [73,277]:
            oval(d,x,168,20,25,skin,INK,5)
    oval(d,175,153,112,102,skin,INK,6)
    if cat:
        for x in [151,175,199]:
            poly(d,[(x-7,86),(x,114),(x+8,86)],"#ce7d40",None)
        for x,s in ((85,-1),(265,1)):
            for j in [-1,1]:
                d.line((x,197+j*5,x+s*35,197+j*10),INK,3)
    else:
        d.pieslice((62,44,288,222),180,360,hair,INK,5)
        d.arc((81,77,270,173),190,352,"#826551",4)
        d.rounded_rectangle((78,111,272,162),20,skin)
    if kind in ("scholar","old","cat","guard"):
        c="#962f2b" if cat else "#34343a"
        for i in range(3):
            d.rounded_rectangle((77+i*7,33+i*18,273-i*7,74+i*17),20,c,INK,5)
            d.line((104,50+i*18,245,46+i*18),GOLD if cat else "#6e6260",2)
        oval(d,175,80,14,14,GOLD,INK)
        oval(d,175,80,7,7,MOSS)
    if kind=="king":
        wood(d,42,41,266,22,"#3e2b25")
        d.rounded_rectangle((78,60,272,111),12,BRICK,INK,5)
        for x in range(96,270,32):
            oval(d,x,82,9,9,GOLD)
        for x in [49,300]:
            d.line((x,61,x,148),GOLD,3)
            for y in range(64,151,16):
                oval(d,x,y,6,7,"#fbe3af",INK,2)
    sad=pose in ("sad","cry","tremble","sleep")
    amazed=pose in ("shock","eureka","tremble")
    for x,s in ((129,-1),(221,1)):
        oval(d,x+15*s,193,22,10,"#ef9c82")
        if cat:
            oval(d,x,161,41,38,None,INK,5)
            d.line((169,156,181,156),INK,4)
        tilt=8 if sad else -8 if pose in ("suspicious","detective") else 2
        d.line((x-17*s,124-tilt,x+17*s,124+tilt),INK,5)
        if blink or pose in ("sleep","laugh","smug","cta"):
            d.arc((x-17,149,x+17,175),180 if not sad else 0,360 if not sad else 180,INK,5)
        else:
            if amazed:
                oval(d,x,161,24,26,CREAM,INK,4)
            xx=x+(0 if cat else 5)
            oval(d,xx,160,9,14 if not amazed else 9,INK)
            oval(d,xx+3,155,3,4,"white")
        if pose=="cry":
            oval(d,x,196,7,18,"#99c4ca")
    if cat:
        poly(d,[(166,177),(184,177),(175,185)],"#bd6961",INK,2)
    if mouth or amazed:
        oval(d,175,207,11+mouth*3,8+mouth*4,"#713636",INK)
        oval(d,175,212+mouth*2,8,4,"#ed9389")
    elif sad or pose in ("look","think","suspicious","detective"):
        d.arc((155,205,195,230),180,360,INK,5)
    else:
        d.arc((156,187,194,214),4,176,INK,4)
    if kind in ("scholar","old"):
        for s in [-1,1]:
            d.line([(175,193),(175+s*14,189),(175+s*37,204)],hair,7)
        poly(d,[(143,232),(175,240),(205,232),(195,278),(170,304),(159,266)],hair,INK)
    if who not in CAST:
        trim(im,who)
    if pose in ("book","scroll","map","write") or prop:
        if pose=="book":
            for s in (-1,1):
                poly(d,[(175,284),(175+s*89,267),(175+s*88,343),(175,361)],CREAM,INK,4)
                for j in range(4):
                    d.line((175+s*13,299+11*j,175+s*70,288+11*j),BRICK,3)
        else:
            d.rectangle((109,278,241,342),CREAM,INK,4)
            for x in (101,238):
                wood(d,x,268,15,86)
            for j in range(3):
                d.line((130,293+14*j,205,293+14*j),BRICK,3)
            if pose=="write":
                d.line((226,318,286,210),INK,8)
        for x in (94,255):
            oval(d,x,324,19,21,skin,INK,4)
    elif pose in ("think","whisper","suspicious","facepalm","detective","explain","eureka","point","cta","hold","drink","give","receive","pull"):
        x,y={"think":(194,232),"facepalm":(212,155),"whisper":(219,210),
             "suspicious":(250,176),"drink":(182,225),"cta":(282,241)}.get(pose,(286,272))
        d.line((227,311,x,y),INK,32)
        d.line((227,311,x,y),cloth,23)
        oval(d,x,y,20,22,skin,INK,4)
        if pose=="detective":
            d.line((x,y,244,193),INK,11)
            oval(d,236,164,50,51,None,GOLD,8)
        if pose=="drink":
            d.rounded_rectangle((151,198,213,228),8,"#afccc4",INK,4)
        if pose in ("point","explain","eureka"):
            d.line((x+10,y-6,x+28,y-30),INK,16)
            d.line((x+10,y-6,x+28,y-30),skin,10)
    if light!="day":
        tint=Image.new("RGBA",im.size,"#152440" if light=="night" else "#be5724")
        tint.putalpha(im.getchannel("A"))
        im=Image.blend(im,tint,.23 if light=="night" else .13)
    if side<0:
        im=ImageOps.mirror(im)
    return im


def actor(who,pose,t,h,side,light,level,prop=""):
    u=min(1,t/1.8)
    blink=(t+.17)%3.15<.13
    m=0 if pose=="sleep" else level
    sprite=puppet(who,pose,blink,m,side,light,prop)
    angle,dx,dy=0,0,0
    if pose in ("run","walk","retreat","hop"):
        pace=sin(t*(15 if pose=="run" else 9))
        dx=int((1-u)*(-132 if pose=="run" else -68)*side*(-1 if pose=="retreat" else 1))
        dy=-abs(pace)*(19 if pose=="hop" else 10)*(1-u)
        angle=4*pace*(1-u)
    elif pose in ("bow","nod","write","think","sad","look","book","scroll","map"):
        angle=-side*(14 if pose=="bow" else 5)*sin(pi*min(1,t/2.3))
    elif pose in ("shake","tremble","shock","laugh","cry","cta","eureka"):
        dx=4*sin(30*t)*(1-u)
        angle=5*sin(9*t)*(1-u)
        dy=-18*abs(sin(5*t))*(1-u)
    elif pose=="kneel":
        h*=1-.22*u
    elif pose in ("fall","sleep"):
        angle=side*(68*u if pose=="fall" else 13)
    elif pose=="peek":
        dx=-65*(1-u)
    if angle:
        sprite=sprite.rotate(angle,Image.Resampling.BILINEAR)
    h=int(h*(1+.009*sin(t*3)+(.021 if m else 0)))
    sprite=sprite.resize((int(h*5/6),h),Image.Resampling.BILINEAR)
    if pose=="ghost":
        sprite.putalpha(sprite.getchannel("A").point(lambda v:v*.55))
    return sprite,round(dx),round(dy)

