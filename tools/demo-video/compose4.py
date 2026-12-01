"""Builds the FINline demo video: title card, the recorded console and iPhone side by side with a caption per step,
then a closing card. Every screen is from the recording; nothing is redrawn."""
import bisect, glob, json, math, sys
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = Path(__file__).parent; OUT = sys.argv[1] if len(sys.argv) > 1 else str(HERE / "finline-demo-v4-silent.mp4")
W, H, FPS = 1920, 1080, 30
NAVY, INK, QUIET = (11, 37, 69), (14, 26, 43), (74, 90, 110)
FONT = "/System/Library/Fonts/SFNS.ttf"
def font(size, weight="Regular"):
    f = ImageFont.truetype(FONT, size)
    try: f.set_variation_by_name(weight)
    except Exception: pass
    return f
def rgba(img): return np.array(img.convert("RGBA")).astype(np.float32)

M = json.load(open(HERE / "marks.json")); marks = M["marks"]; rec0 = M["recStart"]
t0, t1 = marks[0]["t"] - 0.6, marks[-1]["t"] + 0.4
cons = sorted(glob.glob(str(HERE / "frames" / "*.jpg")), key=lambda p: float(Path(p).stem)); cts = [float(Path(p).stem) for p in cons]

# ---------- layout ----------
CX, CY, CW = 56, 168, 1288                      # console window (content 16:10 under a 40 px title bar)
CH = round(CW * 1125 / 1800); TB = 40
SW = 372; SH = round(SW * 2622 / 1206)           # phone screen
BZ = 13; PW, PH = SW + 2 * BZ, SH + 2 * BZ
PX = 1416 + (1864 - 1416 - PW) // 2; PY = CY + (TB + CH - PH) // 2 - 4
SX, SY = PX + BZ, PY + BZ

def background():
    g = np.linspace(0, 1, H)[:, None]
    top, bot = np.array([242, 245, 249]), np.array([228, 234, 241])
    bg = (top * (1 - g) + bot * g)[:, None, :].repeat(W, axis=1).reshape(H, W, 3)
    img = Image.fromarray(bg.astype(np.uint8)).convert("RGBA")
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(sh)
    d.rounded_rectangle((CX, CY + 10, CX + CW, CY + TB + CH + 14), 14, fill=(11, 37, 69, 60))
    d.rounded_rectangle((PX + 6, PY + 14, PX + PW - 6, PY + PH + 10), 60, fill=(11, 37, 69, 75))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((CX, CY, CX + CW, CY + TB + CH), 12, fill=(255, 255, 255), outline=(210, 217, 226))
    d.rounded_rectangle((CX, CY, CX + CW, CY + TB + 10), 12, fill=(240, 242, 245)); d.rectangle((CX + 1, CY + TB, CX + CW - 1, CY + TB + 10), fill=(255, 255, 255))
    d.line((CX, CY + TB, CX + CW, CY + TB), fill=(220, 225, 232))
    for i, c in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]): d.ellipse((CX + 18 + i * 22, CY + 14, CX + 30 + i * 22, CY + 26), fill=c)

    fl = font(17, "Medium")
    for x, label in ((CX, "Lender console, on a computer"), (PX, "Borrower app · iPhone 17 (Simulator)")):
        pass
    return np.array(img.convert("RGB"))[:, :, ::-1].copy()   # BGR

def pill(url):
    img = Image.new("RGBA", (380, 26), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 379, 25), 8, fill=(255, 255, 255, 255), outline=(222, 227, 234, 255))
    f = font(14); txt = "127.0.0.1:8000" + url; tw = d.textlength(txt, font=f); d.text((190 - tw / 2, 4), txt, font=f, fill=QUIET + (255,))
    return img

def bezel():
    s = 3; w, h = PW * s, PH * s
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    R = int(0.165 * w)
    d.rounded_rectangle((0, 0, w - 1, h - 1), R, fill=(172, 177, 184))
    d.rounded_rectangle((4, 4, w - 5, h - 5), R - 4, fill=(214, 217, 221))
    d.rounded_rectangle((9, 9, w - 10, h - 10), R - 9, fill=(8, 9, 11))
    hole = Image.new("L", (w, h), 0); ImageDraw.Draw(hole).rounded_rectangle((BZ * s, BZ * s, w - BZ * s - 1, h - BZ * s - 1), int(0.137 * SW * s), fill=255)
    img.putalpha(Image.fromarray(np.minimum(np.array(img.getchannel("A")), 255 - np.array(hole))))
    iw, ih = int(0.31 * SW * s), int(0.092 * SW * s); top = BZ * s + int(0.026 * SW * s)
    d = ImageDraw.Draw(img); d.rounded_rectangle((w // 2 - iw // 2, top, w // 2 + iw // 2, top + ih), ih // 2, fill=(0, 0, 0, 255))
    for (x0, y0, y1) in ((-1, 0.20, 0.25), (-1, 0.30, 0.38), (-1, 0.41, 0.49), (1, 0.33, 0.45), (1, 0.62, 0.68)):
        yy0, yy1 = int(y0 * h), int(y1 * h); xx = 0 if x0 < 0 else w - 7
        d.rounded_rectangle((xx, yy0, xx + 6, yy1), 3, fill=(150, 155, 162, 255))
    return img.resize((PW, PH), Image.LANCZOS)

def labels(active, device):
    img = Image.new("RGBA", (W, 46), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    plabel = "Borrower app · iPhone 17 (Simulator)" if device == "iphone" else "Basic phone · FINline's phone menu"
    for key, x, w, label in (("console", CX, CW, "Lender console, on a computer"), ("phone", PX - 60, PW + 120, plabel)):
        f = font(18, "Semibold" if key == active else "Regular"); tw = d.textlength(label, font=f)
        d.text((x + w / 2 - tw / 2, 10), label, font=f, fill=(NAVY if key == active else (130, 142, 158)) + (255,))
    return img

def caption(m):
    img = Image.new("RGBA", (W, 140), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.ellipse((56, 34, 104, 82), fill=NAVY + (255,))
    f = font(24, "Bold"); n = str(m["n"]); tw = d.textlength(n, font=f); d.text((80 - tw / 2, 44), n, font=f, fill=(255, 255, 255, 255))
    d.text((124, 26), m["title"], font=font(36, "Bold"), fill=INK + (255,))
    d.text((126, 78), m["sub"], font=font(21), fill=QUIET + (255,))
    mk = Image.open(HERE / "mark.png").convert("RGBA").resize((40, 40), Image.LANCZOS); img.alpha_composite(mk, (1676, 40))
    d.text((1726, 44), "FINline", font=font(26, "Bold"), fill=NAVY + (255,))
    d.text((1676, 92), "Live demo · made-up people", font=font(15), fill=QUIET + (255,))
    return img

def card(kind):
    img = Image.new("RGB", (W, H), NAVY); d = ImageDraw.Draw(img)
    mk = Image.open(HERE / "mark-light.png").convert("RGBA").resize((96, 96), Image.LANCZOS); img.paste(mk, (160, 150), mk)
    d.text((280, 166), "FINline", font=font(56, "Bold"), fill=(255, 255, 255))
    if kind == "title":
        d.text((160, 330), "A good borrower at one lender", font=font(64, "Bold"), fill=(255, 255, 255))
        d.text((160, 408), "starts from zero at the next.", font=font(64, "Bold"), fill=(255, 255, 255))
        d.text((160, 540), "FINline lets a person carry their repayment record to any lender, with their consent through Fayda.", font=font(30), fill=(205, 216, 232))
        d.text((160, 584), "Live demo of the whole 12-week pilot system: lenders, borrowers, and FINline's own staff.", font=font(30), fill=(205, 216, 232))
        d.text((160, 920), "FaydaVerse Challenge 03 · Every person, lender and loan in this demo is made up; Fayda is a stand-in.", font=font(22), fill=(150, 170, 196))
    else:
        d.text((160, 250), "Built today: the whole 12-week plan", font=font(54, "Bold"), fill=(255, 255, 255))
        items = ["Lenders and payment providers join by themselves; FINline staff check each licence",
                 "Consent on the person's own phone, an iPhone or any basic phone, in their language",
                 "A score with reasons, loans open elsewhere, loan stacking; the bank's own bureau check beside it",
                 "People see their report, dispute, delete, and are told how long data is kept",
                 "Pilot tools: random groups, testing on past loans, invoices, incidents, Week 3 study, reports",
                 "Two-step sign-in, hosting at two sites, backups; sign-in checked against Fayda's test area; 262 automated tests"]
        for i, t in enumerate(items):
            y = 342 + i * 58; d.ellipse((164, y + 12, 180, y + 28), fill=(127, 224, 176)); d.text((200, y), t, font=font(31), fill=(225, 233, 244))
        d.text((160, 726), "Needs Ethiopia: real Fayda, partner lenders' loans, a telecom operator, native-speaker translators.", font=font(26), fill=(175, 192, 214))
        d.text((160, 920), "FINline · FaydaVerse Challenge 03 · Every person, lender and loan in this demo is made up; Fayda is a stand-in.", font=font(22), fill=(150, 170, 196))
    return np.array(img)[:, :, ::-1].copy()

def blend(dst, rgba_arr, x, y, alpha_scale=1.0):
    h, w = rgba_arr.shape[:2]; reg = dst[y:y + h, x:x + w].astype(np.float32)
    a = rgba_arr[:, :, 3:4] / 255.0 * alpha_scale
    dst[y:y + h, x:x + w] = (reg * (1 - a) + rgba_arr[:, :, 2::-1] * a).astype(np.uint8)

BG = background(); BEZ = rgba(bezel())
_m = Image.new('L', (SW * 4, SH * 4), 0); ImageDraw.Draw(_m).rounded_rectangle((0, 0, SW * 4 - 1, SH * 4 - 1), int(0.137 * SW * 4), fill=255)
SMASK = (np.array(_m.resize((SW, SH), Image.LANCZOS)).astype(np.float32) / 255.0)[:, :, None]   # the screen's rounded corners
LAB = {(k, dv): rgba(labels(k, dv)) for k in ("console", "phone", "end") for dv in ("iphone", "basic")}
PILL = {u: rgba(pill(u)) for u in {m.get("url", "/console") for m in marks}}
CAP = [rgba(caption(m)) if m["title"] else None for m in marks]
TITLE, END = card("title"), card("end")

vw = cv2.VideoWriter(OUT, cv2.VideoWriter_fourcc(*"avc1"), FPS, (W, H))
def write_card(img, secs, fade=0.5):
    n = int(secs * FPS)
    for i in range(n):
        a = min(1, i / (fade * FPS), (n - 1 - i) / (fade * FPS)); vw.write((img.astype(np.float32) * a + 255 * 0 * (1 - a)).astype(np.uint8) if a < 1 else img)
import wave
NAR = json.load(open(HERE / "narration.json"))
def clip_len(k):
    w = wave.open(str(HERE / "audio" / f"{k}.wav")); return w.getnframes() / w.getframerate()
AUDIO = []   # (start_seconds_in_output, clip name)
T_TITLE = clip_len("intro") + 1.6
AUDIO.append((0.6, "intro")); write_card(TITLE, T_TITLE)

cap = cv2.VideoCapture(str(HERE / "phone.mov")); ph_next = cap.read(); ph_cur = None; ph_cur_img = None
ph_next_t = rec0 + cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0 if ph_next[0] else 1e18
bfr = sorted(glob.glob(str(HERE / "frames_b" / "*.jpg")), key=lambda p: float(Path(p).stem)); bts = [float(Path(p).stem) for p in bfr]
BW, BH = round(440 * 0.975), round(900 * 0.975); BX, BY = PX + PW // 2 - BW // 2, PY + PH // 2 - BH // 2 + 6
b_idx = -1; b_rgb = None; b_alpha = None
BEZ_RGB = BEZ[:, :, 2::-1].astype(np.float32); BEZ_A = BEZ[:, :, 3:4] / 255.0
IPH_A = np.zeros((PH, PW, 1), np.float32); IPH_A[BZ:BZ + SH, BZ:BZ + SW] = SMASK; IPH_A = np.maximum(IPH_A, BEZ_A)
c_idx = -1; c_img = None; dim = {"console": 0.0, "phone": 0.0}; mix = 0.0
LIGHT = np.array([240, 236, 232], np.float32)
def place(frame, x, y, rgb, alpha):
    h, w = alpha.shape[:2]; reg = frame[y:y + h, x:x + w].astype(np.float32)
    frame[y:y + h, x:x + w] = (reg * (1 - alpha) + rgb * alpha).astype(np.uint8)
# scenes: each plays its recording, then holds its last frame until the narration is done
SC = []; out_at = T_TITLE
for i in range(len(marks) - 1):
    a = (marks[0]["t"] - 0.6) if i == 0 else marks[i]["t"]; b = marks[i + 1]["t"]
    dur = max(b - a, clip_len(str(marks[i]["n"])) + 0.9)
    SC.append((out_at, i, a, b, dur)); AUDIO.append((out_at + 0.35, str(marks[i]["n"]))); out_at += dur
starts = [x[0] for x in SC]
nframes = int((out_at - T_TITLE) * FPS)
for k in range(nframes):
    tout = T_TITLE + k / FPS
    so, mi, sa, sb, sd = SC[bisect.bisect_right(starts, tout) - 1]
    t = min(sa + (tout - so), sb - 1.0 / FPS); m = marks[mi]
    focus = m["focus"]; device = m.get("phone", "iphone"); active = "phone" if focus in ("phone", "basic") else ("console" if focus == "console" else None)
    for key in dim:
        target = 0.0 if (active is None or key == active) else 0.5
        dim[key] += (target - dim[key]) * 0.18
    mix += ((1.0 if device == "basic" else 0.0) - mix) * 0.16
    frame = BG.copy()
    ci = max(0, bisect.bisect_right(cts, t) - 1)
    if ci != c_idx: c_idx = ci; c_img = cv2.resize(cv2.imread(cons[ci]), (CW, CH), interpolation=cv2.INTER_AREA)
    cimg = c_img.astype(np.float32)
    if dim["console"] > 0.01: cimg = cimg * (1 - dim["console"]) + LIGHT * dim["console"]
    frame[CY + TB:CY + TB + CH, CX:CX + CW] = cimg.astype(np.uint8)
    pl = PILL[m.get("url", "/console")]; blend(frame, pl, CX + CW // 2 - 190, CY + 7)
    if mix < 0.99:   # the iPhone
        while ph_next[0] and ph_next_t <= t:
            ph_cur = ph_next[1]; ph_cur_img = None
            ph_next = cap.read(); ph_next_t = rec0 + cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0 if ph_next[0] else 1e18
        dev = np.zeros((PH, PW, 3), np.float32); dev[:] = 20
        if ph_cur is not None:
            if ph_cur_img is None: ph_cur_img = cv2.resize(ph_cur, (SW, SH), interpolation=cv2.INTER_AREA)
            dev[BZ:BZ + SH, BZ:BZ + SW] = ph_cur_img
        dev = dev * (1 - BEZ_A) + BEZ_RGB * BEZ_A
        if dim["phone"] > 0.01: dev = dev * (1 - dim["phone"]) + LIGHT * dim["phone"]
        place(frame, PX, PY, dev, IPH_A * (1 - mix))
    else:
        while ph_next[0] and ph_next_t <= t:
            ph_cur = ph_next[1]; ph_cur_img = None
            ph_next = cap.read(); ph_next_t = rec0 + cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0 if ph_next[0] else 1e18
    if mix > 0.01 and bts:   # the basic phone
        bi = max(0, bisect.bisect_right(bts, t) - 1)
        if bi != b_idx:
            b_idx = bi; im = cv2.resize(cv2.imread(bfr[bi]), (BW, BH), interpolation=cv2.INTER_AREA).astype(np.float32)
            g = im[:, :, 1] - np.maximum(im[:, :, 0], im[:, :, 2])
            b_alpha = (1 - np.clip((g - 40) / 90, 0, 1))[:, :, None]
            spill = np.minimum(im[:, :, 1], np.maximum(im[:, :, 0], im[:, :, 2]))   # remove green fringe
            im[:, :, 1] = np.where(b_alpha[:, :, 0] < 0.999, spill, im[:, :, 1]); b_rgb = im
        dev = b_rgb if dim["phone"] <= 0.01 else b_rgb * (1 - dim["phone"]) + LIGHT * dim["phone"]
        place(frame, BX, BY, dev, b_alpha * mix)
    blend(frame, LAB[(active or "end", device)], 0, CY + TB + CH + 8)
    if CAP[mi] is not None:
        fade = min(1.0, (t - m["t"]) / 0.35) if mi > 0 else 1.0
        blend(frame, CAP[mi], 0, 4, max(0.0, fade))
    vw.write(frame)
    if k % 900 == 0: print(f"{k}/{nframes}", flush=True)
AUDIO.append((out_at + 0.6, "end")); write_card(END, clip_len("end") + 2.2)
vw.release(); json.dump(AUDIO, open(HERE / "audio_timeline.json", "w")); print("written", OUT)
