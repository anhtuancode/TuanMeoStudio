"""Flat 2D staging. Coordinates are ratios of the final frame after cover crop."""
import math

from PIL import Image, ImageDraw


def anchor(scene, name, width, height):
    point = scene.get("anchors", {}).get(name)
    return (round(point[0] * width), round(point[1] * height)) if point else None


def layers(bg, scene, seconds):
    width, height = bg.size
    back = bg.copy()
    front = Image.new("RGBA", bg.size)
    if scene.get("vehicle"):
        back, front, _ = vehicle(bg, scene, seconds)

    def box(key):
        return tuple(round(v * size) for v, size in zip(scene[key], (width,height,width,height)))

    if scene.get("window"):
        left, top, right, bottom = box("window")
        w, h = right - left, bottom - top
        if w > 0 and h > 0:
            sky = Image.new("RGB", (w,h), "#a8d8eb")
            draw = ImageDraw.Draw(sky)
            for scale, color, speed in [(0.4,"#739c9e",.15),(.68,"#48736e",.42)]:
                step = max(4, round(w * scale))
                shift = round(seconds * w * speed) % step
                for x in range(-step-shift, w+step, step):
                    draw.polygon([(x,h),(x+step//2,round(h*scale)),(x+step,h)],color)
            back.paste(sky, (left,top))
    table = anchor(scene, "table", width, height)
    if table:
        x, y = table
        scale = min(width, height)
        draw = ImageDraw.Draw(front)
        size = round(scale*.16)
        draw.rectangle((x-size,y,x+size,y+scale*.04), "#9a5630", "#452d2b", 2)
        draw.rectangle((x-scale*.025,y+scale*.04,x+scale*.025,y+scale*.22), "#52312b")
        cup = anchor(scene, "cup", width, height)
        tracks = scene.get("action_tracks", [])
        if cup and not any(cup_in_hand(tracks, t["actor"], seconds) for t in tracks):
            cx, cy = cup
            r = round(scale*.035)
            prop = table_prop(tracks, seconds) if tracks else scene.get("_table_prop", "coffee")
            if prop == "phone":
                draw.rounded_rectangle((cx-r,cy-3*r,cx+r,cy), 4, "#67c4ec", "#25313c", 3)
            else:
                draw.ellipse((cx,cy-2*r,cx+2*r,cy-r), "white", "#25313c", 2)
                draw.rounded_rectangle((cx-r,cy-2*r,cx+r,cy), 3, "white", "#25313c", 2)
                draw.ellipse((cx-r,cy-2*r,cx+r,cy-r*1.5), "#763d26", "#25313c", 1)
    if scene.get("mask"):
        rect = box("mask")
        front.paste(back.crop(rect), rect)
    return back, front


def position_actor(scene, spec, placement, width, height):
    key = "seat" if spec.get("pose") == "sitting" else "floor"
    point = anchor(scene, key, width, height)
    if not point:
        return placement.x, placement.foot_y
    x, y = point
    if key == "seat":
        x += round(placement.height * .054 * (-1 if spec.get("facing") == "left" else 1))
        y += round(placement.height * .1855)
    return x, y


from actions_2d import ACTIONS_60, ACTION_SPECS, PROPS_18, action_pose_offsets, draw_readable_prop

ACTIONS = set(ACTIONS_60) | {"idle", "walk", "run", "jump", "sit_down", "stand_up", "drink", "use_phone", "grab",
                             "release", "point", "shock", "stop", "check_watch", "shrug"}


TRACK_PROPS = PROPS_18

def validate_tracks(tracks):
    if not isinstance(tracks, list):
        raise ValueError("Cần danh sách hành động.")
    ends = {}
    for track in tracks:
        if not isinstance(track, dict) or not isinstance(track.get("actor"), str) or not track["actor"]:
            raise ValueError("Chọn nhân vật.")
        actor = track["actor"]
        start, end = track.get("start"), track.get("end")
        if type(start) not in (float,int) or type(end) not in (float,int) or not 0 <= start < end <= 3600:
            raise ValueError("Mốc hành động không hợp lệ.")
        if start < ends.get(actor,0):
            raise ValueError("Hai hành động trùng thời gian trên một nhân vật.")
        if track.get("action") not in ACTIONS:
            raise ValueError("Hành động chưa hỗ trợ.")
        if "prop" in track and (track["action"] != "grab" or track["prop"] not in TRACK_PROPS):
            raise ValueError("Chọn đạo cụ hợp lệ cho động tác cầm.")
        ends[actor] = end


def action_state(tracks, actor, seconds, seated=False):
    state = {"action":"idle", "progress":0., "seated":seated, "distance":0., "held":False}
    for track in tracks:
        if track["actor"] != actor or seconds < track["start"]:
            continue
        duration = track["end"] - track["start"]
        u = min(1., (seconds-track["start"])/duration)
        action = track["action"]
        if action in {"walk","run","sprint","flee","slide_in"}:
            speed_ratio = ACTION_SPECS.get(action, ACTION_SPECS["walk"]).stride_speed or .28
            state["distance"] += u * duration * speed_ratio
        if action in {"step_back"}:
            state["distance"] -= u * duration * 0.16
        if action in {"sit_down","stand_up","sit_in_car","exit_car"}:
            state["seated"] = action in {"sit_down","sit_in_car"}
        if action in {"grab","release"}:
            state["held"] = action == "grab"
            if action == "grab":
                state["prop"] = track.get("prop", "coffee")
            elif u >= 1:
                state.pop("prop", None)
        if u < 1:
            state.update(action=action, progress=u, elapsed=seconds-track["start"])
            break
    return state


def cup_in_hand(tracks, actor, seconds):
    state = action_state(tracks, actor, seconds)
    action = state["action"]
    if action == "grab":
        return state["progress"] >= .33
    if action == "release":
        return state["progress"] < .67
    return state["held"] or action == "drink"


def table_prop(tracks, seconds):
    grabs = [t for t in tracks if t["action"] == "grab"]
    last = next((t for t in reversed(grabs) if t["start"] <= seconds), grabs[0] if grabs else {})
    return last.get("prop", "coffee")


def shot_action_signature(tracks, start, end, show_table_prop=False):
    """Include prior poses and held props only while they affect this shot."""
    actors = sorted({t["actor"] for t in tracks})
    initial = {actor: action_state(tracks, actor, start) for actor in actors}
    if show_table_prop:
        initial["table_prop"] = table_prop(tracks, start)
    return initial, [t for t in tracks if t["start"] < end and t["end"] > start]


def elbow(shoulder, hand, length, *, center_x=None, outward=0.0, down_weight=1.4, out_weight=0.75):
    dx, dy = hand[0]-shoulder[0], hand[1]-shoulder[1]
    distance = math.hypot(dx,dy)
    if distance < 1e-6:
        return shoulder[0]+(outward or 1.0)*length*0.45, shoulder[1]+length*0.85
    rise = math.sqrt(max(0.,length**2-distance**2/4))
    mx, my = shoulder[0]+dx/2, shoulder[1]+dy/2
    ox, oy = -dy*rise/distance, dx*rise/distance
    e_pos = (mx+ox, my+oy)
    e_neg = (mx-ox, my-oy)
    if center_x is None or outward == 0.0:
        return e_pos
    score_pos = e_pos[1]*down_weight + (e_pos[0]-center_x)*outward*out_weight
    score_neg = e_neg[1]*down_weight + (e_neg[0]-center_x)*outward*out_weight
    return e_pos if score_pos >= score_neg else e_neg


def _detect_sleeve_color(sprite: Image.Image, actor: dict) -> str:
    """Resolve long-sleeve hex/rgb color matching the rigged torso sprite."""
    explicit = actor.get("sleeve_color") or actor.get("outfit_color")
    if explicit:
        return str(explicit)
    arch = actor.get("character_archetype")
    if arch:
        try:
            from stickman_archetypes import resolve_archetype
            spec = resolve_archetype(str(arch))
            if spec.outfit_type == "vest":
                return "#f8fafc"
            return spec.outfit_color
        except Exception:
            pass
    # Sample center chest pixel of sprite as safe visual match
    px = sprite.getpixel((sprite.width // 2, min(sprite.height - 1, int(sprite.height * 0.64))))
    if isinstance(px, tuple) and len(px) >= 4 and px[3] > 180:
        return f"#{px[0]:02x}{px[1]:02x}{px[2]:02x}"
    return "#f97316"


def _darken_hex(color: str, factor: float = 0.82) -> str:
    s = color.lstrip("#")
    if len(s) == 6:
        try:
            r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
            return f"#{int(r * factor):02x}{int(g * factor):02x}{int(b * factor):02x}"
        except ValueError:
            pass
    return color


def rig_frame(frame, sprite, actor, scene, seconds):
    """Draw sleeved limbs, line-of-action lean, motion cues & 18 cel-shaded props around a rig sprite."""
    width, height = frame.size
    h = sprite.height
    state = action_state(scene["action_tracks"], actor["id"], seconds, actor["pose"] == "sitting")
    action, u = state["action"], state["progress"]
    sign = -1 if actor["facing"] == "left" else 1
    x = width/2 + actor["world_x"] + sign*state["distance"]*width
    floor = height/2 + actor["world_y"]
    if any(t["actor"] == actor["id"] and t["action"] == "jump" for t in scene["action_tracks"]):
        fit = min(1., floor / (1.10*h))
        if fit < 1:
            sprite = sprite.resize((round(sprite.width*fit),round(h*fit)),Image.Resampling.LANCZOS)
            h = sprite.height
    seat = anchor(scene,"seat",width,height)
    car = scene.get("vehicle")
    driver = car and actor["id"] == car.get("driver", "host")
    entry = 1.0
    if driver:
        seat = vehicle_seat(scene, width, height, seconds)
        if "door" in car:
            entry = min(1., max(0., (seconds - car["door"] + .35) / .75))
        state["seated"] = True
    if seat and (state["seated"] or action == "stand_up"):
        x = seat[0]
        floor = seat[1] + h*.185
        if driver:
            x -= h*.62*(1-entry)
            floor += h*.33*(1-entry)
    x = max(h*.3, min(width-h*.3, x))
    sit = entry if driver else float(state["seated"])
    if action == "sit_down":
        sit = u
    elif action == "stand_up":
        sit = 1-u
    pace = 0.
    if action in {"walk","run","sprint","flee"}:
        speed_ratio = abs(ACTION_SPECS.get(action, ACTION_SPECS["walk"]).stride_speed) or .28
        speed = speed_ratio * width
        pace = state["elapsed"] * speed / (.54*h)
    lift = min(h*.28, max(0, floor-h*.82)) * 4*u*(1-u) if action == "jump" else 0
    pose_off = action_pose_offsets(action, u, seconds)
    lean_deg = float(pose_off.get("lean_deg") or 0.0)
    motion_cue = str(pose_off.get("motion_cue") or "none")
    hip = floor - h*(.245 - .06*sit) - lift + h * float(pose_off["bob"])
    if seat and action == "sit_down":
        hip = floor - h*.245 + h*.06*u
    draw = ImageDraw.Draw(frame)
    ink = "#101b2c"
    if action == "jump":
        # Ground shadow shrinks realistically as character climbs higher into the air
        sh_scale = max(0.42, 1.0 - lift / max(1.0, h * 0.30))
        draw.ellipse((x - h * 0.16 * sh_scale, floor - h * 0.014 * sh_scale,
                      x + h * 0.16 * sh_scale, floor + h * 0.014 * sh_scale), "#475569")
    top = hip - h*.697
    if action in {"walk","run","sprint","flee"}:
        top -= h*.014*abs(math.sin(pace*math.tau))
    stroke = max(2,round(h*.018))
    sleeve_col = _detect_sleeve_color(sprite, actor)
    sleeve_shade = _darken_hex(sleeve_col, 0.80)
    sleeve_outer = max(stroke + 4, int(round(stroke * 2.05)))
    sleeve_inner = max(stroke, int(round(sleeve_outer - stroke * 0.95)))

    # Motion cues behind character (Module 4)
    if motion_cue == "speed_lines":
        for dy_f, len_f in ((0.30, 0.24), (0.46, 0.30), (0.62, 0.22)):
            ly = top + h * dy_f
            x0 = x - sign * h * (0.24 + (0.04 if int(seconds * 12) % 2 else 0.0))
            x1 = x0 - sign * h * len_f
            draw.line((x0, ly, x1, ly), fill="#cbd5e1", width=max(2, stroke // 2))
    elif motion_cue == "gloom_lines":
        for ox in (-0.12, 0.0, 0.12):
            gx = x + ox * h
            draw.line((gx, top + h * 0.04, gx, top + h * 0.22), fill="#64748b", width=max(2, stroke // 2 + 1))

    def limb(points):
        draw.line(points,fill=ink,width=stroke,joint="curve")
        for px,py in points:
            draw.ellipse((px-stroke/2,py-stroke/2,px+stroke/2,py+stroke/2),ink)

    def sleeved_arm(points):
        draw.line(points, fill=ink, width=sleeve_outer, joint="curve")
        for px, py in points:
            draw.ellipse((px - sleeve_outer / 2, py - sleeve_outer / 2, px + sleeve_outer / 2, py + sleeve_outer / 2), ink)
        draw.line(points, fill=sleeve_col, width=sleeve_inner, joint="curve")
        for px, py in points:
            draw.ellipse((px - sleeve_inner / 2, py - sleeve_inner / 2, px + sleeve_inner / 2, py + sleeve_inner / 2), sleeve_col)
        # Subtle underside cel-shadow & wrist cuff
        sh_pts = [(p[0], p[1] + sleeve_inner * 0.16) for p in points]
        draw.line(sh_pts, fill=sleeve_shade, width=max(2, int(sleeve_inner * 0.34)), joint="curve")
        ex, ey = points[-2]
        hx_p, hy_p = points[-1]
        seg = math.hypot(hx_p - ex, hy_p - ey)
        if seg > 1e-3:
            ux, uy = (hx_p - ex) / seg, (hy_p - ey) / seg
            nx, ny = -uy, ux
            cb = min(seg * 0.26, sleeve_inner * 0.44)
            cx0, cy0 = hx_p - ux * cb, hy_p - uy * cb
            cx1, cy1 = hx_p - ux * cb * 0.32, hy_p - uy * cb * 0.32
            hw = sleeve_inner * 0.52
            draw.polygon([
                (cx0 + nx * hw, cy0 + ny * hw), (cx1 + nx * hw, cy1 + ny * hw),
                (cx1 - nx * hw, cy1 - ny * hw), (cx0 - nx * hw, cy0 - ny * hw),
            ], fill=sleeve_shade, outline=ink, width=max(1, stroke // 2))

    # Legs (with tucked knees while airborne during jump & wider stride on sprint/run)
    stride_boost = 1.28 if action in {"run", "sprint", "flee"} else 1.0
    knee_tuck = (lift / max(1.0, h * 0.28)) * 0.12 if action == "jump" else 0.0
    for side in (-1,1):
        phase = (pace+(side+1)/4) % 1
        stride = .0
        step = .0
        if pace:
            stride = ((.5-2*phase) if phase < .5 else (-.5+2*(phase-.5))) * stride_boost
            step = max(0,-math.sin(phase*math.tau))
        foot_x = x + sign*h*(.10*side + .18*sit + .27*stride)
        foot_y = floor-lift-h*(.09*step + knee_tuck * 0.45)
        knee_x = x + sign*h*(.08*side + .16*sit + .12*stride + knee_tuck * side * 0.45)
        knee_y = hip+(foot_y-hip)*(.5-.4*sit - knee_tuck)
        limb([(x+side*h*.04,hip),(knee_x,knee_y),(foot_x,foot_y)])
        draw.ellipse((foot_x-h*.028,foot_y-h*.012,foot_x+h*.04,foot_y+h*.015),ink)

    # Paste torso/head sprite with Line of Action lean angle
    if abs(lean_deg) > 0.5:
        rot_sp = sprite.rotate(-sign * lean_deg, resample=Image.Resampling.BICUBIC, expand=True)
        dx_lean = sign * math.sin(math.radians(lean_deg)) * h * 0.09
        frame.paste(rot_sp, (round(x + dx_lean - rot_sp.width / 2), round(top - (rot_sp.height - h) * 0.45)), rot_sp)
    else:
        frame.paste(sprite,(round(x-sprite.width/2),round(top)),sprite)

    # Draw sleeved arms + wrist cuffs + readable props
    seg_len = h * 0.145
    hand_r = max(stroke * 1.15, sleeve_inner * 0.56)
    for side in (-1,1):
        shoulder = (x+sign*side*.072*h,top+.545*h)
        off_pt = pose_off["right"] if side == 1 else pose_off["left"]
        hand = (x+sign*off_pt[0]*h, top+off_pt[1]*h)
        if pace:
            hand = (hand[0]+sign*side*h*.1*math.cos(pace*math.tau),hand[1])
        if action in {"grab","release"} and side == 1 and anchor(scene,"cup",width,height):
            cup_x, cup_y = anchor(scene,"cup",width,height)
            target = (cup_x+sign*h*.055, cup_y-h*.055)
            amount = min(1., u*3, (1-u)*3)
            hand = tuple(a+(b-a)*amount for a,b in zip(hand,target))
        if scene.get("transfer") and side == 1 and actor["id"] in (scene["transfer"]["from"],scene["transfer"]["to"]):
            weight = max(0., 1-abs(seconds-scene["transfer"]["time"])/.45)
            hand = (hand[0]+(width*.5-hand[0])*weight, hand[1]+(height*.51-hand[1])*weight)
        if driver:
            wheel = anchor(scene,"wheel",width,height) or (seat[0]+min(width,height)*.115,seat[1]-min(width,height)*.062)
            grip = (wheel[0]+side*min(width,height)*.04,wheel[1])
            hand = tuple(a+(b-a)*entry for a,b in zip(hand,grip))
        # Clamp reach slightly below 2*seg_len and adapt bend depth so hanging arms curve softly (no spiky akimbo triangles)
        dx_h, dy_h = hand[0] - shoulder[0], hand[1] - shoulder[1]
        d_h = math.hypot(dx_h, dy_h)
        max_reach = seg_len * 1.90
        if d_h > max_reach > 1e-6:
            hand = (shoulder[0] + dx_h * max_reach / d_h, shoulder[1] + dy_h * max_reach / d_h)
            d_h = max_reach
        arm_seg = min(seg_len, max(h * 0.072, d_h * 0.545))
        if action == "hands_on_head":
            joint = elbow(shoulder, hand, arm_seg, center_x=x, outward=sign*side, down_weight=0.2, out_weight=1.6)
        elif action in {"stretch", "jump", "shock", "wave", "fall_back", "flee"}:
            joint = elbow(shoulder, hand, arm_seg, center_x=x, outward=sign*side, down_weight=0.8, out_weight=1.2)
        else:
            joint = elbow(shoulder, hand, arm_seg, center_x=x, outward=sign*side, down_weight=1.5, out_weight=0.8)
        sleeved_arm([shoulder,joint,hand])
        hx, hy = hand
        has_cup = cup_in_hand(scene["action_tracks"], actor["id"], seconds)
        if scene.get("transfer"):
            has_cup = owner_at(scene, seconds) == actor["id"]
        held = state.get("prop") if has_cup else None
        action_prop = pose_off.get("prop")
        drawn_prop = None
        if side == 1 and held in TRACK_PROPS:
            drawn_prop = str(held)
            draw_readable_prop(draw, drawn_prop, hx, hy, h, sign, ink, stroke)
        elif side == 1 and (has_cup or (actor["prop"] == "coffee" and not scene.get("transfer") and not scene.get("anchors",{}).get("cup"))):
            drawn_prop = "coffee"
            draw_readable_prop(draw, drawn_prop, hx, hy, h, sign, ink, stroke)
            if scene.get("effect") == "steam" and action != "drink" and hy > top+h*.56:
                effects(frame,scene,seconds,(hx - sign * h * 0.04, hy - h * 0.08))
        elif side == 1 and action_prop in TRACK_PROPS:
            drawn_prop = str(action_prop)
            if drawn_prop != "watch":
                draw_readable_prop(draw, drawn_prop, hx, hy, h, sign, ink, stroke)
        elif side == -1 and action == "carry_bags":
            drawn_prop = "bag"
            draw_readable_prop(draw, drawn_prop, hx, hy, h, sign, ink, stroke)
        elif side == 1 and actor["prop"] and actor["prop"] != "none" and not anchor(scene, "cup", width, height):
            req_prop = str(actor["prop"]).strip().lower()
            if req_prop in {"stamp_red", "joystick"}:
                print(f"[MISSING_PROP] Blocked nonsensical prop={req_prop!r} on actor={actor.get('id')}", flush=True)
            elif req_prop in TRACK_PROPS and req_prop != "watch":
                drawn_prop = req_prop
                draw_readable_prop(draw, drawn_prop, hx, hy, h, sign, ink, stroke)
            elif req_prop != "watch":
                print(f"[MISSING_PROP] prop={req_prop!r} unavailable on actor={actor.get('id')}", flush=True)
        draw.ellipse((hx-hand_r,hy-hand_r,hx+hand_r,hy+hand_r),"white",ink,max(2, stroke // 2 + 1))
        if side == 1 and (drawn_prop == "watch" or action == "check_watch" or actor["prop"] == "watch"
                          or any(t["actor"] == actor["id"] and t["action"] == "check_watch" for t in scene["action_tracks"])):
            draw_readable_prop(draw, "watch", hx, hy, h, sign, ink, stroke)

def owner_at(scene, seconds):
    transfer = scene.get("transfer")
    if transfer:
        return transfer["from"] if seconds < transfer["time"] else transfer["to"]
    return None


def travel(config, width, seconds):
    start = config["door"] + .6 if "door" in config else 0
    return max(0, seconds-start) * config.get("speed", .15) * width


def vehicle_seat(scene, width, height, seconds):
    config = scene["vehicle"]
    size = min(width, height)*.42
    distance = travel(config, width, seconds)
    x = width*.5 if config.get("mode") == "tracking" else (distance+width*.25) % (width*1.5) - width*.25
    return round(x-size*.24), round(height*.62-size*.14)


def vehicle(background, scene, seconds):
    """Return the vehicle interior, front body and driver seat in screen coordinates."""
    config = scene["vehicle"]
    w, h = background.size
    scale = min(w,h)
    distance = travel(config, w, seconds)
    x = w*.5 if config.get("mode") == "tracking" else (distance+w*.25) % (w*1.5) - w*.25
    y = h*.62
    size = scale*.42
    back = background.copy()
    front = Image.new("RGBA",background.size)
    draw = ImageDraw.Draw(back)
    body = ImageDraw.Draw(front)
    ink = "#182f39"
    stroke = max(2,round(scale*.008))
    color = config.get("color","#ed762c")
    if config.get("mode") == "tracking":
        shift = round(distance) % w
        back.paste(background.crop((shift,0,w,h)),(0,0))
        back.paste(background.crop((0,0,shift,h)),(w-shift,0))
    draw.ellipse((x-size,y+size*.22,x+size,y+size*.34),"#526169")
    draw.rounded_rectangle((x-size*.75,y-size*.83,x+size*.63,y),round(size*.15),color,ink,stroke)
    draw.rectangle((x-size*.63,y-size*.72,x+size*.5,y-size*.06),"#b4e2ee",ink,stroke)
    draw.rectangle((x-size*.43,y-size*.36,x-size*.21,y-size*.05),"#664a48",ink,stroke)
    body.rounded_rectangle((x-size,y-size*.12,x+size,y+size*.26),round(size*.12),color,ink,stroke)
    body.rectangle((x-size*.68,y-size*.12,x+size*.60,y-size*.06),ink)
    body.rectangle((x-size*.66,y-size*.74,x-size*.60,y-size*.09),ink)
    body.line((x+size*.22,y-size*.10,x+size*.05,y-size*.30),ink,stroke*2)
    body.ellipse((x-size*.06,y-size*.40,x+size*.13,y-size*.21),outline=ink,width=stroke*2)
    if config.get("door"):
        spread = max(0, 1-abs(seconds-config["door"])/.6)
        if spread:
            body.polygon([(x-size*.55,y-size*.10),(x-size*.15,y-size*.10),
                          (x-size*.15-size*.40*spread,y+size*.25),(x-size*.55-size*.40*spread,y+size*.25)],
                         fill="#b64c1c",outline=ink)
    body.ellipse((x+size*.82,y-size*.02,x+size*.98,y+size*.08),"#fff1a6",ink,stroke)
    radius = size*.17
    for cx in (x-size*.62,x+size*.62):
        cy = y+size*.21
        body.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),ink)
        body.ellipse((cx-radius*.66,cy-radius*.66,cx+radius*.66,cy+radius*.66),"#bdccd0")
        for n in range(4):
            angle = distance / radius + n*math.pi/2
            body.line((cx,cy,cx+math.cos(angle)*radius*.65,cy+math.sin(angle)*radius*.65),ink,stroke)
    return back,front,vehicle_seat(scene,w,h,seconds)


def effects(frame, scene, seconds, origin=None):
    kind = scene.get("effect")
    if not kind:
        return
    w,h = frame.size
    point = origin or anchor(scene,"cup",w,h) or (w*.62,h*.46)
    x,y = point
    layer = Image.new("RGBA",frame.size)
    draw = ImageDraw.Draw(layer)
    for n in range(9):
        t = (seconds*.8+n/9) % 1
        x1 = x + math.sin(t*6+n)*w*.025 + (t*w*.12 if kind=="dust" else 0)
        y1 = y - h*(.07 if kind == "steam" else .16)*t
        r = w*(.01+t*.025)
        color = (180,155,118) if kind=="dust" else (220,229,233) if kind=="smoke" else (255,255,255)
        draw.ellipse((x1-r,y1-r,x1+r,y1+r),(*color,round(165*(1-t))))
    frame.paste(layer,(0,0),layer)
