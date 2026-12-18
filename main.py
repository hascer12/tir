import re, json, threading, asyncio, urllib.parse, traceback
import os, time, hmac, hashlib, datetime, secrets, base64
import email.utils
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
VERSION = "v23.1"
# Адрес твоего сервера (Cloudflare Worker), например "https://tir-reg.твоё-имя.workers.dev".
# Без него пароль дня и режимы тестера/разработчика не работают.
SERVER_URL = "https://tir-reg.roblox-998.workers.dev"
UA_MOBILE = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
UA_DESKTOP = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
H_WEB = {"User-Agent": UA_MOBILE}
H_API = {"User-Agent": "TirBrowser/23.1 (https://github.com/hascer12/tir)", "Accept": "application/json"}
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
ROLE = {"r": "user", "day": ""}
ROLE_NAME = {"admin": "Разработчик", "tester": "Тестер", "user": "Пользователь"}
BADGE = {"admin": "🛠 разраб.", "tester": "🧪 тестер", "user": ""}
BUILD_SHA = "локально"
BUILD_TIME = "—"
NEW_FEATURES = [
    "🔑 Пароль дня: вставляется прямо в строку поиска, у обычного пользователя ничего не меняется",
    "📱 Пароль привязан к конкретному телефону и не работает на другом",
    "🕒 Дата проверяется по интернету: подменой часов старый пароль не оживить",
    "👥 Разработчик видит, кто в режиме тестера, и может закрыть доступ (бан)",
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
HOLD = {"page": None, "prefs": None, "akey": ""}
DEVICE = {"id": ""}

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


# ---------- Пароль дня ----------
# Обычный пользователь просто открывает Тир. Тестер или разработчик вставляет пароль дня в строку поиска.
# Проверка пароля целиком идёт на сервере: в самом Тире нет ни ключа, ни алгоритма проверки,
# их негде вырезать из кода приложения. Пароль действует до полуночи по Москве и только на том
# телефоне, для которого выписан.


def looks_like_token(text):
    # только проверка формата (длина/алфавит), не крипто: экономит лишний запрос на явный мусор
    s = re.sub(r"[\s\-_.]", "", str(text or "")).upper()
    return len(s) == 103 and bool(re.fullmatch(r"[A-Z2-7]+", s))


def own_hash():
    # контрольная сумма собственного файла: если кто-то вырезал проверку, сумма изменится
    try:
        with open(__file__, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except Exception as e:
        rep("own_hash: " + str(e)[:60])
        return ""


HASH = own_hash()


def new_device_id():
    return "".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(10))


def fmt_id(s):
    return s[:5] + "-" + s[5:]


def net_day():
    # сегодняшняя дата по Москве из интернета (сервер или заголовок Date), не по часам телефона
    if SERVER_URL:
        try:
            r = SESSION.get(SERVER_URL.rstrip("/") + "/time", headers=H_API, timeout=(4.0, 6.0))
            if r.status_code == 200:
                return datetime.date.fromisoformat(r.json()["day"])
        except Exception as e:
            rep("net_day (сервер): " + str(e)[:60])
    try:
        r = SESSION.head("https://www.cloudflare.com", headers=H_WEB, timeout=(4.0, 6.0))
        dt = email.utils.parsedate_to_datetime(r.headers["Date"])
        return (dt.astimezone(datetime.timezone.utc) + datetime.timedelta(hours=3)).date()
    except Exception as e:
        rep("net_day (Date): " + str(e)[:60])
    return None


def day_msk():
    d = net_day()
    if d is not None:
        return d
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=3)).date()


def server_call(method, path, body=None, admin=False):
    # связь со своим сервером; сертификат проверяется (admin-ключ нельзя отдавать по непроверенному каналу)
    if not SERVER_URL:
        return None
    try:
        hd = {"User-Agent": "TirBrowser/23.1"}
        if admin:
            hd["X-Admin-Key"] = HOLD.get("akey", "")
        r = SESSION.request(method, SERVER_URL.rstrip("/") + path, json=body, headers=hd, timeout=(4.0, 8.0))
        return r.json() if r.status_code == 200 else None
    except Exception as e:
        rep("сервер: " + str(e)[:70])
        return None


def _on_server_answer(resp):
    # общая обработка ответа сервера: бан или подмена кода — тихо и из разных мест (замаскировано под обычные сетевые отчёты)
    if isinstance(resp, dict) and resp.get("k") is False:
        self_destruct()
    return resp


def report(kind):
    return _on_server_answer(server_call("POST", "/event", {"d": DEVICE["id"], "kind": kind, "v": VERSION, "h": HASH}))


def report_visit():
    # анонимная отметка "кто-то открыл Тир" — для обычных пользователей тоже, без пароля и без привязки к роли.
    # Нужна только чтобы считать "сколько всего открывали" и "сколько сейчас". Никаких данных, кроме случайного ID, не шлёт.
    server_call("POST", "/visit", {"d": DEVICE["id"]})


def server_verify(q):
    return _on_server_answer(server_call("POST", "/verify", {"d": DEVICE["id"], "q": q, "v": VERSION, "h": HASH}))


def self_destruct():
    # код подменён: стираем свои сохранённые данные и, если получится, сам файл кода. Чужое не трогаем.
    try:
        if HOLD.get("prefs") is not None:
            for k in ("tir_role_v2", "tir_device_v1", "tir_udata_main", "tir_users_v1", "tir_akey"):
                try:
                    HOLD["prefs"].remove_sync(k) if hasattr(HOLD["prefs"], "remove_sync") else None
                except Exception:
                    pass
    except Exception:
        pass
    try:
        if __file__ and os.path.isfile(__file__):
            os.remove(__file__)
    except Exception:
        pass
    os._exit(1)


def fmt_ts(ms):
    try:
        return (datetime.datetime.fromtimestamp(ms / 1000.0, datetime.timezone.utc) + datetime.timedelta(hours=3)).strftime("%d.%m %H:%M")
    except Exception:
        return "?"


def cur_role():
    if ROLE["r"] != "user" and ROLE["day"] != day_msk().isoformat():
        ROLE["r"], ROLE["day"] = "user", ""
    return ROLE["r"]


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


async def load_role():
    try:
        raw = await HOLD["prefs"].get("tir_role_v2")
        d = json.loads(raw or "{}")
        ROLE["r"], ROLE["day"] = d.get("r", "user"), d.get("day", "")
        if ROLE["r"] not in ("admin", "tester", "user"):
            ROLE["r"] = "user"
    except Exception as e:
        rep("load_role: " + str(e)[:60])


async def save_role():
    try:
        await HOLD["prefs"].set("tir_role_v2", json.dumps(ROLE))
    except Exception as e:
        rep("save_role: " + str(e)[:60])


async def load_device():
    try:
        raw = await HOLD["prefs"].get("tir_device_v1")
        if isinstance(raw, str) and re.fullmatch(r"[A-Z0-9]{10}", raw):
            DEVICE["id"] = raw
        else:
            DEVICE["id"] = new_device_id()
            await HOLD["prefs"].set("tir_device_v1", DEVICE["id"])
        HOLD["akey"] = (await HOLD["prefs"].get("tir_akey")) or ""
    except Exception as e:
        rep("load_device: " + str(e)[:60])
        if not DEVICE["id"]:
            DEVICE["id"] = new_device_id()


def default_S():
    return {"dark": True, "text": False, "video_ext": True, "web_search": True, "engine": "ddg",
            "adblock": True, "ua_chrome": False, "yt_chrome": False, "more_src": True}


async def load_user_data(username):
    try:
        raw = await HOLD["prefs"].get("tir_udata_" + username)
        if not raw:
            old = json.loads(await HOLD["prefs"].get("tir_users_v1") or "[]")
            for u in old:
                raw = await HOLD["prefs"].get("tir_udata_" + u.get("u", ""))
                if raw:
                    break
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
    await save_user_data("main")


def save_state(page=None):
    try:
        HOLD["page"].run_task(_save_cur_user_data)
    except Exception as e:
        rep("save_state (запуск): " + str(e)[:60])


def T(text, c="text", size=13, **kw):
    return ft.Text(text, color=P(c), size=size, **kw)


def BTN(text, on_click, bg="btn", c="text", **kw):
    return ft.Button(content=text, on_click=on_click, style=ft.ButtonStyle(bgcolor=P(bg), color=P(c)), **kw)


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

    role_badge = T(BADGE.get(cur_role(), ""), "acc", 12)

    def drop_role():
        ROLE["r"], ROLE["day"] = "user", ""
        role_badge.value = ""

    async def unlock_from(q):
        ent.value = ""
        try:
            addr.value = ""
        except Exception:
            pass
        if not SERVER_URL:
            snack("Сервер не настроен, пароль проверить негде")
            return
        snack("Проверяю пароль...")
        resp = await asyncio.to_thread(server_verify, q)
        role = resp.get("role") if resp else None
        if not role:
            snack("Пароль не подошёл: он устарел, выписан для другого телефона, или доступ закрыт")
            return
        day = await asyncio.to_thread(net_day)
        ROLE["r"], ROLE["day"] = role, (day or datetime.date.today()).isoformat()
        await save_role()
        role_badge.value = BADGE[role]
        snack(ROLE_NAME[role] + ": режим включён до полуночи по Москве. Разработчик видит ID этого телефона, IP и время входа")
        page.update()

    async def show_id():
        pid = fmt_id(DEVICE["id"])

        async def do_copy(e=None):
            try:
                await ft.Clipboard().set(pid)
            except Exception:
                pass

        dlg = ft.AlertDialog(
            bgcolor=P("field"), title=ft.Text("ID этого телефона", color=P("text")),
            content=ft.Container(content=T(pid, "acc", 22, weight=ft.FontWeight.BOLD, selectable=True), padding=12, bgcolor=P("bg"), border_radius=10),
            actions=[ft.TextButton(content="📋 Копировать", on_click=do_copy),
                     ft.TextButton(content="Закрыть", on_click=lambda e: page.pop_dialog())])
        page.show_dialog(dlg)

    def is_special(q):
        return looks_like_token(q) or (q or "").strip().lower() == "!id"

    async def special_input(q):
        q = (q or "").strip()
        if q.lower() == "!id":
            ent.value = ""
            try:
                addr.value = ""
            except Exception:
                pass
            await show_id()
            page.update()
            return True
        if looks_like_token(q):
            await unlock_from(q)
            return True
        return False

    async def sync_role():
        # при запуске и при открытии настроек: дата по интернету, бан, незаметная проверка целостности
        if cur_role() == "user":
            return
        day = await asyncio.to_thread(net_day)
        dropped = day is not None and ROLE["day"] != day.isoformat()
        resp = await asyncio.to_thread(report, "ping")
        if resp and resp.get("banned"):
            dropped = True
        if dropped:
            drop_role()
            await save_role()
            page.update()

    async def search_click(e=None):
        await run_search()

    page.add(ft.Column([
        ft.Row([T("🎯 Tir " + VERSION, "text", 16, weight=ft.FontWeight.BOLD, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                role_badge,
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
        if is_special(text):
            page.run_task(special_input, text)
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
        if await special_input(q):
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
        # ---------- режим тестера / разработчика (виден только после пароля дня) ----------
        role = cur_role()
        new_ui = []
        if role in ("admin", "tester"):
            page.run_task(sync_role)

            async def do_exit_mode(e=None):
                drop_role()
                await save_role()
                back()
                open_settings()

            new_ui = [sec("🧪 " + ROLE_NAME[role]),
                      T("Режим включён до полуночи по Москве, потом нужен новый пароль дня.", "sub", 12),
                      T("ID этого телефона: " + fmt_id(DEVICE["id"]), "acc", 13, selectable=True),
                      T("Разработчик видит ID телефона, IP и время входа в этот режим.", "sub", 11),
                      T("Новое в этой версии:", "text", 13, weight=ft.FontWeight.BOLD)] + \
                     [T("• " + f, "sub", 12) for f in NEW_FEATURES]
            if role == "admin" and SERVER_URL:
                key_f = ft.TextField(label="Ключ администратора (ADMIN_KEY)", value=HOLD.get("akey", ""), password=True, can_reveal_password=True,
                                     color=P("text"), border_color=P("dim"))
                lst = ft.Column([], spacing=8)
                info = T("", "sub", 12)

                async def set_canon(e=None):
                    HOLD["akey"] = (key_f.value or "").strip()
                    try:
                        await HOLD["prefs"].set("tir_akey", HOLD["akey"])
                    except Exception:
                        pass
                    r = await asyncio.to_thread(server_call, "POST", "/sethash", {"v": VERSION, "h": HASH}, True)
                    snack("Эталон обновлён" if r else "Не получилось: проверь ключ")

                def adm_row(d, now):
                    banned = bool(d.get("banned"))
                    fresh = (now - d.get("first", now)) < 86400000
                    head = ("🚫 " if banned else "🟢 " if (now - d.get("last", 0)) < 900000 else "⚪ ") + fmt_id(d["id"]) + "  " + str(d.get("role", "?")) + ("  🆕" if fresh else "")
                    body = "IP %s • был(а) %s • входов %s • %s" % (d.get("ip", "?"), fmt_ts(d.get("last", 0)), d.get("logins", 0), d.get("v", ""))

                    async def toggle(e=None):
                        await asyncio.to_thread(server_call, "POST", "/ban", {"d": d["id"], "on": not banned}, True)
                        await adm_load()

                    return ft.Container(content=ft.Column([
                        T(head, "text", 13, weight=ft.FontWeight.BOLD), T(body, "sub", 11),
                        BTN("Разбанить" if banned else "🚫 Забанить", toggle, "#16A34A" if banned else "#DC2626", "#FFFFFF")], spacing=4),
                        padding=8, bgcolor=P("field"), border_radius=10)

                async def adm_load(e=None):
                    HOLD["akey"] = (key_f.value or "").strip()
                    try:
                        await HOLD["prefs"].set("tir_akey", HOLD["akey"])
                    except Exception:
                        pass
                    info.value = "Загружаю..."
                    page.update()
                    data = await asyncio.to_thread(server_call, "GET", "/list", None, True)
                    lst.controls.clear()
                    if not data or "dev" not in data:
                        info.value = "Не получилось: проверь ключ и адрес сервера (см. отчёт)"
                        page.update()
                        return
                    now = data.get("now", 0)
                    info.value = "Устройств в режимах: %d  (🟢 онлайн, ⚪ давно, 🚫 бан, 🆕 новый за сутки)" % len(data["dev"])
                    for d in data["dev"]:
                        lst.controls.append(adm_row(d, now))
                    fails = data.get("fails", [])[:10]
                    if fails:
                        lst.controls.append(T("Неудачные попытки пароля (последние):", "text", 13, weight=ft.FontWeight.BOLD))
                        for f in fails:
                            lst.controls.append(T("%s • ID %s • IP %s" % (fmt_ts(f.get("t", 0)), fmt_id(f.get("d", "")), f.get("ip", "?")), "sub", 11))
                    page.update()

                async def load_stats():
                    HOLD["akey"] = (key_f.value or "").strip()
                    try:
                        await HOLD["prefs"].set("tir_akey", HOLD["akey"])
                    except Exception:
                        pass
                    data = await asyncio.to_thread(server_call, "GET", "/stats", None, True)
                    if not data:
                        stats_lbl.value = "Не получилось: проверь ключ"
                    else:
                        warn = " (достигнут потолок, старые записи вытесняются)" if data.get("capped") else ""
                        stats_lbl.value = "Всего хоть раз открывали Тир: %d. Сейчас (за последние 5 мин): %d%s" % (data.get("total", 0), data.get("online", 0), warn)
                    page.update()

                stats_lbl = T("", "acc", 13)
                new_ui += [sec("📊 Сколько человек пользуется"),
                           T("Считает всех, даже без пароля — анонимно, только случайный ID телефона.", "sub", 11),
                           BTN("Обновить счётчик", load_stats, "#3B82F6", "#FFFFFF"), stats_lbl]
                new_ui += [sec("🔒 Защита кода"),
                           T("Хеш этой сборки: " + HASH[:16] + "…", "sub", 11, selectable=True),
                           T("Жми эту кнопку после КАЖДОЙ новой сборки, которую выложил на GitHub — сервер запомнит её как настоящую. Если у кого-то код окажется другим, Тир у него сотрёт свои данные.", "sub", 11),
                           BTN("✅ Эта сборка — эталон", set_canon, "#16A34A", "#FFFFFF"),
                           sec("👥 Кто в режиме тестера"), key_f, BTN("Показать список", adm_load, "#3B82F6", "#FFFFFF"), info, lst]
            new_ui += [BTN("Выйти из режима", do_exit_mode), ft.Divider(color=P("dim"))]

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
            *new_ui,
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
        if await special_input(q):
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
    page.run_task(sync_role)


async def main(page: ft.Page):
    try:
        HOLD["page"] = page
        HOLD["prefs"] = ft.SharedPreferences()
        log_versions()
        await load_role()
        await load_device()
        await load_user_data("main")
        asyncio.get_event_loop().run_in_executor(None, report_visit)
        build_ui(page)
    except Exception:
        page.controls.clear()
        page.add(ft.Text("Ошибка запуска:\n\n" + traceback.format_exc(), color="#F87171", size=12, selectable=True))
        page.update()


ft.run(main)