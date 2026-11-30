# Crops and compresses the fresh screenshots into the overview's images (JPEG). Screens are from the local demo:
# every person and loan in them is made up.
from PIL import Image
import os
S = os.environ.get("FINLINE_SHOTS_DIR", "shots") + "/"
O = "/Users/nahom/ethioshare/finline/docs/kama-application/overview/img/"

def im(name): return Image.open(S + name + ".png").convert("RGB")

def stack(parts):
    w = parts[0].width; h = sum(p.height for p in parts)
    out = Image.new("RGB", (w, h), "white"); y = 0
    for p in parts: out.paste(p, (0, y)); y += p.height
    return out

def bands(name, ranges):   # vertical bands of one screenshot, stacked (tab bar kept at the bottom, as on a phone)
    a = im(name); return stack([a.crop((0, y0 if y0 >= 0 else a.height + y0, a.width, y1 if y1 > 0 else a.height + y1)) for y0, y1 in ranges])

def trim_bottom(a, bg=(244, 246, 249), pad=30):
    px = a.load(); w, h = a.size
    for y in range(h - 1, 0, -1):
        if any(abs(px[x, y][0] - bg[0]) + abs(px[x, y][1] - bg[1]) + abs(px[x, y][2] - bg[2]) > 12 for x in range(0, w, 3)):
            return a.crop((0, 0, w, min(h, y + pad)))
    return a

def save(a, out, maxw=None, q=80):
    if maxw and a.width > maxw:
        a = a.resize((maxw, round(a.height * maxw / a.width)), Image.LANCZOS)
    a.save(O + out + ".jpg", quality=q, optimize=True, progressive=True)
    print(out, a.size)

H = {"a04-home-am": 2418, "a06-home-en": 2370, "a08-requests-en": 3224, "a05-requests-am": 3186}
save(bands("a01-signin-am", [(0, 1512)]), "app-signin-am", 600)
save(bands("a03-code-filled-am", [(0, 1512)]), "app-code-am", 600)
save(bands("a04-home-am", [(0, 1374), (-138, 0)]), "app-home-am", 600)
save(bands("a06-home-en", [(100, 1474), (-138, 0)]), "app-home-en", 700)
save(bands("a06-home-en", [(0, 1374), (-138, 0)]), "app-home-top", 600)
save(bands("a08-requests-en", [(0, 131), (1314, 2563), (-132, 0)]), "app-req-bankb", 640)
save(bands("a08-requests-en", [(0, 1380), (-132, 0)]), "app-req-repeat", 640)
save(bands("a08-requests-en", [(2410, 3088)]), "app-who", 640)
save(bands("a09-activity-en", [(0, 1374), (-138, 0)]), "app-activity", 600)
save(bands("a05-requests-am", [(0, 131), (1310, 2400), (-132, 0)]), "app-req-am", 600)
save(bands("a11-dispute-form-en", [(0, 1374), (-138, 0)]), "app-dispute-form", 600)
save(bands("a12-dispute-sent-en", [(0, 1374), (-138, 0)]), "app-dispute-sent", 600)
save(bands("a19-locked-en", [(0, 1374), (-138, 0)]), "app-locked", 600)
save(bands("a16-copy-en", [(0, 1512)]), "app-copy", 600)
save(bands("a13-more-en", [(0, 1100)]), "app-more", 600)
save(bands("a14-language-en", [(0, 340)]), "app-language", 600)
save(bands("a20-home-hidden-en", [(0, 500)]), "app-hidden", 600)
save(im("c01-login").crop((690, 340, 1350, 950)), "con-login", 900)
save(im("c02-new").crop((0, 0, 2040, 860)), "con-new", 1500)
save(im("c03-wait").crop((0, 0, 2040, 760)), "con-wait", 1500)
save(im("c04-decision").crop((400, 990, 1960, 1965)), "con-decision", 1560)
save(im("c04-decision").crop((400, 590, 1960, 940)), "con-form", 1300)
save(im("c05-declined").crop((400, 1893, 1960, 2205)), "con-notice", 1300)
save(im("c04-decision").crop((400, 1915, 1960, 2255)), "con-payments", 1300)
save(im("c09-disputes").crop((380, 40, 1960, 520)), "con-disputes", 1300)
save(trim_bottom(im("c08-team").crop((380, 40, 1960, 1290))), "con-team", 1300)
save(trim_bottom(im("c06-requests").crop((380, 40, 1960, 1290))), "con-requests", 1300)
save(im("c07-file").crop((400, 930, 1960, 1960)), "con-file-map", 1300)
save(im("c07-file").crop((400, 1975, 1960, 2570)), "con-file-rows", 1300)
save(im("c07-file").crop((380, 30, 1960, 900)), "con-file-input", 1300)
save(im("c10-connect").crop((150, 140, 1890, 380)), "con-connect-steps", 1300)
save(im("c10-connect").crop((170, 1600, 1265, 2500)), "con-connect-pass", 1095)
# second pass: tighter crops for the console pages
save(im("c02-new").crop((400, 40, 1960, 840)), "con-new-card", 1300)
save(im("c03-wait").crop((400, 40, 1960, 740)), "con-wait-card", 1300)
save(im("c04-decision").crop((400, 990, 1960, 1610)), "con-decision-top", 1560)
save(im("c04-decision").crop((400, 1610, 1960, 1925)), "con-decision-bottom", 1300)
save(im("c08-team").crop((380, 200, 1352, 560)), "con-team-table", 972)
