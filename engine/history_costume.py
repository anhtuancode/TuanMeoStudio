"""Deterministic paper-doll variants. Costumes are illustrations, not period evidence."""
from PIL import ImageDraw
from functools import lru_cache
import re

PALETTE=("#274e4b","#974235","#66577c","#c28837","#465981",
         "#7a8a60","#3d7790","#af605c","#60433b","#915746",
         "#594962","#a38361","#44654a","#815c79","#92622e",
         "#416579","#74424b","#546951","#9c7537","#694e3d")
CUTS=("scholar","bun","old","guard","king")


@lru_cache(200)
def costume(code):
    # Display_Name:robe:head, 1-based numbers are stable across episodes.
    match=re.fullmatch(r"([\w-]{1,20}):([1-9]|1[0-9]|20):([1-9]|1[0-9]|2[0-5])",code)
    if not match:
        return None
    name,body,head=match.groups()
    return name.replace("_"," "),PALETTE[int(body)-1],CUTS[(int(head)-1)//5]


def trim(im,who):
    d=ImageDraw.Draw(im)
    _,body,head=who.split(":")
    b,h=(int(body)-1)//5,(int(head)-1)%5
    gold,ink,cream="#d4a359","#2c221e","#faf3e0"
    if b==1:
        for x in range(124,242,21):
            d.polygon([(x,351),(x+7,361),(x,371),(x-7,361)],gold)
    elif b==2:
        d.arc((99,298,250,370),16,164,cream,4)
        d.arc((99,287,250,359),16,164,gold,3)
    elif b==3:
        d.polygon([(146,344),(203,344),(192,389),(157,389)],ink)
        d.line((175,345,175,388),gold,4)
    if h==1:
        d.line((61,89,285,51),gold,7)
        d.ellipse((265,40,287,63),cream,ink,3)
    elif h==2:
        d.rounded_rectangle((58,73,291,99),13,"#752e27",ink,4)
        d.polygon([(175,66),(192,84),(175,102),(158,84)],gold)
    elif h==3:
        d.line((29,76,321,76),ink,18)
        d.line((39,76,311,76),gold,3)
    elif h==4:
        d.polygon([(43,102),(167,16),(298,102)],"#d4ae66",ink)
        for x in range(59,298,26):
            d.line((167,21,x,101),"#996e46",2)
        d.line((35,103,306,103),ink,6)

