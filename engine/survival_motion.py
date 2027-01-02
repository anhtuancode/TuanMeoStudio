"""Animate props at 10 Hz, with the master encoded at 30 fps."""
import math
import subprocess
from PIL import Image, ImageDraw
from survival_art import INK, GOLD, PAPER, label, skyline


def anchor(scene, words, seconds):
    marks = {"blackout":"tắt", "knock":"cốc", "power":"tách", "reply":"gõ",
             "message":"rung", "letter":"nhớ", "tap":"giọt"}
    token = marks.get(scene.get("event"))
    for word in words:
        if token and token in word["text"].lower():
            return min(seconds-.2, max(0,word["startSec"]))
    return 0.0


def paint(frame, scene, t, seconds, cue):
    draw = ImageDraw.Draw(frame)
    kind = scene["detail"]
    u = min(1,t/seconds)
    if kind in ("blackout","city"):
        skyline(draw, 16 if t<cue else 0 if kind=="blackout" else int(16*min(1,u*2)))
        if kind=="city":
            draw.rectangle((925,470,958,740),INK)
            draw.ellipse((907,422,976,491),GOLD if t%3<1.5 and t%.5<.24 else INK)
        if kind=="blackout" and t<cue:
            draw.rectangle((0,0,1920,1080),"#e3b681")
            draw.rectangle((410,60,1510,790),INK)
            draw.rectangle((425,80,1495,770),"#335478")
            for x in range(450,1450,72):
                for y in range(290+x%170,720,63):
                    draw.rectangle((x,y,x+40,y+30),GOLD)
            draw.rectangle((935,80,980,790),INK)
            draw.rounded_rectangle((130,756,900,1010),75,"#925335")
            draw.polygon([(1640,180),(1780,180),(1850,390),(1570,390)],PAPER)
            draw.line((1710,390,1710,940),INK,14)
        if kind=="blackout" and t>=cue:
            for i in range(int(240*min(1,(t-cue)/2))):
                x,y = (i*593)%1920, 734+(i*287)%220
                draw.ellipse((x,y,x+7,y+7),PAPER)
            if t<cue+.65:
                label(draw,(960,450),"BỤP!",125,GOLD)
    elif kind=="notebook":
        for col, lines in enumerate((("ĐẾM ĐƯỢC","12 chai nước","1 túi gạo",f"Pin {scene['survival_state']['battery']}%"),
                                     ("CHƯA BIẾT","?","Bao giờ có điện?","Mẹ có an toàn không?"))):
            for i,text in enumerate(lines):
                progress = min(1,max(0,(u-.18*i-.07*col)*9))
                if progress:
                    x,y = 650+620*col,282+145*i
                    color = ("#267054" if not col else "#ad4533") if not i else INK
                    label(draw,(x-int((1-progress)*95),y),text,48 if not i else 42,color)
                    if not i:
                        draw.line((x-185,y+48,x-185+370*progress,y+48),color,5)
    elif kind=="map":
        if u>.18:
            for a,b in ((-1,1),(1,-1)):
                draw.line((945-60,552+a*60,945+60,552+b*60),"#e63946",25)
        points = [(595,680),(595,360),(945,360),(1300,360)]
        for i,(p,q) in enumerate(zip(points,points[1:])):
            for j in range(0,100,8):
                if (i+j/100)/3 < u:
                    draw.line(tuple(a+(b-a)*f for f in (j/100,(j+4)/100) for a,b in zip(p,q)),"#12705d",15)
        draw.rectangle((525,568,570,663),INK)
        draw.line((1300,350,1300,295),INK,8)
        draw.polygon([(1300,294),(1380,310),(1300,325)],"#e63946")
    elif kind=="letter":
        y = int(1040-495*min(1,u*5))
        draw.rectangle((480,y,1440,y+370),"#bd8d58")
        top = y+int(185-360*min(1,max(0,u*6-1)))
        draw.polygon([(480,y),(1440,y),(960,top)],"#d4a975")
        if u>.3:
            y2 = y+100-int(370*min(1,(u-.3)*5))
            draw.rectangle((525,y2,1395,y2+480),"#fffaf1")
            text = "Nhớ ăn cơm đúng giờ. Mẹ khỏe."
            label(draw,(960,y2+155),text[:int(len(text)*min(1,(u-.3)*2.3))],43)
        draw.polygon([(480,y),(960,y+230),(1440,y),(1440,y+370),(480,y+370)],"#d8ac74")
        if .63<u<.75:
            y = 120+int((u-.63)*2500)
            draw.ellipse((1227,y,1253,y+32),"#89c7e5")
        if u>.75:
            r = (u-.75)*220
            draw.ellipse((1240-r,430-r,1240+r,430+r),outline="#9ccadd",width=4)
    elif kind=="signal":
        if t%3>=1.5 or t%.5>=.24:
            draw.ellipse((920,285,1000,365),"#132740")
    elif kind=="fan":
        for i in range(3):
            angle = i*math.tau/3 + t*t*.5
            draw.line((960,480,960+410*math.cos(angle),480+225*math.sin(angle)),PAPER,65)
        draw.ellipse((904,424,1016,536),INK)
    elif kind=="power":
        if t>=cue+.7:
            draw.rectangle((0,0,1920,1080),"#fff3d6")
            draw.rectangle((0,760,1920,1080),"#e4bc85")
            draw.rectangle((120,170,870,615),"#476a8e",INK,18)
            for x in range(160,830,68):
                for y in range(300+x%95,565,56):
                    draw.rectangle((x,y,x+38,y+25),GOLD)
            draw.rounded_rectangle((620,520,1440,900),55,"#ad663e")
            draw.rounded_rectangle((648,650,1412,825),38,"#dd9362")
            draw.line((1700,355,1700,855),INK,18)
            draw.polygon([(1600,175),(1800,175),(1850,370),(1550,370)],GOLD)
            return
        if t<cue:
            draw.rectangle((0,0,1920,1080),"#172c44")
            draw.rectangle((840,295,1080,699),"#617385",INK,8)
        draw.rectangle((845,315 if t<cue else 495,1075,490 if t<cue else 680),PAPER,INK,5)
        if cue<=t<cue+.65:
            label(draw,(1330,495),"TÁCH!",98,GOLD)
    elif kind=="tap":
        y = 470+(t%1.1)**2*285
        if "hứng nước" in scene["narration"].lower():
            draw.rounded_rectangle((580,701,1340,888),54,"#426a84",PAPER,10)
            draw.ellipse((610,685,1310,781),"#91cee8")
            draw.ellipse((1030-t%1*65,720,1170+t%1*65,762),outline=PAPER,width=4)
        if y<770:
            draw.ellipse((1080,y,1120,y+52),"#95daff")
        if cue<=t<cue+.7:
            label(draw,(1350,440),"ỤC… ỤC…",68,PAPER)
    elif kind=="clock":
        draw.line((960,500,960+230*math.sin(t),500-230*math.cos(t)), "#dc5240",8)
    elif kind=="radio":
        draw.ellipse((999,449,1021,471),GOLD if t%.7<.3 else INK)
    elif kind=="phone" and t<cue:
        draw.rounded_rectangle((730,300,1190,465),30,PAPER)
    elif kind=="call":
        draw.arc((841,601,1079,847),0,360,GOLD,round(5+6*math.sin(t*6)))
    elif kind=="water":
        x = 480+int(u*6)%6*165
        draw.rounded_rectangle((x-8,165,x+121,467),40,outline=GOLD,width=7)
    elif kind=="cta":
        draw.line((430,815,430+1060*u,815),GOLD,6)
    else:
        draw.line((530,830,530+860*u,830),GOLD,6)


def render_scene(ffmpeg, path, output, project, scene, words, voice, frames, fps):
    from stickman_compositor import resolve_scene_characters, render_stickman_rgba
    from stickman_animator import _speech_levels
    from render_short import media_signature
    from phase2_common import digest, atomic_json, safe_replace_file
    import json
    import shutil
    art = path.with_name(path.stem+"_bg.png")
    actors = resolve_scene_characters(project,scene)
    if scene.get("event")=="father":
        actors[0]["position"] = "left"
        actors.append({"id":"father","position":"right","outfit_color":"#678cb2","pose":"shrug",
                       "expression":"confused","facing":"left","scale":1.04,"is_speaking":False})
    key = digest([media_signature(art), actors, scene.get("detail"),scene.get("event"),
                  scene.get("action"),scene.get("motion"),scene.get("shot_type"),scene["survival_hud"],
                  words,media_signature(voice) if voice else None,frames,fps,
                  "city-v2" if scene.get("detail")=="city" else
                  "stride-v1" if scene.get("action") in ("walk","run") else
                  "motion-3" if scene.get("event") in ("blackout","stairs","warning") else "motion-1"])
    cache = path.parent.parent / ".build_tmp" / "survival" / "clips"
    cache.mkdir(parents=True,exist_ok=True)
    movie = cache / f"{key}.mp4"
    meta = movie.with_suffix(".json")
    if movie.exists() and meta.exists() and media_signature(movie) == json.loads(meta.read_text("utf8"))["sha256"]:
        shutil.copyfile(movie,output)
        return
    tmp = movie.with_suffix(".tmp.mp4")
    levels = _speech_levels(ffmpeg,voice,frames,fps,words,0)
    sprites = []
    for actor in actors:
        close = scene["shot_type"]=="close_reaction" and actor["is_speaking"]
        size = int((480 if close else 245 if scene["shot_type"]=="wide_world" else 305)*actor["scale"])
        steps = (0,1,-1) if scene.get("action") in ("walk","run") and actor["id"]=="host" else (0,)
        sprites.append([render_stickman_rgba({**actor,"_stride":stride},target_height=size,supersample=2,
                         blink=blink,talk_open=talk) for stride in steps
                         for blink,talk in ((False,False),(True,False),(False,True))])
    render_frames(ffmpeg,art,tmp,scene,words,frames,fps,actors,sprites,levels)
    safe_replace_file(tmp,movie)
    atomic_json(meta,{"sha256":media_signature(movie)})
    shutil.copyfile(movie,output)


def acting(frame,scene,actors,sprites,levels,t,seconds,cue):
    u = t/seconds
    action = scene.get("action")
    draw = ImageDraw.Draw(frame)
    for index,actor in enumerate(actors):
        speaking = actor["is_speaking"]
        expression = 1 if (t+index*.8)%2.7<.14 else 2 if speaking and levels[min(len(levels)-1,round(t*30))]>.24 else 0
        stride = (0,1,0,2)[int(t*(9 if action=="run" else 6))%4] if len(sprites[index])>3 else 0
        sprite = sprites[index][stride*3+expression]
        x = {"left":290,"right":680}.get(actor["position"],480)
        y = 422
        if scene["shot_type"]=="close_reaction":
            if speaking:
                x,y = 650,495
            else:
                x = 204
        walking = action in ("walk","run") and index==0
        if walking:
            x += int((u-.5)*min(390, max(100,2*x-180)))
            y -= int(9*abs(math.sin(t*9)))
        if action=="rest":
            x,y = (253,365) if actor["id"]=="mai" else (669,422)
        if actor["pose"]=="sitting" and scene["location_id"]=="living_room":
            y = 403
        if scene.get("event")=="reply" and actor["id"]=="host":
            x = 220
        if action=="knock" and actor["id"]==("mai" if scene.get("event")=="reply" else "host"):
            x = 565 if actor["id"]=="mai" else 392
            if 0<=t-cue<1.5:
                x += int(15*math.sin((t-cue)*math.tau*2))
                label(draw,(480,100),"CỐC! "*(1+int((t-cue)/.5)),34,GOLD)
            elif scene.get("event")=="reply" and 2.15<=t-cue<3.65:
                label(draw,(480,100),"CỐC! "*(1+int((t-cue-2.15)/.5)),30,PAPER)
        if action=="write":
            y += round(3*math.sin(6*t))
        top = round(y-sprite.height*.94+2*math.sin(t*3+index))
        left = round(x-sprite.width/2)
        if actor["pose"]!="sitting":
            draw.ellipse((x-43,y-4,x+43,y+4),"#29394a")
        frame.paste(sprite,(left,top),sprite)
        if actor["expression"]=="teary":
            xx,yy = x-19,top+sprite.height*(.36+.17*(t%1))
            draw.ellipse((xx,yy,xx+6,yy+10),"#84daff")
    return frame


def render_frames(ffmpeg, path, output, scene, words, frames, fps, actors, sprites, levels):
    from camera_motion import nvenc_available
    from stickman_animator import draw_survival_hud
    with Image.open(path) as source:
        base = source.convert("RGB")
    if actors:
        base = base.resize((960,540),Image.Resampling.LANCZOS)
    hud = draw_survival_hud(Image.new("RGBA",base.size),scene["survival_hud"],*base.size)
    seconds = frames/fps
    cue = anchor(scene, words, seconds)
    encoder = ["-c:v","h264_nvenc","-preset","p4","-cq","18"] if nvenc_available(ffmpeg) else [
        "-c:v","libx264","-preset","veryfast","-crf","18"]
    command = [ffmpeg,"-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s","960x540",
               "-r","10","-i","pipe:0","-vf",f"scale=1920:1080,fps={fps}","-frames:v",str(frames),
               *encoder,"-pix_fmt","yuv420p","-an",str(output)]
    with subprocess.Popen(command,stdin=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
        try:
            for i in range(math.ceil(seconds*10)):
                t = i/10
                frame = base.copy()
                if actors:
                    acting(frame,scene,actors,sprites,levels,t,seconds,cue)
                    if scene["motion"] in ("slow_zoom_in","zoom_out"):
                        zoom = int(19*(t/seconds if scene["motion"]=="slow_zoom_in" else 1-t/seconds))
                        frame = frame.crop((zoom,zoom//2,960-zoom,540-zoom//2)).resize((960,540))
                else:
                    paint(frame,scene,t,seconds,cue)
                if scene.get("detail") in ("letter","phone","note","river"):
                    zoom = int(72*t/seconds)
                    frame = frame.crop((zoom,zoom//2,1920-zoom,1080-zoom//2))
                if scene.get("detail") != "cta":
                    frame.paste(hud,(0,0),hud)
                if frame.size != (960,540):
                    frame = frame.resize((960,540),Image.Resampling.BILINEAR)
                proc.stdin.write(frame.tobytes())
        except BrokenPipeError:
            # FFmpeg can close its input as soon as the last requested frame is encoded.
            pass
        finally:
            try:
                proc.stdin.close()
            except BrokenPipeError:
                pass
        error = proc.stderr.read()
        if proc.wait():
            raise RuntimeError(error.decode(errors="replace"))
    from render_short import find_binary
    actual = subprocess.check_output([find_binary("ffprobe"),"-v","error","-select_streams","v:0",
                                      "-show_entries","stream=nb_frames","-of","csv=p=0",str(output)])
    if int(actual) != frames:
        raise RuntimeError(f"{scene['id']}: FFmpeg xuất {int(actual)}/{frames} khung hình.")

