import re, json, threading, asyncio, urllib.parse, traceback
import os, time, hmac, hashlib, datetime, secrets
import html as html_mod
from itertools import zip_longest
import requests, urllib3
import flet as ft

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
try:
    from bs4 import BeautifulSoup
except Exception:
    BeautifulSoup = None

REP = []


def rep(m):
    REP.append(str(m)[:150])
    del REP[:-40]


try:
    from flet_webview_all import FletWebviewAll as WV_CLASS
except Exception as e:
    WV_CLASS = None
    rep("flet_webview_all не импортируется: " + str(e))

SESSION = requests.Session()
SESSION.trust_env = False
VERSION = "v21.9"
UA_MOBILE = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
UA_DESKTOP = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
H_WEB = {"User-Agent": UA_MOBILE}
H_API = {"User-Agent": "TirBrowser/21.9 (https://github.com/hascer12/tir)", "Accept": "application/json"}
STOP_Q = ("когда", "где", "кто", "что", "как", "почему", "сколько", "какой", "какая", "какие", "родился", "возраст", "лет", "такое", "это", "ли", "в", "на", "по", "о")
AD_WORDS = ("реклама", "спонсор", "купить", "скидка", "казино", "ставки", "an.yandex", "doubleclick", "cookie", "войти", "регистрация")
VIDEO_WORDS = ("рутуб", "рутьюб", "rutube", "ютуб", "ютьюб", "youtube", "youtu", "вк видео", "vk video", "vkvideo", "ok.ru", "видео")
# на этих сайтах встроенный блокировщик рекламы не вмешивается (иначе ломаются плееры)
AD_ALLOW = ["youtube.com", "youtu.be", "googlevideo.com", "ytimg.com", "ggpht.com", "youtube-nocookie.com",
            "rutube.ru", "vk.com", "vkvideo.ru", "ok.ru"]
ENGINES = {
    "ddg": ("DuckDuckGo", "https://duckduckgo.com/?q={q}"),
    "google": ("Google", "https://www.google.com/search?q={q}"),
    "bing": ("Bing", "https://www.bing.com/search?q={q}"),
    "yandex": ("Яндекс", "https://yandex.ru/search/?text={q}"),
    "brave": ("Brave Search", "https://search.brave.com/search?q={q}"),
    "startpage": ("Startpage", "https://www.startpage.com/do/search?q={q}"),
    "qwant": ("Qwant", "https://www.qwant.com/?q={q}"),
    "mojeek": ("Mojeek", "https://www.mojeek.com/search?q={q}"),
}
JS_TEST_URL = "https://www.whatismybrowser.com/detect/is-javascript-enabled/"
# video_ext: поисковик внутри Тира только для видеосайтов; web_search: для всех сайтов и запросов
S = {"dark": True, "text": False, "video_ext": True, "web_search": True, "engine": "ddg", "adblock": True, "ua_chrome": False, "yt_chrome": False, "more_src": True}
GHOST = {"on": False}
USERS = []
CUR_USER = {"name": None}
FAILS = {"n": 0, "until": 0.0}
UFAILS = {"n": 0, "until": 0.0}
UNLOCK = {}
ROLE_NAME = {"admin": "Разработчик", "tester": "Тестер", "user": "Пользователь"}
BUILD_SHA = "локально"
BUILD_TIME = "—"
NEW_FEATURES = [
    "👪 Семейные аккаунты: у каждого свой логин и пароль",
    "🧑‍💻 Роли: разработчик видит всё, тестер — почти всё, пользователь — просто браузер",
    "🔒 Код дня для тестера: новое сначала видит только разработчик",
    "🎲 Пароли теперь случайные: их никто не придумывает руками",
]
PAL = {
    True: dict(bg="#0F172A", field="#1E293B", text="#F8FAFC", sub="#94A3B8", link="#60A5FA", btn="#334155", acc="#38BDF8", dim="#64748B"),
    False: dict(bg="#F8FAFC", field="#FFFFFF", text="#0F172A", sub="#475569", link="#2563EB", btn="#E2E8F0", acc="#0284C7", dim="#94A3B8"),
}
HISTORY = ["Европейская норка", "100 долларов", "погода в Москве", "250 * 48"]
VISITED = []
BOOKMARKS = []
TABS = []
_ID = [0]
HOLD = {"page": None, "prefs": None}

# Скрипт: ссылки "в новом окне" открываем в этой же вкладке + встряска для ленивой подгрузки
JS_FIX = ("(function(){try{if(window.__tir){return;}window.__tir=1;"
          "document.addEventListener('click',function(e){var a=e.target&&e.target.closest?e.target.closest('a[target]'):null;"
          "if(a){a.removeAttribute('target');}},true);"
          "window.open=function(u){if(u){location.href=u;}return null;};"
          "window.dispatchEvent(new Event('resize'));window.scrollBy(0,1);"
          "setTimeout(function(){window.scrollBy(0,-1);},60);}catch(x){}})();")


def new_id():
    _ID[0] += 1
    return _ID[0]


def log_versions():
    try:
        import importlib.metadata as md
        for pkg in ("flet", "flet-webview-all"):
            try:
                rep("%s %s" % (pkg, md.version(pkg)))
            except Exception:
                pass
    except Exception:
        pass


def engine_url(q):
    key = S.get("engine", "ddg")
    if key not in ENGINES:
        key = "ddg"
    return ENGINES[key][1].format(q=urllib.parse.quote(q))


def http_get(url, params=None, headers=None, timeout=(3.0, 6.0)):
    try:
        return SESSION.get(url, params=params, headers=headers or H_WEB, timeout=timeout, verify=False)
    except Exception:
        return None


def clean_txt(raw):
    if not raw:
        return ""
    if BeautifulSoup:
        try:
            soup = BeautifulSoup(str(raw), "html.parser")
            for tag in soup(["script", "style", "nav", "footer", "aside"]):
                tag.decompose()
            blocks = " ".join(el.get_text(" ", strip=True) for el in soup.find_all(["h1", "h2", "h3", "p", "li"]))
            t = re.sub(r"\s+", " ", blocks or soup.get_text(" ", strip=True)).strip()
            return " ".join(p for p in re.split(r"(?<=[.!?])\s+", t) if not any(w in p.lower() for w in AD_WORDS)).strip()
        except Exception:
            pass
    return re.sub(r"<[^>]+>", " ", str(raw)).strip()


def city_variants(city):
    # "москве" -> "москва" и т.п. (падежные окончания)
    low = city.strip().lower()
    out = [low]
    for a, b in (("ой", "а"), ("ей", "я"), ("ом", "а"), ("е", "а"), ("у", "а"), ("ы", "а"), ("и", "а"), ("и", "ь"), ("ю", "я"), ("е", "ь"), ("е", "")):
        if low.endswith(a) and len(low) > len(a) + 2:
            v = low[:-len(a)] + b
            if v not in out:
                out.append(v)
    return out


def find_city(city):
    fallback = None
    for v in city_variants(city):
        g = http_get("https://geocoding-api.open-meteo.com/v1/search", params={"name": v, "count": 3, "language": "ru"})
        res = g.json().get("results") if g is not None and g.status_code == 200 else None
        if not res:
            continue
        for r in res:
            if str(r.get("name", "")).lower() == v:
                return r
        if fallback is None:
            fallback = res[0]
    return fallback


def try_weather(q):
    ql = q.lower()
    if not any(w in ql for w in ("погод", "температур", "градус", "прогноз")):
        return ""
    stop = ("какая", "какой", "сегодня", "завтра", "сейчас", "погода", "погоду", "в", "во", "на", "прогноз", "температура")
    city = " ".join(w for w in re.sub(r"[^\w\s-]", " ", ql).split() if w not in stop and len(w) > 2) or "Москва"
    loc = find_city(city)
    if not loc:
        return ""
    w = http_get("https://api.open-meteo.com/v1/forecast", params={"latitude": loc.get("latitude"), "longitude": loc.get("longitude"), "current_weather": "true"})
    cw = w.json().get("current_weather") if w is not None and w.status_code == 200 else None
    if not cw:
        return ""
    t, code = cw.get("temperature"), cw.get("weathercode", 0)
    sky = "Ясно" if code == 0 else ("Облачно" if code < 4 else ("Туман" if code < 50 else ("Осадки" if code < 70 else "Снег")))
    return f"Погода ({loc.get('name', city)}): {t}°C, {sky}, ветер {cw.get('windspeed')} км/ч"


def try_smart_tools(q):
    ql = q.lower()
    cur = "EUR" if re.search(r"евр|eur", ql) else "CNY" if re.search(r"юан|cny", ql) else "USD" if re.search(r"дол|usd|сша", ql) else ""
    if not cur or not re.search(r"\d|курс", ql):
        return ""
    m = re.search(r"\d+(?:[.,]\d+)?", ql)
    amt = float(m.group().replace(",", ".")) if m else 1.0
    r = http_get("https://open.er-api.com/v6/latest/" + cur)
    val = float(r.json().get("rates", {}).get("RUB", 0)) if r is not None and r.status_code == 200 else 0
    return f"{amt} {cur} = {round(amt * val, 2)} RUB (курс {round(val, 2)})" if val else ""


def try_math(q):
    expr = q.lower().replace("=", "").replace(",", ".").replace("х", "*").replace("x", "*").replace(":", "/").strip()
    if expr and re.fullmatch(r"[0-9+\-*/().\s]+", expr) and any(op in expr for op in "+-*/"):
        try:
            res = eval(expr, {"__builtins__": None}, {})
            return "Ответ: " + str(int(res) if isinstance(res, float) and res.is_integer() else res)
        except Exception:
            pass
    return ""


def quick_answer(q):
    return try_math(q) or try_smart_tools(q) or try_weather(q)


def is_video_query(q):
    ql = q.lower()
    return any(w in ql for w in VIDEO_WORDS)


def extract_topic(q):
    words = [w for w in re.sub(r"[^\w\s-]", " ", q.lower()).split() if w not in STOP_Q and len(w) > 1]
    return " ".join(words).strip() if words else q


def get_domain(url):
    return urllib.parse.urlparse(url).netloc or url[:30]


def is_youtube(url):
    d = get_domain(url).lower().split(":")[0]
    return d == "youtu.be" or d.endswith(".youtu.be") or d == "youtube.com" or d.endswith(".youtube.com")


async def open_chrome_tab(url):
    # вкладка Chrome поверх Тира (Chrome Custom Tabs): настоящий Chrome со своим входом и куками
    try:
        await ft.UrlLauncher().launch_url(url, mode=ft.LaunchMode.IN_APP_BROWSER_VIEW)
    except Exception as ex:
        rep("Вкладка Chrome: " + str(ex)[:80])


def wiki_summary(q, out):
    try:
        r = http_get("https://ru.wikipedia.org/w/api.php", params={"action": "opensearch", "search": extract_topic(q), "limit": 1, "namespace": 0, "format": "json", "utf8": 1}, headers=H_API)
        data = r.json() if r is not None and r.status_code == 200 else []
        title = data[1][0] if len(data) > 1 and data[1] else None
        if not title:
            return
        r2 = http_get("https://ru.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title), headers=H_API)
        j = r2.json() if r2 is not None and r2.status_code == 200 else {}
        ext = str(j.get("extract", "")).strip()
        if len(ext) > 30:
            out["answer"], out["title"] = ext, title
    except Exception as e:
        rep("Вики-ответ: " + str(e)[:50])


def wiki_search_cards(q, out_list):
    try:
        r = http_get("https://ru.wikipedia.org/w/api.php", params={"action": "query", "list": "search", "srsearch": extract_topic(q), "srlimit": 8, "format": "json", "utf8": 1}, headers=H_API)
        items = r.json().get("query", {}).get("search", []) if r is not None and r.status_code == 200 else []
        for w in items:
            wt, ws = w.get("title", ""), clean_txt(w.get("snippet", ""))
            out_list.append({"src": "Википедия", "url": "https://ru.wikipedia.org/wiki/" + urllib.parse.quote(wt), "title": wt, "snip": ws})
        rep("Вики: %d (ответ %s)" % (len(out_list), "нет" if r is None else r.status_code))
    except Exception as e:
        rep("Вики: " + str(e)[:50])


def ddg_instant(q, out_list, ans):
    # официальный открытый API DuckDuckGo Instant Answer (без разбора чужих страниц)
    try:
        r = http_get("https://api.duckduckgo.com/", params={"q": q, "format": "json", "no_html": 1, "skip_disambig": 1, "t": "tirbrowser"}, headers=H_API)
        j = r.json() if r is not None and r.status_code == 200 else {}
        ab = str(j.get("AbstractText") or "").strip()
        if len(ab) > 30:
            ans["ddg"] = ab
        flat = []
        for t in (j.get("RelatedTopics") or []):
            if isinstance(t, dict) and "Topics" in t:
                flat.extend(t.get("Topics") or [])
            else:
                flat.append(t)
        for t in flat:
            if len(out_list) >= 5:
                break
            if isinstance(t, dict) and t.get("FirstURL") and t.get("Text"):
                txt = str(t["Text"])
                out_list.append({"src": "DuckDuckGo", "url": t["FirstURL"], "title": txt.split(" - ")[0][:60], "snip": txt})
        rep("DuckDuckGo: %d" % len(out_list))
    except Exception as e:
        rep("DuckDuckGo: " + str(e)[:50])


def wiki_api_cards(domain, src, q, out_list, limit=4):
    # поиск через открытый API проектов Викимедиа (например, Викисловарь)
    try:
        r = http_get("https://%s/w/api.php" % domain, params={"action": "query", "list": "search", "srsearch": extract_topic(q), "srlimit": limit, "format": "json", "utf8": 1}, headers=H_API)
        items = r.json().get("query", {}).get("search", []) if r is not None and r.status_code == 200 else []
        for w in items:
            wt = w.get("title", "")
            out_list.append({"src": src, "url": "https://%s/wiki/%s" % (domain, urllib.parse.quote(wt)), "title": wt, "snip": clean_txt(w.get("snippet", ""))})
    except Exception as e:
        rep(src + ": " + str(e)[:50])


def wikidata_cards(q, out_list):
    # Викиданные: короткие описания сущностей
    try:
        r = http_get("https://www.wikidata.org/w/api.php", params={"action": "wbsearchentities", "search": extract_topic(q), "language": "ru", "uselang": "ru", "format": "json", "limit": 3}, headers=H_API)
        for it in (r.json().get("search", []) if r is not None and r.status_code == 200 else []):
            if it.get("id"):
                out_list.append({"src": "Викиданные", "url": "https://www.wikidata.org/wiki/" + it["id"], "title": str(it.get("label") or it["id"])[:60], "snip": str(it.get("description") or "")})
    except Exception as e:
        rep("Викиданные: " + str(e)[:50])


def books_cards(q, out_list):
    # Open Library: книги
    try:
        r = http_get("https://openlibrary.org/search.json", params={"q": extract_topic(q), "limit": 4, "fields": "key,title,author_name,first_publish_year"}, headers=H_API)
        for d in (r.json().get("docs", []) if r is not None and r.status_code == 200 else [])[:4]:
            if d.get("key") and d.get("title"):
                who = ", ".join(d.get("author_name") or [])[:60]
                year = d.get("first_publish_year") or ""
                out_list.append({"src": "Open Library", "url": "https://openlibrary.org" + d["key"], "title": str(d["title"])[:60], "snip": ("%s %s" % (who, year)).strip()})
    except Exception as e:
        rep("Open Library: " + str(e)[:50])


def stack_cards(q, out_list):
    # Stack Exchange: вопросы по программированию
    try:
        r = http_get("https://api.stackexchange.com/2.3/search/advanced", params={"order": "desc", "sort": "relevance", "q": q, "site": "stackoverflow", "pagesize": 4}, headers=H_API)
        for it in (r.json().get("items", []) if r is not None and r.status_code == 200 else [])[:4]:
            if it.get("link") and it.get("title"):
                out_list.append({"src": "Stack Overflow", "url": it["link"], "title": html_mod.unescape(str(it["title"]))[:60], "snip": "Ответов: %s" % it.get("answer_count", 0)})
    except Exception as e:
        rep("Stack Overflow: " + str(e)[:50])


def search_cards(q):
    # блокирующая часть: выполняется в отдельном потоке. Только открытые API (без разбора чужих страниц)
    ans, cw, dd, wk, wd, bk, so = {}, [], [], [], [], [], []
    jobs = [lambda: wiki_summary(q, ans), lambda: wiki_search_cards(q, cw), lambda: ddg_instant(q, dd, ans)]
    if S.get("more_src"):
        jobs += [lambda: wiki_api_cards("ru.wiktionary.org", "Викисловарь", q, wk),
                 lambda: wikidata_cards(q, wd), lambda: books_cards(q, bk), lambda: stack_cards(q, so)]
    ts = [threading.Thread(target=j, daemon=True) for j in jobs]
    for t in ts:
        t.start()
    for t in ts:
        t.join(9.0)
    mixed, seen = [], set()
    for grp in zip_longest(cw, dd, wk, wd, bk, so):
        for v in grp:
            if v and v["url"] not in seen:
                seen.add(v["url"])
                mixed.append(v)
    return {"answer": ans.get("answer") or ans.get("ddg", ""), "mixed": mixed[:16]}


def load_page_text(url):
    r = http_get(url, headers=H_WEB, timeout=(4.0, 10.0))
    if r is None:
        return "Не удалось загрузить страницу (нет связи или сайт не отвечает)."
    try:
        r.encoding = r.apparent_encoding
    except Exception:
        pass
    plain = clean_txt(r.text)
    return plain[:8000] if len(plain) > 60 else "Текст скрыт сайтом от прямого чтения."


STOP_W = set("""этот этого этом этой этих этим эти того тому свой свою своей своих всех всего всем между через после перед более менее очень можно нужно только также если чтобы когда пока даже ещё уже были было была будет будут быть есть стал стала стали него неё них нам вам нас вас них которые который которая которое которой которых которым этому какой какая какие как так там тут здесь потому поэтому однако тоже себя себе при для без про под над или либо что это вот
that this with from have your they will about there what which their been were would also than then them these those into more most some such only over just like when where while your you are the and for not but can has had its our out all any one two""".split())


def summarize_text(text, n=5):
    # локальная «суть страницы»: выбираем самые важные предложения по частоте слов. Ничего никуда не отправляется
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) < 200:
        return None
    sents = [x.strip() for x in re.split(r"(?<=[.!?…])\s+", text) if 40 <= len(x.strip()) <= 400]
    if not sents:
        return None
    from collections import Counter
    freq = Counter(w for w in re.findall(r"[a-zа-яё]{4,}", text.lower()) if w not in STOP_W)
    if not freq:
        return None
    scored = []
    for i, snt in enumerate(sents):
        ws = [w for w in re.findall(r"[a-zа-яё]{4,}", snt.lower()) if w not in STOP_W]
        if len(ws) < 4:
            continue
        sc = sum(freq[w] for w in ws) / (len(ws) ** 0.6)
        if i < 10:
            sc *= 1.15
        scored.append((sc, i, snt))
    scored.sort(reverse=True)
    pick, seen = [], []
    for sc, i, snt in scored:
        key = set(re.findall(r"[a-zа-яё]{4,}", snt.lower()))
        if any(len(key & k) > 0.6 * max(1, min(len(key), len(k))) for k in seen):
            continue
        seen.append(key)
        pick.append((i, snt))
        if len(pick) >= n:
            break
    pick.sort()
    total = len(re.findall(r"\w+", text))
    return {"points": [x[1] for x in pick], "keys": [w for w, _ in freq.most_common(8)], "words": total, "minutes": max(1, round(total / 180))}


# ---------- Семейные аккаунты: логин+пароль, роли, код дня для новинок ----------
ALPH = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
PW_ITERS = 200000


def pw_hash(password, salt_hex):
    return hashlib.pbkdf2_hmac("sha256", (password or "").encode("utf-8"), bytes.fromhex(salt_hex), PW_ITERS, 24).hex()


def make_user_entry(username, display, password, role):
    salt = os.urandom(16).hex()
    return {"u": username.strip().lower(), "disp": (display or username).strip()[:30], "salt": salt, "hash": pw_hash(password, salt), "role": role}


def find_user(username):
    uu = (username or "").strip().lower()
    for u in USERS:
        if u["u"] == uu:
            return u
    return None


def check_password(entry, password):
    if not entry:
        return False
    try:
        return hmac.compare_digest(pw_hash(password, entry["salt"]), entry["hash"])
    except Exception:
        return False


def valid_username(u):
    return bool(re.fullmatch(r"[a-zа-яё0-9_]{2,20}", (u or "").strip().lower()))


def admin_count():
    return sum(1 for u in USERS if u["role"] == "admin")


def cur_entry():
    return find_user(CUR_USER["name"]) if CUR_USER["name"] else None


def cur_role():
    e = cur_entry()
    return e["role"] if e else None


# код дня: разработчик один раз придумывает фразу, сама фраза нигде не хранится,
# приложение запоминает только производный ключ, а код на сегодня считает по нему заново
def unlock_make_key(phrase):
    return hashlib.pbkdf2_hmac("sha256", (phrase or "").encode("utf-8"), b"tir-unlock-v1", 100000, 32).hex()


def unlock_day_code(key_hex, day):
    mac = hmac.new(bytes.fromhex(key_hex), ("tir-unlock|" + day.isoformat()).encode(), hashlib.sha256).digest()
    n = int.from_bytes(mac[:8], "big")
    out = ""
    for _ in range(10):
        out += ALPH[n & 31]
        n >>= 5
    return out[:5] + "-" + out[5:]


def unlock_norm_code(c):
    c = re.sub(r"[\s-]", "", str(c or "").upper()).replace("O", "0").replace("I", "1").replace("L", "1")
    return c[:5] + "-" + c[5:]


def unlock_check(key_hex, code):
    try:
        return hmac.compare_digest(unlock_norm_code(code), unlock_day_code(key_hex, datetime.date.today()))
    except Exception:
        return False


def gen_password():
    # случайный, бессмысленный, но произносимый пароль: 3 слога + 3 цифры
    cons, vow = "bcdfghjklmnpqrstvwxyz", "aeiou"
    syl = lambda: secrets.choice(cons) + secrets.choice(vow)
    word = "".join(syl() for _ in range(3))
    digits = "".join(secrets.choice("0123456789") for _ in range(3))
    return word + "-" + digits


def make_webview(url, on_start, on_end, on_err, on_progress, desktop=False):
    if WV_CLASS is None:
        rep("WebView: пакета нет")
        return None
    try:
        return WV_CLASS(
            url=url, expand=True, javascript_enabled=True,
            user_agent=(UA_DESKTOP if desktop else (UA_MOBILE if S.get("ua_chrome") else None)),
            ad_block_enabled=bool(S.get("adblock")), ad_block_allowed_domains=AD_ALLOW,
            on_page_started=on_start, on_page_finished=on_end,
            on_web_resource_error=on_err, on_progress=on_progress)
    except Exception as e:
        rep("WebView: " + str(e)[:90])
    try:
        return WV_CLASS(url=url, expand=True)
    except Exception as e:
        rep("WebView (простой): " + str(e)[:90])
    return None


def P(k):
    return PAL[S["dark"]].get(k, k)


async def load_users():
    try:
        raw = await HOLD["prefs"].get("tir_users_v1")
        USERS[:] = json.loads(raw or "[]")
    except Exception as e:
        rep("load_users: " + str(e)[:60])


async def save_users():
    try:
        await HOLD["prefs"].set("tir_users_v1", json.dumps(USERS))
    except Exception as e:
        rep("save_users: " + str(e)[:60])


async def load_unlock():
    try:
        raw = await HOLD["prefs"].get("tir_unlock_v1")
        UNLOCK.clear()
        UNLOCK.update(json.loads(raw or "{}"))
    except Exception as e:
        rep("load_unlock: " + str(e)[:60])


async def save_unlock():
    try:
        await HOLD["prefs"].set("tir_unlock_v1", json.dumps(UNLOCK))
    except Exception as e:
        rep("save_unlock: " + str(e)[:60])


def default_S():
    return {"dark": True, "text": False, "video_ext": True, "web_search": True, "engine": "ddg",
            "adblock": True, "ua_chrome": False, "yt_chrome": False, "more_src": True}


async def load_user_data(username):
    try:
        raw = await HOLD["prefs"].get("tir_udata_" + username)
        d = json.loads(raw or "{}")
    except Exception as e:
        rep("load_user_data: " + str(e)[:60])
        d = {}
    S.clear()
    S.update(default_S())
    S.update(d.get("S", {}))
    HISTORY[:] = d.get("H", ["Европейская норка", "100 долларов", "погода в Москве", "250 * 48"])
    VISITED[:] = d.get("V", [])
    BOOKMARKS[:] = d.get("B", [])
    TABS[:] = [dict(id=new_id(), title=str(t)[:40], url=u, sub=get_domain(u), wv=None, desktop=False) for t, u in d.get("T", [])[:60]]


async def save_user_data(username):
    if not username:
        return
    try:
        await HOLD["prefs"].set("tir_udata_" + username, json.dumps({
            "S": S, "H": HISTORY[:12], "V": VISITED[:50], "B": BOOKMARKS[:100],
            "T": [[t["title"], t["url"]] for t in TABS[:60] if not t.get("ghost")]}))
    except Exception as e:
        rep("save_user_data: " + str(e)[:60])


async def _save_cur_user_data():
    await save_user_data(CUR_USER["name"])


def save_state(page=None):
    try:
        HOLD["page"].run_task(_save_cur_user_data)
    except Exception as e:
        rep("save_state (запуск): " + str(e)[:60])


def T(text, c="text", size=13, **kw):
    return ft.Text(text, color=P(c), size=size, **kw)


def BTN(text, on_click, bg="btn", c="text", **kw):
    return ft.Button(content=text, on_click=on_click, style=ft.ButtonStyle(bgcolor=P(bg), color=P(c)), **kw)


def show_auth(page: ft.Page):
    page.title = "Браузер Тир " + VERSION
    page.bgcolor = P("bg")
    page.theme_mode = ft.ThemeMode.DARK if S.get("dark", True) else ft.ThemeMode.LIGHT
    page.padding = ft.Padding.only(left=18, top=56, right=18, bottom=18)
    del page.views[1:]
    page.controls.clear()
    msg = ft.Text("", size=13, color="#F87171")

    def say(text, ok=False):
        msg.value = text
        msg.color = P("acc") if ok else "#F87171"
        page.update()

    async def finish_login(entry):
        CUR_USER["name"] = entry["u"]
        await load_user_data(entry["u"])
        page.controls.clear()
        build_ui(page)

    async def do_copy_pwd(pwd):
        try:
            await ft.Clipboard().set(pwd)
        except Exception:
            pass

    def make_copy_handler(pwd):
        async def h(e=None):
            await do_copy_pwd(pwd)
        return h

    def show_new_password_screen(entry, pwd):
        page.controls.clear()
        page.add(ft.Column([
            T("🎯 Tir " + VERSION, "text", 20, weight=ft.FontWeight.BOLD),
            T("Аккаунт создан. Пароль случайный и показывается только сейчас — сохрани его, потом его нигде не будет видно.", "sub", 13),
            ft.Container(content=T(pwd, "acc", 24, weight=ft.FontWeight.BOLD, selectable=True), padding=18, bgcolor=P("field"), border_radius=14),
            ft.Row([BTN("📋 Копировать", lambda e: page.run_task(make_copy_handler(pwd)), "btn", "text"),
                    BTN("Я сохранил — войти", lambda e: page.run_task(lambda: finish_login(entry)), "#3B82F6", "#FFFFFF")]),
        ], spacing=16, scroll=ft.ScrollMode.AUTO, expand=True))
        page.update()

    if not USERS:
        disp = ft.TextField(label="Твоё имя", color=P("text"), border_color=P("dim"))
        uname = ft.TextField(label="Логин (латиница/цифры, без пробелов)", color=P("text"), border_color=P("dim"))
        busy = ft.ProgressRing(width=20, height=20, visible=False, color=P("acc"))

        async def do_setup(e=None):
            d, u = (disp.value or "").strip(), (uname.value or "").strip()
            if not d:
                say("Введи своё имя")
                return
            if not valid_username(u):
                say("Логин: латиница, цифры, _, от 2 до 20 символов")
                return
            busy.visible = True
            page.update()
            pwd = gen_password()
            entry = await asyncio.to_thread(make_user_entry, u, d, pwd, "admin")
            busy.visible = False
            USERS.append(entry)
            await save_users()
            show_new_password_screen(entry, pwd)

        page.add(ft.Column([
            T("🎯 Tir " + VERSION, "text", 20, weight=ft.FontWeight.BOLD),
            T("Это первый запуск. Создай свой аккаунт разработчика — пароль сгенерируется сам. Остальных членов семьи ты добавишь потом в Настройках.", "sub", 13),
            disp, uname, msg,
            ft.Row([busy, BTN("Создать аккаунт разработчика", lambda e: page.run_task(do_setup), "#3B82F6", "#FFFFFF")]),
        ], spacing=12, scroll=ft.ScrollMode.AUTO, expand=True))
        page.update()
        return

    uname = ft.TextField(label="Логин", color=P("text"), border_color=P("dim"))
    pw = ft.TextField(label="Пароль", password=True, can_reveal_password=True, color=P("text"), border_color=P("dim"))
    busy = ft.ProgressRing(width=20, height=20, visible=False, color=P("acc"))

    async def do_login(e=None):
        now = time.time()
        if FAILS["until"] > now:
            say("Слишком много попыток. Подожди %d мин" % (int((FAILS["until"] - now) // 60) + 1))
            return
        entry = find_user(uname.value or "")
        busy.visible = True
        page.update()
        ok = await asyncio.to_thread(check_password, entry, pw.value or "")
        busy.visible = False
        if ok:
            FAILS["n"] = 0
            await finish_login(entry)
        else:
            FAILS["n"] += 1
            if FAILS["n"] >= 5:
                FAILS["n"], FAILS["until"] = 0, now + 300
                say("5 неверных попыток подряд. Вход закрыт на 5 минут")
            else:
                say("Неверный логин или пароль")

    uname.on_submit = lambda e: page.run_task(do_login)
    pw.on_submit = lambda e: page.run_task(do_login)

    page.add(ft.Column([
        T("🎯 Tir " + VERSION, "text", 20, weight=ft.FontWeight.BOLD),
        T("Войди в свой аккаунт", "sub", 13),
        uname, pw, msg,
        ft.Row([busy, BTN("Войти", lambda e: page.run_task(do_login), "#3B82F6", "#FFFFFF")]),
    ], spacing=12, scroll=ft.ScrollMode.AUTO, expand=True))
    page.update()


def build_ui(page: ft.Page):
    page.title = "Браузер Тир " + VERSION
    page.bgcolor = P("bg")
    page.theme_mode = ft.ThemeMode.DARK if S["dark"] else ft.ThemeMode.LIGHT
    page.padding = ft.Padding.only(left=10, top=36, right=10, bottom=10)
    del page.views[1:]
    cur = {"url": "", "title": "", "wv": None, "text_loaded": False, "tab": None, "tabs_view": None, "addr_focus": False}
    if S.get("engine") not in ENGINES:
        S["engine"] = "ddg"

    ent = ft.TextField(label="Запрос", bgcolor=P("field"), color=P("text"), border_color=P("dim"), focused_border_color="#3B82F6", expand=True, on_submit=lambda e: page.run_task(run_search))
    spinner = ft.ProgressRing(width=24, height=24, color=P("acc"), visible=False)
    status = T("Готов", "sub")
    results = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=8)
    chip = ft.Row([], wrap=True, spacing=8)
    bm_row = ft.Row([], wrap=True, spacing=8)
    count_btn = ft.OutlinedButton(content=str(len(TABS)), on_click=lambda e: open_tabs(), style=ft.ButtonStyle(color=P("text")))
    ghost_btn = ft.IconButton(icon=ft.Icons.VISIBILITY_OFF, icon_color=(P("acc") if GHOST["on"] else P("sub")),
                              tooltip="Призрак: ничего не запоминать", on_click=lambda e: page.run_task(toggle_ghost))

    async def search_click(e=None):
        await run_search()

    page.add(ft.Column([
        ft.Row([T("🎯 Tir " + VERSION, "text", 16, weight=ft.FontWeight.BOLD, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                T((cur_entry() or {}).get("disp", "")[:10], "sub", 12),
                count_btn,
                ghost_btn,
                ft.IconButton(icon=ft.Icons.SETTINGS, icon_color=P("sub"), on_click=lambda e: open_settings())]),
        ft.Row([ent, BTN("НАЙТИ", search_click, "#3B82F6", "#FFFFFF")]),
        ft.Row([BTN("🌍 Везде: 5 поисковиков сразу", lambda e: page.run_task(search_all), "btn", "acc")]),
        chip, bm_row, ft.Row([spinner, status], spacing=8), results,
    ], expand=True))

    # ---------- панель браузера (как в Chrome) ----------
    r_spinner = ft.ProgressRing(width=20, height=20, color=P("acc"), visible=False)
    r_body = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=10)
    r_wrap = ft.Container(content=r_body, expand=True, visible=False, padding=ft.Padding.only(left=12, right=12, top=12, bottom=12))
    web_holder = ft.Container(expand=True)
    progress = ft.ProgressBar(value=0, height=3, color=P("acc"), bgcolor=P("field"), visible=False)

    async def addr_submit(e=None):
        navigate(addr.value or "")

    def addr_focus(e=None):
        cur["addr_focus"] = True

    def addr_blur(e=None):
        cur["addr_focus"] = False

    addr = ft.TextField(
        value="", dense=True, text_size=13, border_radius=20, bgcolor=P("bg"), color=P("text"),
        border_color=P("dim"), focused_border_color="#3B82F6", expand=True,
        content_padding=ft.Padding.symmetric(horizontal=12, vertical=6),
        on_submit=addr_submit, on_focus=addr_focus, on_blur=addr_blur)
    reader_cnt = ft.TextButton(content=str(len(TABS)), style=ft.ButtonStyle(color=P("text")), on_click=lambda e: open_tabs())
    toolbar = ft.Container(
        content=ft.Row([
            ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_size=20, icon_color=P("text"), on_click=lambda e: page.run_task(smart_back)),
            ft.IconButton(icon=ft.Icons.ARROW_FORWARD, icon_size=20, icon_color=P("text"), on_click=lambda e: page.run_task(web_forward)),
            ft.IconButton(icon=ft.Icons.REFRESH, icon_size=20, icon_color=P("text"), on_click=lambda e: web_reload()),
            addr, reader_cnt,
            ft.IconButton(icon=ft.Icons.MORE_VERT, icon_size=20, icon_color=P("text"), on_click=lambda e: open_menu()),
        ], spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        bgcolor=P("field"), padding=ft.Padding.symmetric(horizontal=2, vertical=2))
    reader_view = ft.View(
        route="/reader",
        controls=[ft.SafeArea(content=ft.Column([
            toolbar, progress,
            ft.Stack(controls=[web_holder, r_wrap, ft.Container(content=r_spinner, left=12, top=12)], expand=True)],
            spacing=0, expand=True), expand=True)],
        padding=0, bgcolor=P("bg"))

    def snack(text):
        try:
            page.show_dialog(ft.SnackBar(content=ft.Text(text)))
        except Exception:
            pass

    def refresh_count():
        count_btn.content = str(len(TABS))
        reader_cnt.content = str(len(TABS))
        page.update()

    def track(url):
        t = cur["tab"]
        if isinstance(url, str) and url.startswith("http") and t is not None:
            t["url"] = url
            t["sub"] = get_domain(url)
            cur["url"] = url
            if not cur["addr_focus"]:
                addr.value = url

    def on_start(e):
        track(getattr(e, "url", None))
        r_spinner.visible = True
        page.update()

    def on_progress(e):
        p = getattr(e, "progress", 100)
        progress.value = max(0.0, min(1.0, p / 100.0))
        progress.visible = p < 100
        page.update()

    def on_err(e):
        rep("Ошибка загрузки: %s %s" % (getattr(e, "error_code", ""), str(getattr(e, "description", ""))[:80]))

    async def on_end(e):
        r_spinner.visible = False
        progress.visible = False
        page.update()
        wv = cur["wv"]
        tab = cur["tab"]
        if wv is None:
            return
        try:
            await wv.run_javascript(JS_FIX)
        except Exception as ex:
            rep("JS-вставка: " + str(ex)[:60])
        try:
            res = await wv.run_javascript_returning_result("document.title")
            if isinstance(res, str):
                try:
                    res = json.loads(res) if res[:1] == '"' else res
                except Exception:
                    pass
            if isinstance(res, str) and res.strip() and tab is not None and tab is cur["tab"]:
                tab["title"] = res.strip()[:40]
        except Exception:
            pass

    async def open_external(e=None):
        try:
            if cur["url"]:
                await ft.UrlLauncher().launch_url(cur["url"])
        except Exception as ex:
            rep("Внешний браузер: " + str(ex)[:80])

    async def open_chrome_current(e=None):
        if cur["url"]:
            await open_chrome_tab(cur["url"])

    async def smart_back(e=None):
        wv = cur["wv"]
        try:
            if wv is not None and await wv.can_go_back():
                await wv.go_back()
                return
        except Exception as ex:
            rep("Назад: " + str(ex)[:60])
        hide_reader()

    async def web_forward(e=None):
        try:
            if cur["wv"] is not None:
                await cur["wv"].go_forward()
        except Exception as ex:
            rep("Вперёд: " + str(ex)[:60])

    def web_reload(e=None):
        if cur["tab"] is not None:
            activate(cur["tab"])

    def set_mode(m):
        web_holder.visible = (m == "web")
        r_wrap.visible = (m == "text")
        page.update()

    async def load_text_async():
        if cur["text_loaded"]:
            return
        cur["text_loaded"] = True
        url = cur["url"]
        r_body.controls.clear()
        r_body.controls.append(T("Загружаем текст страницы...", "sub"))
        r_spinner.visible = True
        page.update()
        try:
            body = await asyncio.to_thread(load_page_text, url)
        except Exception as ex:
            body = "Ошибка загрузки: " + str(ex)
        r_body.controls.clear()
        r_body.controls.append(T(body, "text", 14, selectable=True))
        r_spinner.visible = False
        page.update()

    async def show_text(e=None):
        if not cur["url"]:
            return
        set_mode("text")
        await load_text_async()

    async def show_summary(e=None):
        if cur["tab"] is None or not cur["url"]:
            return
        set_mode("text")
        r_body.controls.clear()
        r_body.controls.append(T("Читаю страницу...", "sub"))
        r_spinner.visible = True
        page.update()
        txt = ""
        wv = cur["wv"]
        if wv is not None:
            try:
                res = await wv.run_javascript_returning_result("document.body ? document.body.innerText : ''")
                if isinstance(res, str) and res[:1] == '"':
                    try:
                        res = json.loads(res)
                    except Exception:
                        pass
                txt = res if isinstance(res, str) else ""
            except Exception as ex:
                rep("Суть: " + str(ex)[:60])
        if len(txt) < 200:
            txt = await asyncio.to_thread(load_page_text, cur["url"])
        data = await asyncio.to_thread(summarize_text, txt[:60000])
        r_body.controls.clear()
        r_body.controls.append(T("📝 Суть страницы", "acc", 18, weight=ft.FontWeight.BOLD))
        if not data:
            r_body.controls.append(T("Мало текста для выжимки. Открой статью или длинную страницу.", "sub", 14))
        else:
            r_body.controls.append(T("~%d мин чтения  •  %d слов" % (data["minutes"], data["words"]), "sub", 12))
            r_body.controls.append(T("🔑 " + ", ".join(data["keys"]), "link", 13))
            for pnt in data["points"]:
                r_body.controls.append(T("• " + pnt, "text", 14, selectable=True))
            r_body.controls.append(T("Считается прямо на телефоне, текст страницы никуда не отправляется.", "dim", 10))
        if wv is not None:
            r_body.controls.append(BTN("🌐 Вернуться к сайту", lambda e: set_mode("web"), "#3B82F6", "#FFFFFF"))
        r_spinner.visible = False
        page.update()

    def activate(tab):
        old = cur["tab"]
        if old is not None and old is not tab:
            old["wv"] = None
        cur.update(tab=tab, url=tab["url"], title=tab["title"], text_loaded=False)
        addr.value = tab["url"]
        progress.visible = False
        wv = None if S["text"] else make_webview(tab["url"], on_start, on_end, on_err, on_progress, tab.get("desktop", False))
        tab["wv"] = wv
        cur["wv"] = wv
        r_body.controls.clear()
        web_holder.content = wv
        if reader_view not in page.views:
            page.views.append(reader_view)
        if wv is not None:
            r_spinner.visible = True
            set_mode("web")
        else:
            set_mode("text")
            page.run_task(load_text_async)

    def hide_reader():
        t = cur["tab"]
        if t is not None:
            t["wv"] = None
        web_holder.content = None
        cur.update(tab=None, wv=None, tabs_view=None)
        save_state()
        del page.views[1:]
        page.update()

    async def new_tab_focus(e=None):
        hide_reader()
        try:
            await ent.focus()
        except Exception:
            pass

    def close_current(e=None):
        t = cur["tab"]
        if t in TABS:
            TABS.remove(t)
        cur["tab"] = None
        hide_reader()
        refresh_count()

    def navigate(text):
        text = (text or "").strip()
        if not text:
            return
        if text.startswith(("http://", "https://")):
            url = text
        elif "." in text and " " not in text:
            url = "https://" + text
        else:
            url = engine_url(text)
        t = cur["tab"]
        if S.get("yt_chrome") and is_youtube(url):
            page.run_task(open_chrome_tab, url)
            return
        if t is None:
            open_link(url)
            return
        t["url"] = url
        t["sub"] = get_domain(url)
        save_state()
        activate(t)

    def open_link(url, title="", record=True):
        if not url.startswith("http"):
            url = "https://" + url
        if S.get("yt_chrome") and is_youtube(url):
            page.run_task(open_chrome_tab, url)
            return
        if record and not GHOST["on"]:
            VISITED[:] = [v for v in VISITED if v[1] != url]
            VISITED.insert(0, [(title or get_domain(url))[:60], url])
            del VISITED[50:]
        for t in TABS:
            if t["url"] == url:
                save_state()
                activate(t)
                return
        tab = dict(id=new_id(), title=(title or get_domain(url))[:40], url=url, sub=get_domain(url), wv=None, desktop=False, ghost=GHOST["on"])
        TABS.append(tab)
        while len(TABS) > 60:
            if TABS[0] is not cur["tab"]:
                TABS.pop(0)
            else:
                TABS.pop(1)
        save_state()
        refresh_count()
        activate(tab)

    # ---------- закладки, копирование, поиск на странице ----------
    def update_bm():
        bm_row.controls.clear()
        for t, u in BOOKMARKS[:6]:
            bm_row.controls.append(BTN("⭐ " + t[:14], (lambda uu=u, tt=t: (lambda e: open_link(uu, tt)))(), "field", "text"))
        page.update()

    def add_bookmark(e=None):
        t = cur["tab"]
        if t is None:
            return
        if not any(b[1] == t["url"] for b in BOOKMARKS):
            BOOKMARKS.insert(0, [t["title"][:40], t["url"]])
            save_state()
            update_bm()
        snack("Добавлено в закладки")

    async def copy_link(e=None):
        try:
            if cur["url"]:
                await ft.Clipboard().set(cur["url"])
                snack("Ссылка скопирована")
        except Exception as ex:
            rep("Копирование: " + str(ex)[:60])

    async def share_link(e=None):
        try:
            if cur["url"]:
                await ft.Share().share_text(cur["url"])
        except Exception as ex:
            rep("Поделиться: " + str(ex)[:60])

    def toggle_desktop(e=None):
        t = cur["tab"]
        if t is None:
            return
        t["desktop"] = not t.get("desktop", False)
        activate(t)

    async def open_find(e=None):
        field = ft.TextField(hint_text="Что найти", autofocus=True, color=P("text"), border_color=P("dim"))

        async def do_find(e=None):
            wv = cur["wv"]
            txt = (field.value or "").strip()
            if wv is not None and txt:
                try:
                    await wv.run_javascript("window.find(%s,false,false,true)" % json.dumps(txt))
                except Exception as ex:
                    rep("Поиск на странице: " + str(ex)[:60])

        dlg = ft.AlertDialog(
            bgcolor=P("field"), title=ft.Text("Найти на странице", color=P("text")), content=field,
            actions=[ft.TextButton(content="Найти дальше", on_click=do_find),
                     ft.TextButton(content="Закрыть", on_click=lambda e: page.pop_dialog())])
        page.show_dialog(dlg)

    def open_menu(e=None):
        def mk(label, fn):
            async def h(e=None):
                page.pop_dialog()
                r = fn()
                if asyncio.iscoroutine(r):
                    await r
            return ft.TextButton(content=label, on_click=h, style=ft.ButtonStyle(color=P("text")))

        t = cur["tab"]
        desk = bool(t and t.get("desktop"))
        items = [
            ("➕ Новая вкладка", new_tab_focus),
            ("📝 Суть страницы за 10 секунд", show_summary),
            ("🗂 Вкладки", open_tabs),
            ("⭐ В закладки", add_bookmark),
            ("📋 Копировать ссылку", copy_link),
            ("📤 Поделиться", share_link),
            ("🔎 Найти на странице", open_find),
            ("📱 Версия для телефона" if desk else "🖥 Версия для компьютера", toggle_desktop),
            ("📄 Текст страницы", show_text),
            ("🌐 Во вкладке Chrome", open_chrome_current),
            ("↗ Открыть в другом браузере", open_external),
            ("👻 Призрак: вкл/выкл", toggle_ghost),
            ("✖ Закрыть вкладку", close_current),
        ]
        dlg = ft.AlertDialog(
            bgcolor=P("field"),
            content=ft.Column([mk(l, f) for l, f in items], tight=True, spacing=0, scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton(content="Закрыть", on_click=lambda e: page.pop_dialog())])
        page.show_dialog(dlg)

    def open_tabs(e=None):
        qs = {"v": ""}
        grid = ft.GridView(expand=True, runs_count=2, child_aspect_ratio=0.95, spacing=10, run_spacing=10, padding=ft.Padding.only(top=8, bottom=8))
        cnt = ft.Text(str(len(TABS)), weight=ft.FontWeight.BOLD, color=P("text"), size=16)

        def pick_tab(t):
            if tabs_view in page.views:
                page.views.remove(tabs_view)
            cur["tabs_view"] = None
            activate(t)

        def close_t(t):
            if t in TABS:
                TABS.remove(t)
            if cur["tab"] is t:
                web_holder.content = None
                cur.update(tab=None, wv=None)
            save_state()
            refresh_count()
            render()

        def close_all(e=None):
            TABS.clear()
            cur["tab"] = None
            hide_reader()
            refresh_count()

        async def new_tab(e=None):
            await new_tab_focus()

        def card(t):
            active = t is cur["tab"]
            bg = "#3B82F6" if active else P("btn")
            fg = "#FFFFFF" if active else P("text")
            head = ft.Row([
                ft.Icon(icon=ft.Icons.PUBLIC, size=18, color=fg),
                ft.Text(("👻 " if t.get("ghost") else "") + t["title"], expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, size=13, color=fg, weight=ft.FontWeight.BOLD),
                ft.IconButton(icon=ft.Icons.CLOSE, icon_size=18, icon_color=fg, on_click=lambda e, tt=t: close_t(tt)),
            ], spacing=4)
            body = ft.Container(
                content=ft.Column([ft.Text(t.get("sub") or get_domain(t["url"]), size=14, color=P("text"), weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
                                   ft.Text(t["url"][:70], size=10, color=P("sub"), max_lines=3, overflow=ft.TextOverflow.ELLIPSIS, text_align=ft.TextAlign.CENTER)],
                                  alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                bgcolor=P("field"), border_radius=12, expand=True, padding=8)
            return ft.Container(content=ft.Column([head, body], spacing=4, expand=True), bgcolor=bg, border_radius=18, padding=6, ink=True,
                                on_click=lambda e, tt=t: pick_tab(tt))

        def render():
            q = qs["v"]
            grid.controls = [card(t) for t in reversed(TABS) if not q or q in t["title"].lower() or q in t["url"].lower()]
            cnt.value = str(len(TABS))
            page.update()

        def on_search(e):
            qs["v"] = (e.control.value or "").lower()
            render()

        search = ft.TextField(hint_text="Поиск по вкладкам", dense=True, border_radius=24, bgcolor=P("field"), color=P("text"),
                              border_color=P("dim"), on_change=on_search)
        top = ft.Row([
            BTN("＋ Новая", new_tab, "#3B82F6", "#FFFFFF"),
            ft.Container(content=cnt, padding=ft.Padding.symmetric(horizontal=12, vertical=4), border=ft.Border.all(2, P("text")), border_radius=10),
            ft.Container(expand=True),
            ft.IconButton(icon=ft.Icons.DELETE_SWEEP, icon_color=P("sub"), tooltip="Закрыть все", on_click=close_all),
        ])
        tabs_view = ft.View(route="/tabs", controls=[ft.SafeArea(content=ft.Column([top, search, grid], expand=True), expand=True)],
                            bgcolor=P("bg"), padding=ft.Padding.only(left=10, right=10, top=8, bottom=0))
        cur["tabs_view"] = tabs_view
        page.views.append(tabs_view)
        render()

    def on_pop(e=None):
        if len(page.views) <= 1:
            return
        top = page.views[-1]
        if top is reader_view:
            page.run_task(smart_back)
            return
        page.views.pop()
        if top is cur.get("tabs_view"):
            cur["tabs_view"] = None
            if cur["tab"] is None:
                hide_reader()
                return
        page.update()

    page.on_view_pop = on_pop

    def wipe_all():
        HISTORY.clear()
        VISITED.clear()
        try:
            SESSION.cookies.clear()
        except Exception:
            pass
        save_state()
        update_chips()
        rep("История стёрта")

    # ---------- Призрак и «Везде» ----------
    async def wipe_webview(wv):
        if wv is None:
            return
        try:
            await wv.run_javascript(
                "try{localStorage.clear();sessionStorage.clear();document.cookie.split(';').forEach(function(c){"
                "document.cookie=c.replace(/^ +/,'').replace(/=.*/,'=;expires='+new Date(0).toUTCString()+';path=/');});}catch(x){}")
        except Exception:
            pass
        for name in ("clear_cookies", "clear_cache", "clear_local_storage"):
            fn = getattr(wv, name, None)
            if fn is None:
                continue
            try:
                r = fn()
                if asyncio.iscoroutine(r):
                    await r
            except Exception:
                pass

    async def toggle_ghost(e=None):
        if not GHOST["on"]:
            GHOST["on"] = True
            ghost_btn.icon_color = P("acc")
            page.update()
            snack("👻 Призрак включён: история, запросы и вкладки не запоминаются")
            return
        GHOST["on"] = False
        ghost_btn.icon_color = P("sub")
        was = cur["tab"]
        if was is not None and was.get("ghost"):
            await wipe_webview(cur["wv"])
        for x in [x for x in TABS if x.get("ghost")]:
            TABS.remove(x)
        refresh_count()
        if was is not None and all(was is not x for x in TABS):
            cur["tab"] = None
            hide_reader()
        page.update()
        snack("Призрак выключен, его вкладки закрыты")

    async def search_all(e=None):
        q = (ent.value or "").strip()
        if not q:
            return
        if q not in HISTORY and not GHOST["on"]:
            HISTORY.insert(0, q)
            save_state()
            update_chips()
        order = [S.get("engine", "ddg")] + [k for k in ("google", "yandex", "bing", "ddg", "brave") if k != S.get("engine", "ddg")]
        first = None
        for k in order[:5]:
            url = ENGINES[k][1].format(q=urllib.parse.quote(q))
            tab = next((t for t in TABS if t["url"] == url), None)
            if tab is None:
                tab = dict(id=new_id(), title=(ENGINES[k][0] + ": " + q)[:40], url=url, sub=get_domain(url), wv=None, desktop=False, ghost=GHOST["on"])
                TABS.append(tab)
            if first is None:
                first = tab
        while len(TABS) > 60:
            TABS.pop(0 if TABS[0] is not first else 1)
        save_state()
        refresh_count()
        activate(first)
        snack("Открыто 5 вкладок. Переключайся через значок вкладок")

    def open_settings(e=None):
        def back(e=None):
            if st_view in page.views:
                page.views.remove(st_view)
            page.update()

        def tg(key):
            def h(e):
                S[key] = e.control.value
                save_state()
                if key == "dark":
                    page.controls.clear()
                    build_ui(page)
            return h

        def sw(label, key, hint=""):
            col = [ft.Row([ft.Switch(value=S[key], on_change=tg(key)), ft.Text(label, expand=True, size=15, color=P("text"))])]
            if hint:
                col.append(ft.Text(hint, size=11, color=P("sub")))
            return ft.Column(col, spacing=0)

        def sec(title):
            return ft.Text(title, color=P("acc"), size=14, weight=ft.FontWeight.BOLD)

        def on_engine(e):
            S["engine"] = e.control.value or "ddg"
            save_state()

        def go_hist(u, t):
            def h(e):
                back()
                open_link(u, t)
            return h

        def del_bm(u):
            def h(e):
                BOOKMARKS[:] = [b for b in BOOKMARKS if b[1] != u]
                save_state()
                update_bm()
                back()
                open_settings()
            return h

        def go_test(e):
            back()
            open_link(JS_TEST_URL, "Проверка JS", False)

        def do_wipe(e):
            wipe_all()
            back()
            open_settings()

        engine_grp = ft.RadioGroup(
            content=ft.Column([ft.Radio(value=k, label=ENGINES[k][0]) for k in ENGINES]),
            value=S["engine"], on_change=on_engine)
        bm_items = [ft.Row([ft.TextButton(content=(t or get_domain(u))[:36], on_click=go_hist(u, t), expand=True),
                            ft.IconButton(icon=ft.Icons.DELETE, icon_color=P("sub"), on_click=del_bm(u))])
                    for t, u in BOOKMARKS[:30]]
        if not bm_items:
            bm_items = [T("Пока пусто. Меню ⋮ → «⭐ В закладки»", "sub", 13)]
        hist_items = [ft.TextButton(content=(t or get_domain(u))[:48], on_click=go_hist(u, t)) for t, u in VISITED[:15]]
        if not hist_items:
            hist_items = [T("Пока пусто", "sub", 13)]
        # ---------- профиль и семейные аккаунты ----------
        role = cur_role()
        me = cur_entry() or {"disp": "?", "u": "", "role": "user"}

        async def do_logout(e=None):
            await save_user_data(CUR_USER["name"])
            CUR_USER["name"] = None
            show_auth(page)

        def show_password_popup(title, pwd):
            async def do_copy(e=None):
                try:
                    await ft.Clipboard().set(pwd)
                except Exception:
                    pass

            dlg = ft.AlertDialog(
                bgcolor=P("field"), title=ft.Text(title, color=P("text")),
                content=ft.Container(content=T(pwd, "acc", 20, weight=ft.FontWeight.BOLD, selectable=True), padding=12, bgcolor=P("bg"), border_radius=10),
                actions=[ft.TextButton(content="📋 Копировать", on_click=lambda e: page.run_task(do_copy)),
                         ft.TextButton(content="Закрыть", on_click=lambda e: page.pop_dialog())])
            page.show_dialog(dlg)

        old_pw = ft.TextField(label="Текущий пароль", password=True, can_reveal_password=True, color=P("text"), border_color=P("dim"))
        pw_msg = ft.Text("", size=12, color="#F87171")

        async def do_change_own_pw(e=None):
            if not await asyncio.to_thread(check_password, me, old_pw.value or ""):
                pw_msg.value = "Текущий пароль неверен"
                pw_msg.color = "#F87171"
                page.update()
                return
            pwd = gen_password()
            salt = os.urandom(16).hex()
            me["salt"], me["hash"] = salt, await asyncio.to_thread(pw_hash, pwd, salt)
            await save_users()
            show_password_popup("Твой новый пароль", pwd)

        acc_ui = [
            sec("🔐 Профиль"),
            T("Вошли как %s — %s" % (me["disp"], ROLE_NAME.get(role, role)), "acc", 13),
            old_pw, pw_msg,
            BTN("Сгенерировать новый пароль", do_change_own_pw, "btn", "text"),
            BTN("Сменить пользователя", lambda e: page.run_task(do_logout)),
        ]

        if role == "admin":
            new_disp = ft.TextField(label="Имя", color=P("text"), border_color=P("dim"))
            new_uname = ft.TextField(label="Логин (латиница/цифры)", color=P("text"), border_color=P("dim"))
            new_role_grp = ft.RadioGroup(
                content=ft.Column([ft.Radio(value="user", label="Пользователь"), ft.Radio(value="tester", label="Тестер"), ft.Radio(value="admin", label="Разработчик")]),
                value="user")
            add_msg = ft.Text("", size=12, color="#F87171")

            async def do_add_user(e=None):
                d, u = (new_disp.value or "").strip(), (new_uname.value or "").strip()
                if not d:
                    add_msg.value = "Введи имя"
                elif not valid_username(u):
                    add_msg.value = "Логин: латиница, цифры, _, от 2 до 20 символов"
                elif find_user(u):
                    add_msg.value = "Такой логин уже есть"
                else:
                    add_msg.value = ""
                    pwd = gen_password()
                    entry = await asyncio.to_thread(make_user_entry, u, d, pwd, new_role_grp.value or "user")
                    USERS.append(entry)
                    await save_users()
                    back()
                    open_settings()
                    show_password_popup("Пароль для " + d, pwd)
                    return
                add_msg.color = "#F87171"
                page.update()

            def role_btn(u, r, label):
                active = u["role"] == r

                async def h():
                    if u["u"] == CUR_USER["name"]:
                        snack("Свою роль можно сменить только с другого аккаунта разработчика")
                        return
                    if u["role"] == "admin" and r != "admin" and admin_count() <= 1:
                        snack("Нужен хотя бы один разработчик")
                        return
                    u["role"] = r
                    await save_users()
                    back()
                    open_settings()
                return ft.TextButton(content=T(label, "acc" if active else "sub", 12, weight=ft.FontWeight.BOLD if active else ft.FontWeight.NORMAL),
                                     on_click=(lambda e, uu=u, rr=r, hh=h: page.run_task(hh)))

            def make_reset_handler(u):
                async def h(e=None):
                    pwd = gen_password()
                    salt = os.urandom(16).hex()
                    u["salt"], u["hash"] = salt, await asyncio.to_thread(pw_hash, pwd, salt)
                    await save_users()
                    show_password_popup("Новый пароль для " + u["disp"], pwd)
                return h

            def make_delete_handler(u):
                async def h(e=None):
                    if u["u"] == CUR_USER["name"]:
                        snack("Нельзя удалить самого себя")
                        return
                    if u["role"] == "admin" and admin_count() <= 1:
                        snack("Нужен хотя бы один разработчик")
                        return
                    USERS.remove(u)
                    await save_users()
                    back()
                    open_settings()
                    snack("Аккаунт удалён")
                return h

            user_rows = []
            for u in USERS:
                user_rows.append(ft.Column([
                    ft.Row([T("%s (%s)" % (u["disp"], u["u"]), "text", 13, expand=True),
                            ft.IconButton(icon=ft.Icons.DELETE, icon_color=P("sub"), on_click=(lambda e, uu=u: page.run_task(make_delete_handler(uu))))],
                           spacing=4),
                    ft.Row([role_btn(u, "user", "Польз."), role_btn(u, "tester", "Тестер"), role_btn(u, "admin", "Разраб."),
                            ft.TextButton(content="Новый пароль", on_click=(lambda e, uu=u: page.run_task(make_reset_handler(uu))))], spacing=2),
                    ft.Divider(color=P("dim"), height=2),
                ], spacing=2))

            acc_ui += [sec("👪 Семья (управление)"),
                       T("Пароль для нового аккаунта придумывать не нужно — он сгенерируется сам и покажется один раз тебе одному.", "sub", 11),
                       new_disp, new_uname, new_role_grp, add_msg,
                       BTN("Добавить аккаунт", do_add_user, "#3B82F6", "#FFFFFF"),
                       ft.Divider(color=P("dim")),
                       *user_rows]

        elif role == "tester":
            acc_ui += [sec("👪 Семья"), T("Список виден, управлять аккаунтами и паролями может только разработчик.", "sub", 12)]
            for u in USERS:
                acc_ui.append(T("• %s — %s" % (u["disp"], ROLE_NAME.get(u["role"], u["role"])), "sub", 13))

        # ---------- код дня для новинок: разработчик видит сразу, тестер — по коду ----------
        new_ui = []
        if role == "admin":
            if not UNLOCK:
                phrase_field = ft.TextField(label="Секретная фраза для кода дня (сама фраза не сохраняется)", password=True, can_reveal_password=True, color=P("text"), border_color=P("dim"))

                async def do_enable_unlock(e=None):
                    if len(phrase_field.value or "") < 10:
                        snack("Фраза должна быть от 10 символов")
                        return
                    key = await asyncio.to_thread(unlock_make_key, phrase_field.value)
                    UNLOCK.clear()
                    UNLOCK.update({"key": key, "seen": ""})
                    await save_unlock()
                    back()
                    open_settings()

                new_ui = [sec("🔒 Код дня для тестера"),
                          T("Новое в версии сначала видишь только ты. Чтобы дать тестеру доступ, включи код дня и сообщи ему сегодняшний код устно или в сообщении.", "sub", 12),
                          phrase_field, BTN("Включить код дня", do_enable_unlock, "#3B82F6", "#FFFFFF")]
            else:
                today_code = unlock_day_code(UNLOCK["key"], datetime.date.today())

                async def do_change_phrase(e=None):
                    UNLOCK.clear()
                    await save_unlock()
                    back()
                    open_settings()

                new_ui = [sec("🔒 Код дня для тестера"),
                          T("Сегодняшний код: " + today_code, "acc", 15, weight=ft.FontWeight.BOLD),
                          T("Код меняется каждую ночь. Дай его тестеру, чтобы он увидел новое.", "sub", 12),
                          BTN("Сменить фразу (отменит текущий код)", do_change_phrase, "#DC2626", "#FFFFFF"),
                          ft.Divider(color=P("dim")),
                          T("Новое в этой версии:", "text", 13, weight=ft.FontWeight.BOLD)] + \
                         [T("• " + f, "sub", 12) for f in NEW_FEATURES]
        elif role == "tester":
            today_iso = datetime.date.today().isoformat()
            if not UNLOCK:
                new_ui = [sec("🔒 Новое в этой версии"), T("Разработчик ещё не включил код дня.", "sub", 12)]
            elif UNLOCK.get("seen") == today_iso:
                new_ui = [sec("🔒 Новое в этой версии")] + [T("• " + f, "sub", 12) for f in NEW_FEATURES]
            else:
                ucode = ft.TextField(label="Код дня (XXXXX-XXXXX)", color=P("text"), border_color=P("dim"))
                umsg = ft.Text("", size=12, color="#F87171")

                async def do_unlock(e=None):
                    now = time.time()
                    if UFAILS.get("until", 0) > now:
                        umsg.value = "Слишком много попыток. Подожди %d мин" % (int((UFAILS["until"] - now) // 60) + 1)
                        umsg.color = "#F87171"
                        page.update()
                        return
                    if await asyncio.to_thread(unlock_check, UNLOCK["key"], ucode.value or ""):
                        UFAILS["n"] = 0
                        UNLOCK["seen"] = today_iso
                        await save_unlock()
                        back()
                        open_settings()
                    else:
                        UFAILS["n"] = UFAILS.get("n", 0) + 1
                        if UFAILS["n"] >= 5:
                            UFAILS["n"], UFAILS["until"] = 0, now + 300
                            umsg.value = "5 неверных кодов подряд. Подожди 5 минут"
                        else:
                            umsg.value = "Неверный код"
                        umsg.color = "#F87171"
                        page.update()

                new_ui = [sec("🔒 Новое в этой версии"), T("Спроси код дня у разработчика.", "sub", 12), ucode, umsg,
                          BTN("Показать", do_unlock, "#3B82F6", "#FFFFFF")]

        show_tools = role in ("admin", "tester")
        tool_ui = [sec("Проверки"), BTN("🔬 Проверить JavaScript", go_test, "#3B82F6", "#FFFFFF"), ft.Divider(color=P("dim"))] if show_tools else []
        build_ui_block = [sec("Подлинность сборки"),
                          T("Сборка: %s • %s. Сверь с тем, что указано в релизе на GitHub." % (BUILD_SHA, BUILD_TIME), "sub", 11)] if show_tools else []
        report_ui = [ft.ExpansionTile(title=T("📋 Отчёт", "text", 14),
                                      controls=[ft.Text("\n".join(REP) or "пусто: открой сайт или сделай поиск", selectable=True, size=12, color=P("sub"))])] if show_tools else []
        items = [
            sec("Внешний вид"),
            sw("Тёмная тема", "dark"),
            sw("Страницы как текст (вместо сайта)", "text"),
            ft.Divider(color=P("dim")),
            sec("Защита"),
            sw("🛡 Блокировщик рекламы", "adblock", "Встроенный. Применяется к новым вкладкам. На YouTube и видеосайтах не вмешивается"),
            sw("🧩 Больше источников в карточках", "more_src", "Запрос уходит ещё в Викисловарь, Викиданные, Open Library и Stack Overflow. Выключи, если не нужно"),
            sw("▶ YouTube открывать во вкладке Chrome", "yt_chrome", "Выключено по умолчанию. Окно Chrome поверх Тира: там твой вход в Google, и видео играет. Нужен установленный Chrome"),
            sw("🎭 Выдавать Тир за Chrome", "ua_chrome", "Выключено: сайты видят настоящий WebView. Включи, если сайт ведёт себя странно. Применяется к новым вкладкам"),
            ft.Divider(color=P("dim")),
            sec("Призрак"),
            T("👻 Значок с перечёркнутым глазом наверху. Пока он включён, история, запросы и вкладки не запоминаются, а при выключении его вкладки закрываются и данные страницы стираются.", "sub", 12),
            ft.Divider(color=P("dim")),
            sec("Поиск и видео"),
            sw("🎬 Видеосайты: поисковик внутри Тира", "video_ext", "Только запросы про видеосайты (рутуб, ютуб и т.п.)"),
            sw("🌍 Все сайты и запросы: поисковик внутри Тира", "web_search", "Любой запрос открывает полную выдачу поисковика. Если выключить, будут только быстрые ответы, Википедия и DuckDuckGo Instant Answer"),
            T("Поисковик", "text", 14),
            engine_grp,
            ft.Divider(color=P("dim")),
            sec("Закладки"),
            ft.Column(bm_items, spacing=0),
            ft.Divider(color=P("dim")),
            *acc_ui,
            ft.Divider(color=P("dim")),
            *new_ui,
            ft.Divider(color=P("dim")),
            *tool_ui,
            sec("История"),
            ft.Column(hist_items, spacing=0),
            BTN("🗑 Стереть всё", do_wipe, "#DC2626", "#FFFFFF"),
            ft.Divider(color=P("dim")),
            *report_ui,
            *build_ui_block,
            T("Tir Browser " + VERSION + ". Википедия: CC BY-SA 4.0. Названия сервисов принадлежат их владельцам.", "dim", 11),
        ]
        st_view = ft.View(route="/settings", controls=[ft.ListView(controls=items, expand=True, spacing=12, padding=16)],
                          appbar=ft.AppBar(title=ft.Text("Настройки", color=P("text")), bgcolor=P("field"),
                                           leading=ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=P("text"), on_click=back)),
                          bgcolor=P("bg"), padding=0)
        page.views.append(st_view)
        page.update()

    def render_card(item):
        title, url, src = item["title"][:60], item["url"], item["src"]
        results.controls.append(ft.Container(
            content=ft.Column([T("🔗 " + title, "link", 13, weight=ft.FontWeight.BOLD), T(get_domain(url) + "  •  " + src, "dim", 10)], spacing=2),
            padding=ft.Padding.symmetric(horizontal=8, vertical=6), ink=True,
            on_click=lambda e, u=url, t=title: open_link(u, t)))
        if item["snip"]:
            results.controls.append(ft.Container(content=T(item["snip"][:120], "sub", 12), padding=ft.Padding.only(left=12, right=8)))
        results.controls.append(ft.Divider(color=P("dim"), height=4))

    async def run_search(e=None):
        q = (ent.value or "").strip()
        if not q:
            return
        if q not in HISTORY and not GHOST["on"]:
            HISTORY.insert(0, q)
            save_state()
            update_chips()
        if q.startswith(("http://", "https://")) or ("." in q and " " not in q):
            open_link(q)
            return
        results.controls.clear()
        spinner.visible = True
        status.value = "Ищем..."
        page.update()
        try:
            m_ans = await asyncio.to_thread(quick_answer, q)
            use_engine = S["web_search"] or (S["video_ext"] and is_video_query(q))
            if m_ans:
                results.controls.append(T("⚡ Ответ", "acc", 16, weight=ft.FontWeight.BOLD))
                results.controls.append(T(m_ans, "text", 14, selectable=True))
            elif use_engine:
                spinner.visible = False
                status.value = "Готов"
                page.update()
                open_link(engine_url(q), q)
                return
            else:
                data = await asyncio.to_thread(search_cards, q)
                if data["answer"]:
                    results.controls.append(T("⚡ Краткий ответ", "acc", 16, weight=ft.FontWeight.BOLD))
                    results.controls.append(T(data["answer"][:400], "text", 14, selectable=True))
                results.controls.append(T("🔗 НАЙДЕНО", "acc", 15, weight=ft.FontWeight.BOLD))
                if not data["mixed"]:
                    results.controls.append(T("Ничего не найдено. Включи в настройках «🌍 Все сайты и запросы».", "sub"))
                for item in data["mixed"]:
                    render_card(item)
                results.controls.append(T("Источники: Википедия (CC BY-SA 4.0), DuckDuckGo Instant Answer, Викисловарь, Викиданные, Open Library, Stack Overflow. Для полной выдачи любого поисковика включи «🌍 Все сайты и запросы».", "dim", 10))
        except Exception:
            results.controls.append(T(traceback.format_exc(), "#F87171", 11, selectable=True))
        spinner.visible = False
        status.value = "Готово"
        page.update()

    def make_pick(v):
        async def h(e=None):
            ent.value = v
            await run_search()
        return h

    def update_chips():
        chip.controls.clear()
        for h in HISTORY[:4]:
            chip.controls.append(BTN(h[:20], make_pick(h), "btn", "acc"))
        page.update()

    update_chips()
    update_bm()


async def main(page: ft.Page):
    try:
        HOLD["page"] = page
        HOLD["prefs"] = ft.SharedPreferences()
        log_versions()
        await load_users()
        await load_unlock()
        show_auth(page)
    except Exception:
        page.controls.clear()
        page.add(ft.Text("Ошибка запуска:\n\n" + traceback.format_exc(), color="#F87171", size=12, selectable=True))
        page.update()


ft.run(main)