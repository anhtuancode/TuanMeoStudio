"""Local four-layer mix. All sounds are generated on the machine."""
from pathlib import Path
import wave
import numpy as np
from survival_motion import anchor

RATE = 48000


def save(path, samples):
    with wave.open(str(path), "wb") as output:
        output.setparams((1,2,RATE,0,"NONE",""))
        output.writeframes(np.clip(samples*32767,-32768,32767).astype("<i2").tobytes())


def score(mood):
    # Original short motifs with overlapping envelopes, looped under narration.
    t = np.arange(RATE*16)/RATE
    output = np.zeros_like(t)
    chords = {"dark":(110,165,196,147), "pulse":(147,131,165,110), "warm":(196,247,220,165)}
    for i,root in enumerate(chords[mood]):
        x = t-i*4
        mask = (x>=0)&(x<4)
        age = x[mask]
        env = np.sin(np.pi*age/4)**.7
        for ratio in (1,1.5,2.52):
            output[mask] += .11*np.sin(2*np.pi*root*ratio*age)*env
        if mood != "dark":
            for j,ratio in enumerate((2,3,4,2.52,3,2,1.5,2)):
                note = age-j*.5
                gate = (note>=0)&(note<.5)
                v = note[gate]
                part = np.sin(2*np.pi*root*ratio*v)*np.exp(-v*6)*np.minimum(1,v*90)
                output[np.flatnonzero(mask)[gate]] += .24*part
    return output


def effect(name):
    t = np.arange(RATE*(4 if name=="reply" else 3))/RATE
    noise = np.random.default_rng(42).normal(size=len(t))
    tone = lambda hz: np.sin(2*np.pi*hz*t)
    if name in ("knock","reply"):
        knock = (.56*tone(138)+.36*tone(247)+.12*noise)*np.exp(-t*24)
        sound = sum(np.roll(knock,round(RATE*i*.5)) for i in range(3))
        if name=="reply":
            # 800 Hz low-pass on the response behind the door.
            spectrum = np.fft.rfft(sound)
            freqs = np.fft.rfftfreq(len(sound),1/RATE)
            muffled = np.fft.irfft(spectrum / np.sqrt(1+(freqs/800)**4))
            offset = round(2.15*RATE)
            sound[offset:] += .72*muffled[:-offset]
        return sound
    if name in ("signal","city"):
        tick = (.45*tone(1100)+.13*noise)*np.exp(-t*65)
        return sum(np.roll(tick,round(RATE*i*.5)) for i in range(3))
    if name in ("blackout","boom"):
        return (.45*tone(64)+.18*noise)*np.exp(-t*4)
    if name=="message":
        return .45*tone(160)*(np.sin(t*19)>0)*np.exp(-t*2)
    if name=="call":
        return .35*tone(450)*(np.sin(t*10)>0)*np.exp(-t*2)
    if name in ("power","cta"):
        return (.48*tone(720)+.3*noise)*np.exp(-t*30)
    if name in ("fan","tap"):
        return .32*np.sin(2*np.pi*(110+t*48)*t)*np.exp(-t*3)
    return noise*.12*np.exp(-t*2)*np.sin(23*t)**2


def mix(work, scenes, timings, inputs, filters):
    directory = Path(work)/"survival_sound"
    directory.mkdir(exist_ok=True)
    duration = timings[-1]["endSec"]
    events = {}
    sfx = []
    ambience = []
    for scene,time in zip(scenes,timings,strict=True):
        name = scene.get("event")
        start = time["startSec"]
        length = time["endSec"]-start
        cue = start+anchor(scene,time["speech_words"],length)
        if name:
            events[name] = cue
            if name in ("knock","reply","signal","city","message","call","power","blackout","fan","tap",
                        "cta","letter","map","inventory"):
                sfx.append((name,cue))
        if scene.get("action") in ("walk","run","write") and not name:
            sfx.append((scene["action"],start))
        if scene["location_id"] in ("school","gate","ferry","city_street"):
            ambience.append((start,length))
    if "blackout" in events:
        sfx.append(("boom",min(duration-.3,events.get("warning",45)+12)))
    tracks = []
    def add(path, chain):
        index = len(inputs)//2
        inputs.extend(["-i",str(path)])
        label = f"survival_{index}"
        filters.append(f"[{index}:a]{chain}[{label}]")
        tracks.append(f"[{label}]")
    # One continuous ambience bed, with a short fade at each location change.
    if ambience:
        bed = np.zeros(round(duration*RATE),dtype=np.float32)
        rng = np.random.default_rng(8)
        for start,length in ambience:
            a,b = round(start*RATE),min(len(bed),round((start+length)*RATE))
            x = np.arange(b-a)/RATE
            bed[a:b] = rng.normal(0,.025,b-a)*np.minimum(1,np.minimum(x*4,(length-x)*4))
        save(directory/"ambient.wav",bed)
        add(directory/"ambient.wav","lowpass=f=1400,volume=0.8")
    for name,at in sfx:
        path = directory/f"{name}.wav"
        if not path.exists():
            save(path,effect(name))
        add(path,f"volume=0.44,adelay={round(at*1000)}:all=1")
    start = events.get("blackout",-2)+2
    middle = events.get("map",duration*.3)
    letter = events.get("letter",duration*.75)
    power = events.get("power",duration+1)
    sections = [(0,middle+1.5,"dark"),(middle,letter+1.5,"pulse"),(letter,power-1,"warm"),(power+.5,duration,"warm")]
    music = []
    for begin,end,mood in sections:
        begin,end = max(start,begin),min(duration,end)
        if end-begin<.5:
            continue
        path = directory/f"{mood}.wav"
        if not path.exists():
            save(path,score(mood))
        length = end-begin
        fade = min(1.5,length/2)
        add(path,f"aloop=loop=-1:size={16*RATE},atrim=duration={length},volume=0.36,"
                 f"afade=t=in:d={fade},afade=t=out:st={length-fade}:d={fade},adelay={round(begin*1000)}:all=1")
        music.append(tracks.pop())
    if music:
        filters[0] = "[0:a]asplit=2[vo_main][vo_sc]"
        filters.remove("[vo_sc]anullsink")
        filters.append(f"{''.join(music)}amix=inputs={len(music)}:normalize=0[score]")
        filters.append("[score][vo_sc]sidechaincompress=threshold=0.035:ratio=4:attack=8:release=340[ducked]")
        tracks.append("[ducked]")
    return tracks

