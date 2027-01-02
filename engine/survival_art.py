"""Reusable 16:9 sets and animated inserts. Coordinates are in the 1920×1080 master."""
import math
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFilter

PLACES = {"door", "stairs", "hai", "ferry", "window", "gate", "school", "hall", "forest", "beach"}
INK = "#132239"
PAPER = "#fff3d6"
GOLD = "#ffd166"
BLUE = "#416b88"


@lru_cache(maxsize=24)
def font(size):
    from stickman_animator import _load_animator_font
    return _load_animator_font(size)


def label(draw, xy, text, size=48, color=INK):
    draw.text(xy, text, font=font(size), fill=color, anchor="mm")


def skyline(draw, lit=0, horizon=740):
    draw.rectangle((0, 0, 1920, 1080), "#10243d")
    for i in range(16):
        x = i * 122
        top = 250 + (i*173)%330
        draw.rectangle((x, top, x+112, horizon), "#223b55")
        for j in range(4):
            for y in range(top+24, horizon-20, 44):
                if (j*3+y+i)%5 and i < lit:
                    draw.rectangle((x+12+j*24, y, x+27+j*24, y+21), GOLD)
    draw.rectangle((0, horizon, 1920, 1080), "#19324b")
    for i in range(12):
        y = horizon+20+i*19
        draw.line((150+i*70,y,700+i*70,y), "#395775", 3)


def background(place, dims):
    image = Image.new("RGB", (1920,1080), "#6e91a2")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0,730,1920,1080), "#516579")
    if place == "forest":
        draw.rectangle((0,0,1920,1080),"#52736c")
        for i in range(18):
            x = i*118
            y = 145+(i*77)%230
            draw.rectangle((x,y,x+57,760),"#423b37")
            draw.polygon([(x-160,y+120),(x+20,y-260),(x+210,y+120)],"#234a42")
        draw.rectangle((0,760,1920,1080),"#475d40")
        draw.polygon([(600,1080),(720,840),(980,746),(1140,746),(1040,870),(1400,1080)],"#9b8b6f")
    elif place == "beach":
        draw.rectangle((0,0,1920,440),"#8bc2da")
        draw.rectangle((0,440,1920,750),"#407f91")
        draw.rectangle((0,750,1920,1080),"#d3ad79")
        for i in range(16):
            x,y = (i*135)%1920,500+(i*87)%240
            draw.line((x,y,x+130,y),PAPER,4)
    elif place in ("window", "ferry"):
        skyline(draw)
        if place == "window":
            for x in (0,920,1840):
                draw.rectangle((x,0,x+70,810), INK)
            draw.rectangle((0,805,1920,860), "#9a806d")
        else:
            draw.polygon([(580,650),(1310,650),(1190,790),(700,790)], "#a38a6e")
            draw.rectangle((705,495,1190,650), PAPER)
            draw.rectangle((690,470,1210,500), "#df8565")
            for x in range(735,1160,85):
                draw.rectangle((x,522,x+56,610), BLUE)
    elif place in ("school","gate"):
        draw.rectangle((0,0,1920,510),"#7e90a5")
        for x in (10,360,620,940,1330,1670):
            draw.ellipse((x,-80,x+420,225),"#52647b")
        draw.rectangle((0,310,1920,690),"#ddaa79")
        for x in range(80,1860,185):
            draw.rectangle((x,382,x+128,550),"#213f5c")
            draw.line((x+64,382,x+64,550), PAPER,5)
        draw.rectangle((545,236,1375,366),INK)
        label(draw,(960,302),"TRƯỜNG TIỂU HỌC",56,PAPER)
        if place == "school":
            draw.rectangle((660,558,1260,750),"#875539")
            label(draw,(960,630),"ĐIỂM PHÁT NƯỚC",42,PAPER)
        else:
            for x in range(0,1920,52):
                draw.rectangle((x,525,x+9,760),INK)
    else:
        for x in (105,1495):
            draw.rectangle((x,125,x+345,740),"#35475b")
            draw.rectangle((x+26,148,x+320,730),"#88694e")
            draw.ellipse((x+250,470,x+280,500),GOLD)
        if place == "stairs":
            for i in range(7):
                y = 720-i*82
                draw.rectangle((0,y,900-i*105,y+80),"#3c526c")
                draw.rectangle((0,y,920-i*105,y+16),"#b1c4cd")
            draw.line((0,35,870,660),INK,20)
            draw.rectangle((1450,120,1850,740),"#526579")
            draw.line((1650,120,1650,740),INK,8)
            label(draw,(1650,215),"14",50,PAPER)
        elif place == "hai":
            draw.rectangle((610,580,1320,735),"#88583e")
            radio(draw,960,465)
        elif place == "door":
            draw.rectangle((690,90,1250,760),"#543b30")
            draw.rectangle((730,130,1210,740),"#966e51")
            draw.ellipse((1130,490,1190,550), GOLD)
            draw.rectangle((840,240,1100,370),PAPER)
            label(draw,(970,302),"TẦNG 14",40)
        else:
            draw.rectangle((730,210,1190,690),"#445c70")
            label(draw,(960,415),"SẢNH",55,PAPER)
    return image.resize(dims)


def radio(draw,x,y):
    draw.line((x+95,y-60,x+220,y-245), INK,8)
    draw.rounded_rectangle((x-200,y-110,x+200,y+110),32,"#704934",INK,8)
    draw.ellipse((x-160,y-80,x-5,y+75),INK)
    draw.rectangle((x+20,y-65,x+145,y-20),PAPER)
    draw.ellipse((x+60,y+15,x+120,y+75),GOLD)


def decorate(image,scene):
    draw = ImageDraw.Draw(image)
    place = scene["location_id"]
    if place in ("school","gate","hall") and scene["chapter"] != 1:
        for i in range(14):
            x = i*150
            y = 535+i%3*24
            draw.ellipse((x,y,x+78,y+78), "#3c4e61")
            draw.rounded_rectangle((x-16,y+74,x+92,782),40,"#35495c")
    if place == "living_room":
        if scene["survival_state"]["day"] < 30:
            draw.rectangle((1530,225,1700,330), PAPER)
            label(draw,(1615,278),"19:00",40)
        if scene["scene_mood_light"] == "warm_lit":
            light = Image.new("RGB",image.size,GOLD)
            mask = Image.new("L",image.size)
            ImageDraw.Draw(mask).ellipse((1410,15,2100,720),220)
            image.paste(light,mask=mask.filter(ImageFilter.GaussianBlur(95)))
            draw.polygon([(1630,180),(1790,180),(1840,390),(1580,390)],PAPER)
            draw.line((1710,390,1710,765),INK,12)
    if place == "city_street" and scene["survival_state"]["day"] < 30:
        skyline(draw)
        draw.rectangle((0,740,1920,1080),"#596879")
        draw.line((0,860,1920,860),PAPER,8)


def insert(image,scene):
    from survival import draw_detail
    kind = scene["detail"]
    if kind in ("phone","water","signal"):
        return draw_detail(image,scene)
    if kind in ("blackout","city","river"):
        skyline(ImageDraw.Draw(image),16 if kind=="city" else 0)
        return image
    image = Image.blend(image,Image.new("RGB",image.size,INK),.55)
    draw = ImageDraw.Draw(image)
    if kind == "letter":
        return image
    if kind in ("map","notebook","note"):
        draw.rounded_rectangle((330,145,1590,895),36,PAPER,INK,8)
    if kind == "notebook":
        draw.line((960,160,960,888),"#cbbfa5",10)
        for y in range(360,850,85):
            draw.line((390,y,1530,y),"#cbd5d4",3)
    elif kind == "map":
        for x in (595,945,1300):
            draw.line((x,270,x,770),"#aab4b5",35)
        for y in (360,680):
            draw.line((460,y,1450,y),"#aab4b5",35)
        label(draw,(550,785),"Chung cư · Tầng 14",35)
        label(draw,(1310,235),"Trường Tiểu Học",38)
        label(draw,(1310,284),"Điểm phát nước",32)
        label(draw,(940,490),"Hẻm bị chặn",35,"#bc3145")
    elif kind == "call":
        draw.rounded_rectangle((680,110,1240,885),75,INK,PAPER,8)
        label(draw,(960,330),"Mai",60,PAPER)
        label(draw,(960,515),"Không có dịch vụ",45,"#ff9c86")
        draw.ellipse((900,665,1020,785),"#e63946")
    elif kind == "radio":
        radio(draw,960,510)
    elif kind == "tap":
        draw.line((700,620,700,365,1100,365,1100,460),"#b2d0df",75)
        draw.ellipse((490,715,1430,885),"#9baeb8",INK,12)
    elif kind == "clock":
        draw.ellipse((650,190,1270,810),PAPER,INK,15)
        for i in range(12):
            angle = i*math.pi/6
            label(draw,(960+250*math.sin(angle),500-250*math.cos(angle)),str(i or 12),42)
        draw.line((960,500,835,403),INK,16)
    elif kind == "fan":
        draw.line((960,0,960,480),"#9ca9ad",38)
    elif kind == "power":
        draw.rectangle((740,210,1180,785),PAPER,INK,12)
        draw.rectangle((840,295,1080,699),"#c3b99e",INK,8)
    elif kind == "cta":
        draw.rounded_rectangle((235,155,1685,863),48,INK,GOLD,6)
        for i, line in enumerate(("Nếu thành phố mất điện 30 ngày,", "bạn chỉ còn 10% pin để gửi một tin nhắn.", "Bạn sẽ nhắn cho ai và nhắn điều gì?", "Bình luận bên dưới nhé!")):
            label(draw,(960,300+i*135),line,57,GOLD if i==3 else PAPER)
    elif kind == "calendar":
        draw.rounded_rectangle((560,200,1360,845),28,PAPER)
        label(draw,(960,330),"THÁNG MẤT ĐIỆN",48)
        label(draw,(960,575),str(scene["survival_state"]["day"]),205)
    else:
        import textwrap
        for i,row in enumerate(textwrap.wrap(scene["narration"],41)):
            label(draw,(960,330+i*75),row,48)
    return image

