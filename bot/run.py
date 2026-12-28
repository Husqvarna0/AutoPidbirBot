"""AUTO.RIA -> Telegram digest. Runs in GitHub Actions; secrets come from env."""
import json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

RIA = "https://developers.ria.com"
KEY = os.environ["AUTORIA_API_KEY"]
TG = f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}"
USERNAME = os.environ.get("TELEGRAM_USERNAME", "Destabilise_0").lstrip("@").lower()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILTERS = os.path.join(ROOT, "filters.json")
STATE = os.path.join(ROOT, "state", "state.json")
FIRST_RUN_CHECK = int(os.environ.get("FIRST_RUN_CHECK", "5"))
DAYS = int(os.environ.get("DIGEST_DAYS", "3"))
EMPTY = "Нажаль нових об'яв не з'явилося, але наступного разу вони точно будуть"
calls = 0


def http(url, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "autoria-digest-bot"})
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")[:300]
        raise RuntimeError(f"HTTP {e.code} for {url.split('?')[0]}: {body}") from None


def ria(path, params):
    global calls
    calls += 1
    q = [("api_key", KEY)]
    for k, v in params.items():
        if isinstance(v, list):
            v = [x for x in v if x not in ("", None)]
            q += [(f"{k}[{i}]", str(x)) for i, x in enumerate(v)]
        elif v not in ("", None):
            q.append((k, str(v)))
    return http(f"{RIA}{path}?{urllib.parse.urlencode(q)}")


def tg(method, **payload):
    res = http(f"{TG}/{method}", json.dumps(payload).encode())
    if not res.get("ok"):
        raise RuntimeError(f"Telegram {method}: {res}")
    return res["result"]


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def find_chat(state):
    """Chat id of the allowed user, learned from their /start (updates live 24h)."""
    print("bot:", tg("getMe").get("username"))
    updates = tg("getUpdates", timeout=0)
    print("updates:", len(updates), "from:", sorted({str((u.get("message") or {}).get("from", {}).get("username")) for u in updates}))
    for u in updates:
        m = u.get("message") or {}
        user = m.get("from") or {}
        if (user.get("username") or "").lower() == USERNAME:
            state["chat_id"] = m["chat"]["id"]
    return state.get("chat_id")


def search_ids(params):
    ids, page = [], 0
    while True:
        p = dict(params, category_id=params.get("category_id", 1), countpage=100, page=page)
        res = ria("/auto/search", p).get("result", {}).get("search_result", {})
        chunk = [str(i) for i in res.get("ids", [])]
        print(f"  search page {page}: count={res.get('count')} ids={len(chunk)}")
        ids += chunk
        if len(chunk) < 100 or len(ids) >= int(res.get("count", 0)) or page >= 4:
            return ids
        page += 1


def parse_date(s):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone(timedelta(hours=2)))
        except (TypeError, ValueError):
            pass
    return None


LEATHER = ("шкір", "кожа", "кожан", "leather")


def is_leather(info):
    text = json.dumps({k: v for k, v in info.items() if k != "_leather"}, ensure_ascii=False).lower()
    return any(w in text for w in LEATHER)


def esc(s):
    return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def card(info):
    a = info.get("autoData", {})
    title = info.get("title") or f"{info.get('markName','')} {info.get('modelName','')} {a.get('year','')}"
    link = info.get("linkToView", "")
    if link.startswith("/"):
        link = "https://auto.ria.com/uk" + link
    bits = [
        f"💵 <b>${info.get('USD', '?'):,}</b>".replace(",", " ") if isinstance(info.get("USD"), int) else f"💵 {esc(info.get('USD','?'))} $",
        f"📅 {esc(a.get('year'))}",
        f"🛣 {esc(a.get('race'))}" if a.get("race") else "",
        f"⛽ {esc(a.get('fuelName'))}" if a.get("fuelName") else "",
        f"⚙️ {esc(a.get('gearboxName'))}" if a.get("gearboxName") else "",
        f"📍 {esc(info.get('locationCityName'))}" if info.get("locationCityName") else "",
    ]
    text = f"<b>{esc(title)}</b>\n" + " · ".join(b for b in bits if b)
    if info.get("_leather"):
        text += "\n🟤 Шкіряний салон згадано в оголошенні" + f"\n<a href=\"{esc(link)}\">Відкрити на AUTO.RIA</a>"
    photo = (info.get("photoData") or {}).get("seoLinkF") or (info.get("photoData") or {}).get("seoLinkM")
    return text, photo


def send_card(chat, info):
    text, photo = card(info)
    if photo:
        try:
            return tg("sendPhoto", chat_id=chat, photo=photo, caption=text, parse_mode="HTML")
        except RuntimeError as e:
            print("photo failed, sending text:", e)
    tg("sendMessage", chat_id=chat, text=text, parse_mode="HTML", disable_web_page_preview=False)


def preview():
    """Send one card per filter (newest ad), ignoring date/leather; state untouched."""
    state = load(STATE, {})
    chat = state.get("chat_id") or find_chat(state)
    for f in load(FILTERS, {"filters": []}).get("filters", []):
        ids = sorted(search_ids(f.get("params", {})), key=lambda x: int(x) if x.isdigit() else 0, reverse=True)
        tg("sendMessage", chat_id=chat, text=f"🧪 Тест · 🚗 <b>{esc(f.get('name'))}</b>", parse_mode="HTML")
        if ids:
            send_card(chat, ria("/auto/info", {"auto_id": ids[0]}))
    print(f"Preview done, {calls} AUTO.RIA calls")


def main():
    filters = load(FILTERS, {"filters": []}).get("filters", [])
    state = load(STATE, {})
    seen = set(state.get("seen", []))
    chat = find_chat(state)
    if not chat:
        sys.exit(f"@{USERNAME} has not pressed /start in the bot (or it was >24h ago and chat id unknown).")
    since = datetime.now(timezone.utc) - timedelta(days=DAYS)
    lines, total, limited = [], 0, False
    inited = set(state.get("inited", []))
    for f in filters:
        name = f.get("name") or "Фільтр"
        print("filter:", name)
        try:
            ids = [i for i in search_ids(f.get("params", {})) if i not in seen]
        except RuntimeError as e:
            print("  search error:", e)
            lines.append(f"⚠️ {esc(name)}: помилка пошуку ({esc(e)[:120]})")
            continue
        key = json.dumps(f.get("params", {}), sort_keys=True)
        first = key not in inited
        ids.sort(key=lambda x: int(x) if x.isdigit() else 0, reverse=True)  # newest first
        if first:  # baseline: remember existing ads, check only the newest few
            seen.update(ids[FIRST_RUN_CHECK:])
            ids = ids[:FIRST_RUN_CHECK]
        fresh = []
        for i in ids:
            if limited:
                break
            try:
                info = ria("/auto/info", {"auto_id": i})
            except RuntimeError as e:
                if "429" in str(e):
                    limited = True
                    print("  hourly limit hit; rest next run")
                    break
                raise
            seen.add(i)
            d = parse_date(info.get("addDate"))
            info["_leather"] = bool(f.get("leather")) and is_leather(info)
            print(f"  ad {i}: added {info.get('addDate')} leather_mentioned={info['_leather']}")
            if d is None or d >= since:
                fresh.append(info)
        if not limited:
            inited.add(key)
        if fresh:
            tg("sendMessage", chat_id=chat, text=f"🚗 <b>{esc(name)}</b> · нових: {len(fresh)}", parse_mode="HTML")
            for info in fresh:
                send_card(chat, info)
                time.sleep(0.5)
            total += len(fresh)
        else:
            lines.append(f"{esc(name)}: нових немає")
    if limited:
        lines.append("⚠️ Досягнуто погодинний ліміт AUTO.RIA, решту перевірю наступного разу.")
    errors = [l for l in lines if l.startswith("⚠️")]
    if total == 0:
        tg("sendMessage", chat_id=chat, text=EMPTY + ("\n\n" + "\n".join(errors) if errors else ""), parse_mode="HTML")
    elif lines:
        tg("sendMessage", chat_id=chat, text="\n".join(lines), parse_mode="HTML")
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    usage = state.get("usage", {})
    usage[month] = usage.get(month, 0) + calls
    state.update(inited=sorted(inited), seen=sorted(seen)[-5000:], usage=usage, last_run=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=1)
    print(f"Sent {total} ads, {calls} AUTO.RIA calls this run, {usage[month]} this month.")


def inspect(ids):
    for i in ids.split(","):
        info = ria("/auto/info", {"auto_id": i.strip()})
        a = info.get("autoData", {})
        print(f"INSPECT {i}: {info.get('title')} {a.get('year')} ${info.get('USD')} added={info.get('addDate')} "
              f"leather={is_leather(info)} city={info.get('locationCityName')} link={info.get('linkToView')}")
        print("  keys:", sorted(info), "autoData:", sorted(a))
        print("  desc:", str(a.get("description", ""))[:300].replace("\n", " "))


if __name__ == "__main__":
    if os.environ.get("INSPECT_IDS"):
        inspect(os.environ["INSPECT_IDS"]); sys.exit()
    preview() if os.environ.get("PREVIEW") == "true" else main()
