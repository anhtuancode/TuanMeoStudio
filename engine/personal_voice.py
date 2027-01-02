"""Private, local voice references and optional Vietnamese speech checks."""
import os
import re
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf



NAME = "Mèo Kể Sử"
ROOT = Path(os.getenv("LOCALAPPDATA", Path.home())) / "TuanMeoStudio"
BANK = ROOT / "personal-voice"
ASR = ROOT / "asr"
STYLES = ("Kể chuyện", "Bí ẩn", "Hào hùng", "Buồn", "Hài hước", "Suy nghĩ")

def references():
    return [style for style in STYLES if (BANK / (style+".npz")).is_file()]

def enroll(source, style):
    from render_short import _get_vieneu_tts
    if style not in STYLES:
        raise ValueError("Chọn phong cách có sẵn")
    samples, hz = sf.read(source, dtype="float32", always_2d=True)
    samples = samples.mean(axis=1)
    if hz < 16000 or not 3 <= len(samples)/hz <= 60 or not np.isfinite(samples).all():
        raise ValueError("Cần bản thu 3–60 giây, tối thiểu 16 kHz")
    # VieNeu v3 Turbo encodes up to eight seconds per reference.
    samples = samples[:hz*8]
    peak = np.max(abs(samples))
    if peak < .01 or np.mean(abs(samples)>.01)<.12:
        raise ValueError("Bản thu quá nhỏ hoặc có quá nhiều khoảng lặng")
    BANK.mkdir(parents=True,exist_ok=True)
    os.environ["HF_HUB_OFFLINE"] = "1"
    with tempfile.TemporaryDirectory(dir=BANK) as tmp:
        ref = Path(tmp)/"ref.wav"
        sf.write(ref,samples*(.85/peak),hz)
        emb,codes = _get_vieneu_tts().encode_reference(ref,denoise=True)
        path = Path(tmp)/"voice.npz"
        np.savez(path, speaker_emb=emb,codes=codes,seconds=len(samples)/hz)
        path.replace(BANK/(style+".npz"))

def reference(style):
    path = BANK/(style+".npz")
    if not path.is_file():
        path = BANK/"Kể chuyện.npz"
    if not path.is_file():
        raise ValueError("Hãy thêm bản thu Kể chuyện trong Phòng thu")
    with np.load(path,allow_pickle=False) as data:
        return {k:data[k] for k in ("speaker_emb","codes")}

def revision():
    from render_short import fingerprint
    return fingerprint([(s,(BANK/(s+".npz")).stat().st_mtime_ns) for s in references()])

def similarity(samples, hz):
    from render_short import _get_vieneu_tts
    original = reference("Kể chuyện")["speaker_emb"].ravel()
    candidate = _get_vieneu_tts().engine.extract_speaker_emb(samples,hz).ravel()
    return round(float(np.dot(original,candidate)/(np.linalg.norm(original)*np.linalg.norm(candidate))),3)

@lru_cache(maxsize=1)
def recognizer():
    import onnxruntime as ort
    import base64
    options=ort.SessionOptions()
    options.intra_op_num_threads=3
    models=[ort.InferenceSession(str(ASR/f"base-{name}.int8.onnx"),options,providers=["CPUExecutionProvider"])
            for name in ["encoder","decoder"]]
    tokens={int(i):base64.b64decode(b) for b,i in (line.split() for line in (ASR/"base-tokens.txt").read_text().splitlines() if line)}
    return *models,tokens

def transcribe(samples,hz):
    import librosa
    import soxr
    encoder,decoder,tokens=recognizer()
    results=[]
    for start in range(0,len(samples),hz*24):
        clip=soxr.resample(samples[start:start+hz*24],hz,16000)
        clip=np.pad(clip,(0,480000-len(clip)))
        mel=librosa.feature.melspectrogram(y=clip,sr=16000,n_fft=400,hop_length=160,n_mels=80)[:,:3000]
        mel=np.log10(np.maximum(mel,1e-10))
        mel=(np.maximum(mel,mel.max()-8)+4)/4
        cross=encoder.run(None,{"mel":mel[None].astype("float32")})
        cache=[np.zeros((6,1,448,512),dtype="float32") for _ in range(2)]
        # Whisper multilingual prefix for Vietnamese transcription without timestamps.
        prompt=[50258,50278,50359,50363]
        offset=0
        pieces=[]
        for _ in range(200):
            values=[np.array([prompt],np.int64),*cache,*cross,np.array([offset],np.int64)]
            logits,*cache=decoder.run(None,dict(zip((i.name for i in decoder.get_inputs()),values)))
            offset+=len(prompt)
            token=int(logits[0,-1,:50258].argmax())
            if offset==4 and token==50257:
                token=int(logits[0,-1,:50257].argmax())
            if token==50257:
                break
            pieces.append(tokens[token])
            prompt=[token]
        results.append(b"".join(pieces).decode(errors="replace").strip())
    return " ".join(results)

def audit(samples, hz, text):
    heard=transcribe(samples,hz)
    def words(s):
        return re.findall(r"\w+",s.casefold())
    from difflib import SequenceMatcher
    expected, actual = words(text),words(heard)
    differences = [" ".join(expected[i:j]) for op,i,j,_,_ in SequenceMatcher(None,expected,actual,autojunk=False).get_opcodes() if op!="equal" and i<j]
    return {"heard":heard,"review":differences,"similarity":similarity(samples,hz)}

