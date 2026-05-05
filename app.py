import json, time, os, re, threading, feedparser, requests
from datetime import datetime, timezone
from flask import Flask, request, jsonify, send_from_directory

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = Flask(__name__, static_folder=STATIC_DIR)

BOT_TOKEN  = os.environ.get("BOT_TOKEN", "8799610969:AAHf6s2a3SytPuHBNKIXGpkY2EvPwHGzGj8")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "admin123")
DATA_FILE  = "/tmp/data.json"   # Railway uses /tmp for writable storage
CHECK_MINS = 8

# ── data ──────────────────────────────────────────────
def load():
    try:
        return json.load(open(DATA_FILE))
    except:
        return {"chat_id": "", "channels": [], "seen": {}}

def save(d):
    json.dump(d, open(DATA_FILE, "w"), indent=2)

# ── telegram ──────────────────────────────────────────
def tg_send(chat_id, text):
    try:
        requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
            timeout=10
        )
    except: pass

def tg_get_chat_id():
    try:
        r = requests.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates", timeout=10).json()
        for u in reversed(r.get("result", [])):
            msg = u.get("message") or u.get("channel_post")
            if msg:
                return str(msg["chat"]["id"])
    except: pass
    return None

# ── youtube ───────────────────────────────────────────
def resolve_handle(handle):
    resp = requests.get(
        f"https://www.youtube.com/@{handle}", timeout=15,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    )
    for pat in [r'"channelId":"(UC[a-zA-Z0-9_-]{22})"',
                r'"externalId":"(UC[a-zA-Z0-9_-]{22})"',
                r'"browseId":"(UC[a-zA-Z0-9_-]{22})"']:
        m = re.search(pat, resp.text)
        if m: return m.group(1)
    raise ValueError(f"Could not resolve @{handle}")

def parse_channel_input(s):
    s = s.strip().rstrip("/")
    if re.match(r"^UC[a-zA-Z0-9_-]{22}$", s):
        return s
    m = re.search(r"youtube\.com/channel/(UC[a-zA-Z0-9_-]{22})", s)
    if m: return m.group(1)
    handle = None
    m2 = re.search(r"youtube\.com/@([^/?&]+)", s)
    if m2: handle = m2.group(1)
    elif s.startswith("@"): handle = s[1:]
    else: handle = s
    return resolve_handle(handle)

def get_channel_name(channel_id):
    try:
        feed = feedparser.parse(f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}")
        return feed.feed.get("title", channel_id)
    except: return channel_id

# ── background checker ────────────────────────────────
def check_loop():
    time.sleep(15)  # wait for app to start
    print("[Tracker] Started")
    while True:
        try:
            data = load()
            if data.get("chat_id") and data.get("channels"):
                now = datetime.now(timezone.utc)
                cutoff = time.time() - 3600
                data["seen"] = {k:v for k,v in data.get("seen",{}).items() if v > cutoff}
                new_count = 0
                for ch in data["channels"]:
                    try:
                        feed = feedparser.parse(
                            f"https://www.youtube.com/feeds/videos.xml?channel_id={ch['id']}"
                        )
                        for entry in feed.entries:
                            pub = entry.get("published_parsed")
                            if not pub: continue
                            pub_dt = datetime(*pub[:6], tzinfo=timezone.utc)
                            age_min = (now - pub_dt).total_seconds() / 60
                            if age_min <= 10 and entry.id not in data["seen"]:
                                tg_send(data["chat_id"],
                                    f"🎬 <b>New Video!</b>\n"
                                    f"📺 {ch['name']}\n"
                                    f"📌 {entry.title}\n"
                                    f"🔗 {entry.link}\n"
                                    f"⏱ {round(age_min)} min ago"
                                )
                                data["seen"][entry.id] = time.time()
                                new_count += 1
                                print(f"[Tracker] Sent: {entry.title[:50]}")
                    except Exception as e:
                        print(f"[Tracker] Error {ch['name']}: {e}")
                save(data)
                if new_count:
                    print(f"[Tracker] {new_count} new videos sent")
                else:
                    print(f"[Tracker] Checked {len(data['channels'])} channels — no new")
        except Exception as e:
            print(f"[Tracker] Loop error: {e}")
        time.sleep(CHECK_MINS * 60)

# start background thread
t = threading.Thread(target=check_loop, daemon=True)
t.start()

# ── API routes ────────────────────────────────────────
def auth(req):
    return req.json.get("pass") == ADMIN_PASS

@app.route("/api/status")
def status():
    data = load()
    return jsonify({
        "channels": len(data["channels"]),
        "chat_id": data.get("chat_id", ""),
        "chat_set": bool(data.get("chat_id")),
        "check_mins": CHECK_MINS
    })

@app.route("/api/channels")
def channels():
    data = load()
    return jsonify(data["channels"])

@app.route("/api/add", methods=["POST"])
def add():
    if not auth(request): return jsonify({"error": "wrong password"}), 401
    inp = request.json.get("channel", "").strip()
    if not inp: return jsonify({"error": "empty"}), 400
    data = load()
    if len(data["channels"]) >= 1000:
        return jsonify({"error": "max 1000 channels"}), 400
    try:
        cid = parse_channel_input(inp)
        if any(c["id"] == cid for c in data["channels"]):
            return jsonify({"error": "already added"}), 400
        name = get_channel_name(cid)
        data["channels"].append({"id": cid, "name": name})
        save(data)
        return jsonify({"ok": True, "id": cid, "name": name})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route("/api/remove", methods=["POST"])
def remove():
    if not auth(request): return jsonify({"error": "wrong password"}), 401
    cid = request.json.get("id", "")
    data = load()
    data["channels"] = [c for c in data["channels"] if c["id"] != cid]
    save(data)
    return jsonify({"ok": True})

@app.route("/api/set_chat", methods=["POST"])
def set_chat():
    if not auth(request): return jsonify({"error": "wrong password"}), 401
    chat_id = request.json.get("chat_id", "").strip()
    data = load()
    data["chat_id"] = chat_id
    save(data)
    tg_send(chat_id, "✅ YT Tracker connected! New video alerts will arrive here.")
    return jsonify({"ok": True})

@app.route("/api/detect_chat", methods=["POST"])
def detect_chat():
    if not auth(request): return jsonify({"error": "wrong password"}), 401
    cid = tg_get_chat_id()
    if cid:
        data = load()
        data["chat_id"] = cid
        save(data)
        return jsonify({"ok": True, "chat_id": cid})
    return jsonify({"error": "No messages found. Send /start to your bot first."}), 404

@app.route("/api/check_now", methods=["POST"])
def check_now_api():
    if not auth(request): return jsonify({"error": "wrong password"}), 401
    data = load()
    if not data.get("chat_id"):
        return jsonify({"error": "Set chat_id first"}), 400
    now = datetime.now(timezone.utc)
    new_count = 0
    cutoff = time.time() - 3600
    data["seen"] = {k:v for k,v in data.get("seen",{}).items() if v > cutoff}
    for ch in data["channels"]:
        try:
            feed = feedparser.parse(f"https://www.youtube.com/feeds/videos.xml?channel_id={ch['id']}")
            for entry in feed.entries:
                pub = entry.get("published_parsed")
                if not pub: continue
                pub_dt = datetime(*pub[:6], tzinfo=timezone.utc)
                age_min = (now - pub_dt).total_seconds() / 60
                if age_min <= 10 and entry.id not in data["seen"]:
                    tg_send(data["chat_id"],
                        f"🎬 <b>New Video!</b>\n📺 {ch['name']}\n📌 {entry.title}\n🔗 {entry.link}\n⏱ {round(age_min)} min ago"
                    )
                    data["seen"][entry.id] = time.time()
                    new_count += 1
        except: pass
    save(data)
    return jsonify({"ok": True, "new": new_count})

@app.route("/api/test_telegram", methods=["POST"])
def test_tg():
    if not auth(request): return jsonify({"error": "wrong password"}), 401
    data = load()
    if not data.get("chat_id"): return jsonify({"error": "No chat_id set"}), 400
    tg_send(data["chat_id"], "✅ Test message from YT Tracker! Everything is working.")
    return jsonify({"ok": True})

@app.route("/", defaults={"path": "index.html"})
@app.route("/<path:path>")
def serve(path):
    return send_from_directory(STATIC_DIR, path)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
