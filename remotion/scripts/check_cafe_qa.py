"""Negative tests for the cafe preview gates."""
from PIL import Image
from verify_cafe import check_captions, check_cups, check_motion


def reject(check, value):
    try:
        check(value)
    except ValueError:
        return
    raise AssertionError(check.__name__)


if __name__ == "__main__":
    ass = "\n".join([r"Dialogue: 0,0,0,0,0,0,0,0,0,{\pos(540,1574)}Ba ly"]*22)
    check_captions(ass)
    reject(check_captions, ass.replace("1574","275"))
    reject(check_captions, ass.replace("Ba ly","Một hai ba bốn năm"))
    reject(check_motion, [0]*492)
    reject(check_cups, Image.new("RGB",(180,320),"white"))
    reject(check_cups, Image.new("RGB",(180,320),"brown"))
    print("5 invalid cases rejected")
