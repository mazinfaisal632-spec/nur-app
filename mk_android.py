#!/usr/bin/env python3
"""يجهّز مشروع Capacitor لتطبيق NUR (يُشغَّل من build.yml). مراحل: prep ثم patch."""
import sys, os, json, math, struct, wave, re, shutil, glob

APP_ID = "com.nur.student"
BG = (20, 20, 28)
GOLD = (251, 191, 36)

def prep():
    src = "app.html" if os.path.exists("app.html") else "Nur_Complete.html"
    os.makedirs("www", exist_ok=True); shutil.copy(src, "www/index.html")
    json.dump({
        "name": "nur-student", "version": "1.0.0", "private": True,
        "dependencies": {
            "@capacitor/core": "^6.0.0", "@capacitor/android": "^6.0.0", "@capacitor/cli": "^6.0.0",
            "@capacitor/push-notifications": "^6.0.0", "@capacitor/app": "^6.0.0",
            "@capacitor/status-bar": "^6.0.0", "@capacitor/filesystem": "^6.0.0", "@capacitor/share": "^6.0.0", "@capacitor/splash-screen": "^6.0.0"
        }
    }, open("package.json", "w"), indent=2)
    json.dump({
        "appId": APP_ID, "appName": "NUR", "webDir": "www",
        "server": {"androidScheme": "https"},
        "android": {"backgroundColor": "#14141c"},
        "plugins": {
            "SplashScreen": {"launchAutoHide": False, "backgroundColor": "#14141c", "showSpinner": False},
            "PushNotifications": {"presentationOptions": []}
        }
    }, open("capacitor.config.json", "w"), indent=2, ensure_ascii=False)

def tone(path, notes, vol=0.55):
    """notes: [(hz, seconds)] — نغمة مولّدة (موجة جيبية مع تلاشي)"""
    sr = 22050; frames = []
    for hz, d in notes:
        n = int(sr * d)
        for i in range(n):
            env = min(1.0, i / (sr * 0.01)) * (1 - i / n) ** 1.5
            v = math.sin(2 * math.pi * hz * i / sr) + 0.35 * math.sin(2 * math.pi * hz * 2 * i / sr)
            frames.append(int(max(-1, min(1, v * env * vol / 1.35)) * 32767))
    w = wave.open(path, "w"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(b"".join(struct.pack("<h", x) for x in frames)); w.close()

def crescent(size, fg, bg, scale=0.62, round_=False):
    from PIL import Image, ImageDraw
    S = size * 4
    im = Image.new("RGBA", (S, S), bg if bg else (0, 0, 0, 0))
    if bg and round_:
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); ImageDraw.Draw(im).ellipse((0, 0, S - 1, S - 1), fill=bg)
    m = Image.new("L", (S, S), 0); d = ImageDraw.Draw(m)
    r = S * scale / 2; cx = cy = S / 2
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    off = r * 0.42; r2 = r * 0.86
    d.ellipse((cx - r2 + off, cy - r2 - off * 0.35, cx + r2 + off, cy + r2 - off * 0.35), fill=0)
    layer = Image.new("RGBA", (S, S), fg + (255,)); im.paste(layer, (0, 0), m)
    return im.resize((size, size), Image.LANCZOS)

def custom_icon(size, kind):
    # صورة الأيقونة من الملف icon.png (لو موجود): full / round / fg / splash
    from PIL import Image, ImageDraw
    im = Image.open("icon.png").convert("RGBA")
    w, h = im.size; s = min(w, h)
    im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
    if kind in ("full", "round"):
        out = im.resize((size, size), Image.LANCZOS)
        if kind == "round":
            mk = Image.new("L", (size * 4, size * 4), 0)
            ImageDraw.Draw(mk).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
            out.putalpha(mk.resize((size, size), Image.LANCZOS))
        return out
    k = 0.84 if kind == "fg" else 0.5
    inner = max(1, int(size * k))
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0) if kind == "fg" else BG + (255,))
    canvas.paste(im.resize((inner, inner), Image.LANCZOS), ((size - inner) // 2, (size - inner) // 2))
    return canvas

def patch():
    A = "android/app/src/main"
    # صلاحيات + أيقونة الإشعار
    mf = open(A + "/AndroidManifest.xml", encoding="utf-8").read()
    perms = ["POST_NOTIFICATIONS", "RECORD_AUDIO", "CAMERA", "MODIFY_AUDIO_SETTINGS", "VIBRATE", "INTERNET", "ACCESS_NETWORK_STATE"]
    add = "".join('    <uses-permission android:name="android.permission.%s"/>\n' % p for p in perms if ("permission.%s\"" % p) not in mf)
    meta = ('        <meta-data android:name="com.google.firebase.messaging.default_notification_icon" android:resource="@drawable/ic_stat_nur"/>\n'
            '        <meta-data android:name="com.google.firebase.messaging.default_notification_color" android:resource="@color/nur_gold"/>\n'
            '        <meta-data android:name="com.google.firebase.messaging.default_notification_channel_id" android:value="nur_general"/>\n')
    mf = mf.replace("<application", add + "    <application", 1) if add else mf
    if "default_notification_icon" not in mf:
        mf = re.sub(r"(<application[^>]*>)", lambda m: m.group(1) + "\n" + meta, mf, count=1)
    open(A + "/AndroidManifest.xml", "w", encoding="utf-8").write(mf)
    os.makedirs(A + "/res/values", exist_ok=True)
    open(A + "/res/values/nur_colors.xml", "w").write('<?xml version="1.0" encoding="utf-8"?><resources><color name="nur_gold">#fbbf24</color></resources>')
    bgc = "#14141c"
    if os.path.exists("icon.png"):
        from PIL import Image
        px = Image.open("icon.png").convert("RGBA").getpixel((3, 3))
        if px[3] > 200: bgc = "#%02x%02x%02x" % px[:3]
    open(A + "/res/values/ic_launcher_background.xml", "w").write('<?xml version="1.0" encoding="utf-8"?><resources><color name="ic_launcher_background">' + bgc + '</color></resources>')
    # أصوات القنوات
    raw = A + "/res/raw"; os.makedirs(raw, exist_ok=True)
    tone(raw + "/msg.wav", [(880, .09), (1175, .14)])
    tone(raw + "/mention.wav", [(988, .1), (1319, .1), (1568, .22)])
    tone(raw + "/admin.wav", [(660, .12), (880, .12), (660, .12), (880, .2)])
    tone(raw + "/exam.wav", [(784, .18), (784, .18), (1047, .3)])
    tone(raw + "/general.wav", [(740, .12), (988, .18)])
    # الأيقونات
    for dens, sz, fg in (("mdpi", 48, 108), ("hdpi", 72, 162), ("xhdpi", 96, 216), ("xxhdpi", 144, 324), ("xxxhdpi", 192, 432)):
        d = "%s/res/mipmap-%s" % (A, dens); os.makedirs(d, exist_ok=True)
        if os.path.exists("icon.png"):
            custom_icon(sz, "full").save(d + "/ic_launcher.png")
            custom_icon(sz, "round").save(d + "/ic_launcher_round.png")
            custom_icon(fg, "fg").save(d + "/ic_launcher_foreground.png")
        else:
            crescent(sz, GOLD, BG + (255,), 0.6).save(d + "/ic_launcher.png")
            crescent(sz, GOLD, BG + (255,), 0.6, True).save(d + "/ic_launcher_round.png")
            crescent(fg, GOLD, None, 0.42).save(d + "/ic_launcher_foreground.png")
    for dens, sz in (("mdpi", 24), ("hdpi", 36), ("xhdpi", 48), ("xxhdpi", 72), ("xxxhdpi", 96)):
        d = "%s/res/drawable-%s" % (A, dens); os.makedirs(d, exist_ok=True)
        crescent(sz, (255, 255, 255), None, 0.8).save(d + "/ic_stat_nur.png")
    for f in glob.glob(A + "/res/drawable*/splash.png"):
        (custom_icon(480, "splash") if os.path.exists("icon.png") else crescent(480, GOLD, BG + (255,), 0.3)).save(f)
    # الإصدار
    vc = os.environ.get("VERSION_CODE", "1"); vn = os.environ.get("VERSION_NAME", "1.0")
    g = open("android/app/build.gradle").read()
    g = re.sub(r"versionCode \d+", "versionCode " + vc, g, count=1)
    g = re.sub(r'versionName "[^"]*"', 'versionName "%s"' % vn, g, count=1)
    open("android/app/build.gradle", "w").write(g)
    # Firebase
    gj = os.environ.get("GOOGLE_SERVICES_JSON", "").strip()
    if gj:
        json.loads(gj)
        open("android/app/google-services.json", "w").write(gj)
        if APP_ID not in gj:
            print("تحذير: google-services.json لا يحتوي اسم الحزمة " + APP_ID)
        print("FIREBASE: ON")
    else:
        print("FIREBASE: OFF (لن تصل إشعارات الدفع حتى تضيف السر GOOGLE_SERVICES_JSON)")
    ok = "google-services" in open("android/build.gradle").read() and "google-services.json" in g
    print("google-services plugin wired in template:", ok)

if __name__ == "__main__":
    {"prep": prep, "patch": patch}[sys.argv[1]]()
