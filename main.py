import re, json, base64, threading, urllib.parse, traceback
import html as html_mod
import requests, urllib3
import flet as ft

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
try:
    from bs4 import BeautifulSoup
except Exception:
    BeautifulSoup = None

REP = []
FLAGS = {}


def rep(m):
    REP.append(str(m)[:150])
    del REP[:-40]


try:
    import flet_webview as _fwv
    WV_CLASS = _fwv.WebView
except Exception as e:
    _fwv = None
    WV_CLASS = None
    rep("flet_webview не импортируется: " + str(e))

SESSION = requests.Session()
SESSION.trust_env = False
VERSION = "v19.6"
H_WEB = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/122.0.0.0 Mobile Safari/537.36"}
H_SRCH = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml",
}
H_API = {"User-Agent": "TirBrowser/18.2 (Android app)", "Accept": "application/json"}
STOP_Q = ("когда", "где", "кто", "что", "как", "почему", "сколько", "какой", "какая", "какие", "родился", "возраст", "лет", "такое", "это", "ли", "в", "на", "по", "о")
AD_WORDS = ("реклама", "спонсор", "купить", "скидка", "казино", "ставки", "an.yandex", "doubleclick", "cookie", "войти", "регистрация")
VIDEO_WORDS = ("рутуб", "рутьюб", "rutube", "ютуб", "ютьюб", "youtube", "youtu", "вк видео", "vk video", "vkvideo", "ok.ru", "видео")
ENGINES = {
    "ddg": ("DuckDuckGo (работает без JS)", "https://duckduckgo.com/?q={q}"),
    "bing": ("Bing (работает без JS)", "https://www.bing.com/search?q={q}"),
    "brave": ("Brave Search (нужен JS)", "https://search.brave.com/search?q={q}"),
    "startpage": ("Startpage (нужен JS)", "https://www.startpage.com/do/search?q={q}"),
    "qwant": ("Qwant (нужен JS)", "https://www.qwant.com/?q={q}"),
    "mojeek": ("Mojeek (нужен JS)", "https://www.mojeek.com/search?q={q}"),
    "google": ("Google (нужен JS)", "https://www.google.com/search?q={q}"),
    "yandex": ("Яндекс (нужен JS)", "https://yandex.ru/search/?text={q}"),
}
# упрощённая версия Google (с 2025 года тоже требует JS)
SIMPLE = {
    "google": "https://www.google.com/search?q={q}&gbv=1",
}
# video_ext: поисковик внутри Тира только для видеосайтов; web_search: для всех сайтов и запросов
S = {"dark": True, "text": False, "video_ext": True, "web_search": False, "engine": "ddg", "adblock": True, "simple": True}
PAL = {
    True: dict(bg="#0F172A", field="#1E293B", text="#F8FAFC", sub="#94A3B8", link="#60A5FA", btn="#334155", acc="#38BDF8", dim="#64748B"),
    False: dict(bg="#F8FAFC", field="#FFFFFF", text="#0F172A", sub="#475569", link="#2563EB", btn="#E2E8F0", acc="#0284C7", dim="#94A3B8"),
}
HISTORY = ["Европейская норка", "100 долларов", "погода в Москве", "250 * 48"]
VISITED = []
TABS = []
_ID = [0]

# Скрипт: ссылки "в новом окне" открываем в этой же вкладке + встряска для ленивой подгрузки
JS_FIX = ("(function(){try{if(window.__tir){return;}window.__tir=1;"
          "document.addEventListener('click',function(e){var a=e.target&&e.target.closest?e.target.closest('a[target]'):null;"
          "if(a){a.removeAttribute('target');}},true);"
          "window.open=function(u){if(u){location.href=u;}return null;};"
          "window.dispatchEvent(new Event('resize'));window.scrollBy(0,1);"
          "setTimeout(function(){window.scrollBy(0,-1);},60);}catch(x){}})();")

# Блокировщик рекламы: прячет известные рекламные блоки
AD_CSS = ("ins.adsbygoogle,iframe[src*='doubleclick'],iframe[src*='googlesyndication'],iframe[src*='adfox'],"
          "[id^='google_ads'],[id^='ad-'],[id^='ads-'],[id*='adfox'],[class~='ad'],[class~='ads'],[class~='advert'],"
          "[class~='adsbygoogle'],[class*='adfox'],[class*='ad-banner'],[class*='ad-slot'],[class*='advertisement'],"
          "[data-ad],[data-ad-slot],[aria-label='Реклама'],a[href*='googleadservices'],a[href*='doubleclick.net']"
          "{display:none!important}")
AD_JS = ("(function(){try{if(document.getElementById('__tir_css')){return;}var s=document.createElement('style');"
         "s.id='__tir_css';s.textContent=" + json.dumps(AD_CSS) + ";(document.head||document.documentElement).appendChild(s);}catch(x){}})();")

# Тестовая страница: покажет, работает ли JavaScript в WebView
JS_TEST_HTML = ("<html><head><meta name='viewport' content='width=device-width,initial-scale=1'></head>"
                "<body style='font-family:sans-serif;padding:24px'>"
                "<h2 id='r' style='color:#dc2626'>JavaScript ВЫКЛЮЧЕН ❌</h2><p id='u' style='color:#555'></p>"
                "<script>var r=document.getElementById('r');r.style.color='#16a34a';r.textContent='JavaScript работает ✅';"
                "document.getElementById('u').textContent=navigator.userAgent;</script></body></html>")
JS_TEST_URL = "data:text/html;charset=utf-8," + urllib.parse.quote(JS_TEST_HTML)

# Диагностика WebView: открываем обычную страницу и выводим на неё список проверок
DIAG_URL = "https://example.com/?tir-test=1"
DIAG_JS = ("(function(){try{var L=[];function ok(n,v){L.push((v?'✅ ':'❌ ')+n);}"
           "ok('JavaScript',true);"
           "try{document.cookie='tt=1';ok('Куки',document.cookie.indexOf('tt=1')>=0);}catch(e){ok('Куки',false);}"
           "try{localStorage.setItem('tt','1');ok('localStorage',localStorage.getItem('tt')==='1');}catch(e){ok('localStorage',false);}"
           "try{sessionStorage.setItem('tt','1');ok('sessionStorage',true);}catch(e){ok('sessionStorage',false);}"
           "ok('IndexedDB',!!window.indexedDB);ok('fetch',typeof fetch==='function');ok('Promise',typeof Promise==='function');"
           "ok('WebAssembly',typeof WebAssembly==='object');ok('Service Worker',!!navigator.serviceWorker);"
           "L.push('webdriver: '+navigator.webdriver);L.push('язык: '+navigator.language);"
           "L.push('экран: '+screen.width+'x'+screen.height);L.push('UA: '+navigator.userAgent);"
           "document.body.style.cssText='font-family:sans-serif;font-size:15px;padding:16px;background:#fff;color:#000';"
           "document.body.innerHTML='<h3>Диагностика WebView</h3>'+L.join('<br>');}catch(x){document.title='diag error '+x;}})();")


def new_id():
    _ID[0] += 1
    return _ID[0]


def log_versions():
    try:
        import importlib.metadata as md
        for pkg in ("flet", "flet-webview", "flet-core", "flet-runtime"):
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
    tpl = SIMPLE.get(key) if S.get("simple") else None
    return (tpl or ENGINES[key][1]).format(q=urllib.parse.quote(q))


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


def try_weather(q):
    ql = q.lower()
    if not any(w in ql for w in ("погод", "температур", "градус", "прогноз")):
        return ""
    stop = ("какая", "какой", "сегодня", "завтра", "сейчас", "погода", "погоду", "в", "во", "на", "прогноз", "температура")
    city = " ".join(w for w in re.sub(r"[^\w\s-]", " ", ql).split() if w not in stop and len(w) > 2) or "Москва"
    g = http_get("https://geocoding-api.open-meteo.com/v1/search", params={"name": city, "count": 1, "language": "ru"})
    res = g.json().get("results") if g is not None and g.status_code == 200 else None
    if not res:
        return ""
    loc = res[0]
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


def is_ad(u, t):
    return any(w in (str(u) + " " + str(t)).lower() for w in AD_WORDS)


def is_video_query(q):
    ql = q.lower()
    return any(w in ql for w in VIDEO_WORDS)


def extract_topic(q):
    words = [w for w in re.sub(r"[^\w\s-]", " ", q.lower()).split() if w not in STOP_Q and len(w) > 1]
    return " ".join(words).strip() if words else q


def get_domain(url):
    if str(url).startswith("data:"):
        return "проверка"
    return urllib.parse.urlparse(url).netloc or url[:30]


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
        r = http_get("https://ru.wikipedia.org/w/api.php", params={"action": "query", "list": "search", "srsearch": extract_topic(q), "srlimit": 6, "format": "json", "utf8": 1}, headers=H_API)
        items = r.json().get("query", {}).get("search", []) if r is not None and r.status_code == 200 else []
        for w in items:
            wt, ws = w.get("title", ""), clean_txt(w.get("snippet", ""))
            out_list.append({"src": "Вики", "url": "https://ru.wikipedia.org/wiki/" + urllib.parse.quote(wt), "title": wt, "snip": ws})
        rep("Вики: %d (ответ %s)" % (len(out_list), "нет" if r is None else r.status_code))
    except Exception as e:
        rep("Вики: " + str(e)[:50])


def web_one(name, url, params, sel, out):
    try:
        r = http_get(url, params=params, headers=H_SRCH, timeout=(4.0, 8.0))
        if r is None or r.status_code != 200:
            rep(name + ": " + ("нет ответа" if r is None else str(r.status_code)))
            return
        if BeautifulSoup is None:
            rep(name + ": нет bs4")
            return
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.select(sel[0]) or soup.select(sel[1]):
            u = html_mod.unescape(a.get("href", ""))
            if u.startswith("//"):
                u = "https:" + u
            if "bing.com/ck/a" in u:
                b = urllib.parse.parse_qs(urllib.parse.urlparse(u).query).get("u", [""])[0][2:]
                try:
                    u = base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)).decode()
                except Exception:
                    continue
            t = a.get_text(" ", strip=True)
            dom = get_domain(u)
            if len(out) < 6 and u.startswith("http") and t and "bing.com" not in dom and not is_ad(u, t):
                out.append({"src": name, "url": u, "title": t, "snip": ""})
        rep("%s: %d, %d байт, %s" % (name, len(out), len(r.text), (soup.title.string if soup.title and soup.title.string else "")[:40]))
    except Exception as e:
        rep(name + " ошибка: " + str(e)[:60])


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


def make_webview(url, on_start, on_end, on_url=None, on_err=None):
    if WV_CLASS is None:
        rep("WebView: пакета нет")
        return None
    ev = dict(on_page_started=on_start, on_page_ended=on_end)
    con = dict(ev, on_console_message=lambda e: rep("JS РАБОТАЕТ: " + str(getattr(e, "message", e.data))[:50]))
    extra = {}
    if on_url:
        extra["on_url_change"] = on_url
    if on_err:
        extra["on_web_resource_error"] = on_err
    tiers = []
    # в разных версиях Flet параметр включения JavaScript называется по-разному
    for js in ("enable_javascript", "javascript_enabled"):
        tiers.append((js, dict(con, **extra, **{js: True})))
        tiers.append((js, dict(con, **{js: True})))
        tiers.append((js, dict(ev, **{js: True})))
    tiers += [("НЕТ", con), ("НЕТ", ev), ("НЕТ", {})]
    for i, (js, kw) in enumerate(tiers):
        try:
            w = WV_CLASS(url=url, expand=True, **kw)
            if js == "НЕТ":
                rep("ВНИМАНИЕ: параметр JS не найден, WebView без него (уровень %d)" % i)
            else:
                rep("WebView OK: JS через %s (уровень %d)" % (js, i))
            for name in ("javascript_enabled", "enable_javascript"):
                try:
                    setattr(w, name, True)
                except Exception:
                    pass
            # дополнительно выставляем атрибуты напрямую (на случай другого имени в нашей версии Flet)
            for name, val in (("javascriptEnabled", "true"), ("enableJavascript", "true"),
                              ("enableJavaScript", "true"), ("javascriptMode", "unrestricted")):
                try:
                    w._set_attr(name, val)
                except Exception:
                    pass
            if not FLAGS.get("names_logged"):
                FLAGS["names_logged"] = True
                try:
                    names = [n for n in dir(w) if not n.startswith("_") and ("java" in n.lower() or "script" in n.lower())]
                    rep("JS-имена: " + ",".join(names)[:140])
                except Exception:
                    pass
            return w
        except Exception as e:
            rep("WebView %d: %s" % (i, str(e)[:70]))
    return None


def force_js(wv):
    # если у WebView есть метод переключения режима JS, включаем его
    fn = getattr(wv, "set_javascript_mode", None)
    if not fn:
        return
    mode = getattr(getattr(_fwv, "JavaScriptMode", None), "UNRESTRICTED", None)
    for m in (mode, "unrestricted"):
        if m is None:
            continue
        try:
            fn(m)
            if not FLAGS.get("mode_logged"):
                FLAGS["mode_logged"] = True
                rep("set_javascript_mode: ок")
            return
        except Exception as ex:
            rep("set_javascript_mode: " + str(ex)[:60])


def P(k):
    return PAL[S["dark"]].get(k, k)


def load_state(page):
    try:
        d = json.loads(page.client_storage.get("tir3") or "{}")
        S.update(d.get("S", {}))
        HISTORY[:] = d.get("H", HISTORY)
        VISITED[:] = d.get("V", [])
        TABS[:] = [dict(id=new_id(), title=str(t)[:40], url=u, sub=get_domain(u), wv=None) for t, u in d.get("T", [])[:60]]
    except Exception:
        pass


def save_state(page):
    try:
        page.client_storage.set("tir3", json.dumps({
            "S": S, "H": HISTORY[:12], "V": VISITED[:50],
            "T": [[t["title"], t["url"]] for t in TABS[:60]]}))
    except Exception:
        pass


def T(text, c="text", size=13, **kw):
    return ft.Text(text, color=P(c), size=size, **kw)


def B(text, fn, bg="btn", c="text"):
    return ft.ElevatedButton(text, on_click=lambda e: fn(), bgcolor=P(bg), color=P(c))


def build_ui(page: ft.Page):
    page.title = "Браузер Тир " + VERSION
    page.bgcolor = P("bg")
    page.theme_mode = ft.ThemeMode.DARK if S["dark"] else ft.ThemeMode.LIGHT
    page.padding = ft.padding.only(left=10, top=36, right=10, bottom=10)
    del page.views[1:]
    cur = {"url": "", "title": "", "wv": None, "text_loaded": False, "tab": None, "tabs_view": None, "js_logged": False}
    if S.get("engine") not in ENGINES:
        S["engine"] = "ddg"

    ent = ft.TextField(label="Запрос", bgcolor=P("field"), color=P("text"), border_color=P("dim"), focused_border_color="#3B82F6", expand=True, on_submit=lambda e: run_search())
    spinner = ft.ProgressRing(width=24, height=24, color=P("acc"), visible=False)
    status = T("Готов", "sub")
    results = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=8)
    chip = ft.Row([], wrap=True, spacing=8)
    count_btn = ft.OutlinedButton(str(len(TABS)), on_click=lambda e: open_tabs(), style=ft.ButtonStyle(color=P("text")))
    page.add(ft.Column([
        ft.Row([T("🌐 Tir Browser " + VERSION, "text", 16, weight=ft.FontWeight.BOLD, expand=True),
                count_btn,
                ft.IconButton(ft.Icons.SETTINGS, icon_color=P("sub"), on_click=lambda e: open_settings())]),
        ft.Row([ent, B("НАЙТИ", lambda: run_search(), "#3B82F6", "#FFFFFF")]),
        chip, ft.Row([spinner, status], spacing=8), results,
    ], expand=True))

    r_spinner = ft.ProgressRing(width=20, height=20, color=P("acc"), visible=False)
    r_body = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=10)
    r_wrap = ft.Container(r_body, expand=True, visible=False, padding=ft.padding.only(left=12, right=12, top=56, bottom=12))
    web_holder = ft.Container(expand=True)
    reader_cnt = ft.TextButton(str(len(TABS)), style=ft.ButtonStyle(color="#FFFFFF"), on_click=lambda e: open_tabs())
    menu = ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, icon_color="#FFFFFF", items=[
        ft.PopupMenuItem(text="◀ Назад по сайту", on_click=lambda e: web_back()),
        ft.PopupMenuItem(text="⟳ Обновить", on_click=lambda e: web_reload()),
        ft.PopupMenuItem(text="🗂 Вкладки", on_click=lambda e: open_tabs()),
        ft.PopupMenuItem(text="➕ Новая вкладка", on_click=lambda e: go_home(True)),
        ft.PopupMenuItem(text="📄 Текст страницы", on_click=lambda e: show_text()),
        ft.PopupMenuItem(text="🦊 В Firefox", on_click=lambda e: open_external("ff")),
        ft.PopupMenuItem(text="🌐 В браузере по умолчанию", on_click=lambda e: open_external("default")),
        ft.PopupMenuItem(text="✖ Закрыть вкладку", on_click=lambda e: close_current()),
    ])
    reader_view = ft.View("/reader", controls=[ft.SafeArea(ft.Stack([
        web_holder, r_wrap, ft.Container(r_spinner, left=12, top=12),
        ft.Container(reader_cnt, right=60, top=6, bgcolor="#88000000", border_radius=24),
        ft.Container(menu, right=6, top=6, bgcolor="#88000000", border_radius=24)], expand=True), expand=True)],
        padding=0, bgcolor=P("bg"))

    def refresh_count():
        count_btn.text = str(len(TABS))
        reader_cnt.text = str(len(TABS))
        try:
            page.update()
        except Exception:
            pass

    def track(url):
        t = cur["tab"]
        if isinstance(url, str) and url.startswith("http") and t is not None:
            t["url"] = url
            t["sub"] = get_domain(url)
            cur["url"] = url

    def on_start(e):
        track(getattr(e, "data", None))
        r_spinner.visible = True
        page.update()

    def on_url(e):
        track(getattr(e, "url", None) or getattr(e, "data", None))

    def on_err(e):
        rep("Ошибка загрузки: " + str(getattr(e, "data", e))[:100])

    def inject(wv):
        code = JS_FIX + (AD_JS if S.get("adblock") else "")
        if "tir-test=1" in str(cur["url"]):
            code += DIAG_JS
        for name in ("evaluate_javascript", "run_javascript"):
            fn = getattr(wv, name, None)
            if fn:
                try:
                    fn(code)
                    if not cur["js_logged"]:
                        cur["js_logged"] = True
                        rep("JS-вставка: " + name)
                    return
                except Exception as ex:
                    rep("JS-вставка %s: %s" % (name, str(ex)[:60]))
        if not cur["js_logged"]:
            cur["js_logged"] = True
            rep("JS-вставка: метода нет")

    def on_end(e):
        r_spinner.visible = False
        page.update()
        wv = cur["wv"]
        if wv is not None:
            inject(wv)

    def open_external(mode="default"):
        try:
            if not cur["url"]:
                return
            use_ff = mode == "ff"
            target = "firefox://open-url?url=" + urllib.parse.quote(cur["url"], safe="") if use_ff else cur["url"]
            rep("Внешний: " + ("Firefox" if use_ff else "по умолчанию"))
            page.launch_url(target)
        except Exception as e:
            rep("Внешний браузер: " + str(e)[:80])

    def web_back():
        try:
            if cur["wv"] is not None:
                cur["wv"].go_back()
        except Exception:
            pass

    def web_reload():
        if cur["tab"] is not None:
            activate(cur["tab"])

    def set_mode(m):
        web_holder.visible = (m == "web")
        r_wrap.visible = (m == "text")
        page.update()

    def show_text():
        if not cur["url"]:
            return
        set_mode("text")
        load_text()

    def load_text():
        if cur["text_loaded"]:
            return
        cur["text_loaded"] = True
        url = cur["url"]
        r_body.controls.clear()
        r_body.controls.append(T("Загружаем текст страницы...", "sub"))
        r_spinner.visible = True
        page.update()

        def worker():
            try:
                body = load_page_text(url)
            except Exception as ex:
                body = "Ошибка загрузки: " + str(ex)
            r_body.controls.clear()
            r_body.controls.append(T(body, "text", 14, selectable=True))
            r_spinner.visible = False
            page.update()

        threading.Thread(target=worker, daemon=True).start()

    def activate(tab):
        old = cur["tab"]
        if old is not None and old is not tab:
            old["wv"] = None
        cur.update(tab=tab, url=tab["url"], title=tab["title"], text_loaded=False, js_logged=False)
        wv = None if S["text"] else make_webview(tab["url"], on_start, on_end, on_url, on_err)
        tab["wv"] = wv
        cur["wv"] = wv
        r_body.controls.clear()
        web_holder.content = wv
        if reader_view not in page.views:
            page.views.append(reader_view)
        if wv is not None:
            r_spinner.visible = True
            set_mode("web")
            try:
                force_js(wv)
            except Exception:
                pass
        else:
            set_mode("text")
            load_text()

    def hide_reader():
        t = cur["tab"]
        if t is not None:
            t["wv"] = None
        web_holder.content = None
        cur.update(tab=None, wv=None, tabs_view=None)
        save_state(page)
        del page.views[1:]
        page.update()

    def go_home(focus=False):
        hide_reader()
        if focus:
            try:
                ent.focus()
            except Exception:
                pass

    def close_current():
        t = cur["tab"]
        if t in TABS:
            TABS.remove(t)
        cur["tab"] = None
        hide_reader()
        refresh_count()

    def open_link(url, title="", record=True):
        if not url.startswith(("http", "data:")):
            url = "https://" + url
        if record:
            VISITED[:] = [v for v in VISITED if v[1] != url]
            VISITED.insert(0, [(title or get_domain(url))[:60], url])
            del VISITED[50:]
        for t in TABS:
            if t["url"] == url:
                save_state(page)
                activate(t)
                return
        tab = dict(id=new_id(), title=(title or get_domain(url))[:40], url=url, sub=get_domain(url), wv=None)
        TABS.append(tab)
        while len(TABS) > 60:
            if TABS[0] is not cur["tab"]:
                TABS.pop(0)
            else:
                TABS.pop(1)
        save_state(page)
        refresh_count()
        activate(tab)

    def open_tabs():
        qs = {"v": ""}
        grid = ft.GridView(expand=True, runs_count=2, child_aspect_ratio=0.95, spacing=10, run_spacing=10, padding=ft.padding.only(top=8, bottom=8))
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
            save_state(page)
            refresh_count()
            render()

        def close_all(e=None):
            TABS.clear()
            cur["tab"] = None
            hide_reader()
            refresh_count()

        def new_tab(e=None):
            go_home(True)

        def card(t):
            active = t is cur["tab"]
            bg = "#3B82F6" if active else P("btn")
            fg = "#FFFFFF" if active else P("text")
            head = ft.Row([
                ft.Icon(ft.Icons.PUBLIC, size=18, color=fg),
                ft.Text(t["title"], expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, size=13, color=fg, weight=ft.FontWeight.BOLD),
                ft.IconButton(ft.Icons.CLOSE, icon_size=18, icon_color=fg, on_click=lambda e, tt=t: close_t(tt)),
            ], spacing=4)
            body = ft.Container(
                ft.Column([ft.Text(t.get("sub") or get_domain(t["url"]), size=14, color=P("text"), weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
                           ft.Text(t["url"][:70], size=10, color=P("sub"), max_lines=3, overflow=ft.TextOverflow.ELLIPSIS, text_align=ft.TextAlign.CENTER)],
                          alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                bgcolor=P("field"), border_radius=12, expand=True, padding=8)
            return ft.Container(ft.Column([head, body], spacing=4, expand=True), bgcolor=bg, border_radius=18, padding=6, ink=True,
                                on_click=lambda e, tt=t: pick_tab(tt))

        def render():
            q = qs["v"]
            grid.controls = [card(t) for t in reversed(TABS) if not q or q in t["title"].lower() or q in t["url"].lower()]
            cnt.value = str(len(TABS))
            page.update()

        search = ft.TextField(hint_text="Поиск по вкладкам", dense=True, border_radius=24, bgcolor=P("field"), color=P("text"),
                              border_color=P("dim"), on_change=lambda e: (qs.update(v=(e.control.value or "").lower()), render()))
        top = ft.Row([
            ft.ElevatedButton("＋ Новая", on_click=new_tab, bgcolor="#3B82F6", color="#FFFFFF"),
            ft.Container(cnt, padding=ft.padding.symmetric(horizontal=12, vertical=4), border=ft.border.all(2, P("text")), border_radius=10),
            ft.Container(expand=True),
            ft.IconButton(ft.Icons.DELETE_SWEEP, icon_color=P("sub"), tooltip="Закрыть все", on_click=close_all),
        ])
        tabs_view = ft.View("/tabs", controls=[ft.SafeArea(ft.Column([top, search, grid], expand=True), expand=True)],
                            bgcolor=P("bg"), padding=ft.padding.only(left=10, right=10, top=8, bottom=0))
        cur["tabs_view"] = tabs_view
        page.views.append(tabs_view)
        render()

    def on_pop(e):
        if len(page.views) <= 1:
            return
        top = page.views[-1]
        if top is reader_view:
            hide_reader()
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
        save_state(page)
        update_chips()
        rep("История стёрта")

    def open_settings():
        def back(e=None):
            if st_view in page.views:
                page.views.remove(st_view)
            page.update()

        def tg(key):
            def h(e):
                S[key] = e.control.value
                save_state(page)
                if key == "dark":
                    page.clean()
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
            save_state(page)

        def go_hist(u, t):
            def h(e):
                back()
                open_link(u, t)
            return h

        def go_test(e):
            back()
            open_link(JS_TEST_URL, "Проверка JS", False)

        def go_diag(e):
            back()
            open_link(DIAG_URL, "Диагностика", False)

        def do_wipe(e):
            wipe_all()
            back()
            open_settings()

        engine_grp = ft.RadioGroup(
            content=ft.Column([ft.Radio(value=k, label=ENGINES[k][0]) for k in ENGINES]),
            value=S["engine"], on_change=on_engine)
        hist_items = [ft.TextButton((t or get_domain(u))[:48], on_click=go_hist(u, t)) for t, u in VISITED[:15]]
        if not hist_items:
            hist_items = [T("Пока пусто", "sub", 13)]
        items = [
            sec("Внешний вид"),
            sw("Тёмная тема", "dark"),
            sw("Страницы как текст (вместо сайта)", "text"),
            ft.Divider(color=P("dim")),
            sec("Защита"),
            sw("🛡 Блокировщик рекламы", "adblock", "Прячет баннеры на страницах (работает, только если включён JS). Рекламу внутри видео не убирает"),
            ft.Divider(color=P("dim")),
            sec("Поиск и видео"),
            sw("🎬 Видеосайты: поисковик внутри Тира", "video_ext", "Только запросы про видеосайты (рутуб, ютуб и т.п.)"),
            sw("🌍 Все сайты и запросы: поисковик внутри Тира", "web_search", "Любой запрос открывает выдачу поисковика во встроенном браузере"),
            sw("Простая версия Google", "simple", "Google с 2025 года требует JS даже в простом виде: поможет только когда JS заработает"),
            T("Поисковик", "text", 14),
            engine_grp,
            ft.Divider(color=P("dim")),
            sec("Проверки"),
            ft.ElevatedButton("🔬 Проверить JavaScript", on_click=go_test, bgcolor="#3B82F6", color="#FFFFFF"),
            ft.ElevatedButton("🧪 Диагностика WebView", on_click=go_diag, bgcolor="#3B82F6", color="#FFFFFF"),
            ft.Divider(color=P("dim")),
            sec("История"),
            ft.Column(hist_items, spacing=0),
            ft.ElevatedButton("🗑 Стереть всё", on_click=do_wipe, bgcolor="#DC2626", color="#FFFFFF"),
            ft.Divider(color=P("dim")),
            ft.ExpansionTile(title=T("📋 Отчёт: JavaScript и поиск", "text", 14),
                             controls=[ft.Text("\n".join(REP) or "пусто: открой сайт или сделай поиск", selectable=True, size=12, color=P("sub"))]),
            T("Tir Browser " + VERSION, "dim", 11),
        ]
        st_view = ft.View("/settings", controls=[ft.ListView(items, expand=True, spacing=12, padding=16)],
                          appbar=ft.AppBar(title=ft.Text("Настройки", color=P("text")), bgcolor=P("field"),
                                           leading=ft.IconButton(ft.Icons.ARROW_BACK, icon_color=P("text"), on_click=back)),
                          bgcolor=P("bg"), padding=0)
        page.views.append(st_view)
        page.update()

    def render_card(item):
        title, url, src = item["title"][:60], item["url"], item["src"]
        results.controls.append(ft.Container(
            content=ft.Column([T("🔗 " + title, "link", 13, weight=ft.FontWeight.BOLD), T(get_domain(url) + "  •  " + src, "dim", 10)], spacing=2),
            padding=ft.padding.symmetric(horizontal=8, vertical=6), ink=True,
            on_click=lambda e, u=url, t=title: open_link(u, t)))
        if item["snip"]:
            results.controls.append(ft.Container(T(item["snip"][:120], "sub", 12), padding=ft.padding.only(left=12, right=8)))
        results.controls.append(ft.Divider(color=P("dim"), height=4))

    def run_search():
        q = (ent.value or "").strip()
        if not q:
            return
        if q not in HISTORY:
            HISTORY.insert(0, q)
            save_state(page)
            update_chips()
        if q.startswith(("http://", "https://")) or ("." in q and " " not in q):
            open_link(q)
            return
        results.controls.clear()
        spinner.visible = True
        status.value = "Ищем..."
        page.update()
        try:
            m_ans = try_math(q) or try_smart_tools(q) or try_weather(q)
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
                ans, cw = {}, []
                srcs = (
                    ("Mojeek", "https://www.mojeek.com/search", {"q": q}, ("a.title", "h2 a[href]")),
                    ("Bing", "https://www.bing.com/search", {"q": q, "setlang": "ru"}, ("li.b_algo h2 a[href]", "h2 a[href]")),
                )
                outs = [[] for _ in srcs]
                jobs = [lambda: wiki_summary(q, ans), lambda: wiki_search_cards(q, cw)] + [lambda s=s, o=o: web_one(*s, o) for s, o in zip(srcs, outs)]
                ts = [threading.Thread(target=j, daemon=True) for j in jobs]
                for t in ts:
                    t.start()
                for t in ts:
                    t.join(9.0)
                if ans.get("answer"):
                    results.controls.append(T("⚡ Быстрый ответ", "acc", 16, weight=ft.FontWeight.BOLD))
                    results.controls.append(T(ans["answer"][:400], "text", 14, selectable=True))
                results.controls.append(T("🔗 ИСТОЧНИКИ", "acc", 15, weight=ft.FontWeight.BOLD))
                mixed, seen = [], set()
                for v in [x for grp in zip(*[o + [None] * 6 for o in outs]) for x in grp] + cw[:4]:
                    if v and v["url"] not in seen:
                        seen.add(v["url"])
                        mixed.append(v)
                if not mixed:
                    results.controls.append(T("Ничего не найдено.", "sub"))
                for item in mixed[:12]:
                    render_card(item)
        except Exception:
            results.controls.append(T(traceback.format_exc(), "#F87171", 11, selectable=True))
        spinner.visible = False
        status.value = "Готово"
        page.update()

    def pick(v):
        ent.value = v
        run_search()

    def update_chips():
        chip.controls.clear()
        for h in HISTORY[:4]:
            chip.controls.append(ft.ElevatedButton(h[:20], on_click=lambda e, v=h: pick(v), bgcolor=P("btn"), color=P("acc")))
        page.update()

    update_chips()


def main(page: ft.Page):
    try:
        log_versions()
        load_state(page)
        build_ui(page)
    except Exception:
        page.controls.clear()
        page.add(ft.Text("Ошибка запуска:\n\n" + traceback.format_exc(), color="#F87171", size=12, selectable=True))
        page.update()


ft.app(target=main)