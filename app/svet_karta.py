"""Прототип /svet/karta: настоящая карта (OpenStreetMap) с ЛЭП и отметками «свет выключили/включили».
ponytail: пока макет — отметки примерные (одна, из сообщения пользователя 07.12), ЛЭП берутся из OSM в браузере
через Overpass; сервер ничего не хранит. Рабочая версия: таблица отметок + сверка с svet.schedule."""
import json
import logging
import threading
import time
import urllib.parse
import urllib.request

from fastapi.responses import HTMLResponse

from . import landing

log = logging.getLogger("joydao")
OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter")
CACHE: dict = {}  # ponytail: в памяти на сутки; ЛЭП меняются редко
CACHE_MAX = 2000  # точек; сверх — выбрасываем самую старую
BUSY = threading.BoundedSemaphore(2)  # не больше двух запросов к Overpass сразу


def lines(lat: float, lon: float) -> dict:
    """ЛЭП, подстанции и улица из примера вокруг точки — через сервер: Overpass из браузера часто отказывает."""
    lat, lon = round(lat, 2), round(lon, 2)
    hit = CACHE.get((lat, lon))
    if hit and time.time() - hit[0] < 86400:
        return hit[1]
    if not (44 <= lat <= 53 and 22 <= lon <= 41):  # только Украина
        return {"elements": []}
    if not BUSY.acquire(blocking=False):
        if hit:
            return hit[1]
        from fastapi import HTTPException
        raise HTTPException(503, "Карта линий сейчас занята. Попробуй через минуту.")
    try:
        return _load(lat, lon, hit)
    finally:
        BUSY.release()


def _load(lat: float, lon: float, hit) -> dict:
    b = f"{lat - .05},{lon - .07},{lat + .05},{lon + .07}"
    q = (f'[out:json][timeout:40];(way["power"~"^(line|minor_line|cable)$"]({b});way["power"="substation"]({b});'
         f'way["highway"]["name"~"Щепкіна|Щепкина"]({b});way["highway"][~"^old_name"~"Щепкіна|Щепкина"]({b}););out geom;')
    els = overpass(q)
    if els is None:
        return hit[1] if hit else {"elements": []}
    j = {"elements": [e for e in els if e.get("geometry")]}
    CACHE.pop((lat, lon), None)
    if len(CACHE) >= CACHE_MAX:
        CACHE.pop(next(iter(CACHE)))
    CACHE[(lat, lon)] = (time.time(), j)
    return j


def overpass(q: str, timeout: int = 60):
    """Ответ Overpass (elements) с первого живого адреса; None — все молчат."""
    for url in OVERPASS:
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": q}).encode(),
                                         headers={"User-Agent": "joydao-svet/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())["elements"]
        except Exception as e:
            log.info("Overpass %s: %s", url, e)
    return None

PAGE = """<!doctype html><html lang="ru"><head><meta charset="utf-8">%(i18n)s<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Свет: карта линий и реальная ситуация · JoyDAO</title><meta name="robots" content="noindex">%(icon)s
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>%(css)s%(hcss)s
.k{max-width:1200px;margin:0 auto;padding:24px 20px 48px;display:flex;flex-direction:column;gap:18px}
.k h1{margin:0;font-size:32px}.k .lead{margin:0;color:var(--muted);font-size:17px;max-width:720px}
.row{display:flex;flex-wrap:wrap;gap:18px;align-items:flex-start}
.mapc{flex:999 1 560px;min-width:0;background:#FFFDF8;border:1px solid var(--line);border-radius:18px;padding:12px}
#map{height:560px;border-radius:12px}
.side{flex:1 1 300px;background:#FFFDF8;border:1px solid var(--line);border-radius:18px;padding:18px;display:flex;flex-direction:column;gap:12px}
.side h2{margin:0;font-size:20px}.box{background:var(--bg,#FBF3E6);border-radius:12px;padding:12px 14px;line-height:1.5}
.side button{font:inherit;font-weight:600;font-size:17px;min-height:50px;border-radius:14px;cursor:pointer}
.b1{background:var(--acc,#1D7A5C);color:#fff;border:0}.b2{background:#FFFDF8;border:1px solid var(--line);color:inherit}
.leg{display:flex;gap:16px;flex-wrap:wrap;font-size:14px;color:var(--muted);padding:10px 4px 2px}
.leg i{display:inline-block;width:22px;height:5px;border-radius:3px;margin-right:6px;vertical-align:middle}
.src{font-size:14px;color:var(--muted)}.st{font-size:14px;color:var(--muted)}
.leaflet-tile-container img{width:256.5px!important;height:256.5px!important;mix-blend-mode:plus-lighter}
.ex{align-self:flex-start;background:#FBE9D2;color:#7A4A0E;border-radius:999px;padding:5px 12px;font-size:14px;font-weight:600}
</style></head><body>%(header)s
<main class="k"><span class="ex">Макет · пример данных</span>
<h1>Свет: карта линий и реальная ситуация</h1>
<p class="lead">Линии электропередачи на карте улиц. Жители отмечают, когда свет выключили и включили, и линии рядом подсвечиваются: так видно, где жизнь расходится с графиком.</p>
<div class="row"><section class="mapc"><div id="map" role="region" aria-label="Карта улиц и линий электропередачи"></div>
<div class="leg"><span><i style="background:#2E9A62"></i>Свет есть</span><span><i style="background:#3E4A52"></i>Света нет</span><span><i style="background:#E39A3B"></i>Не так, как в графике</span><span><i style="background:#9AA3A8"></i>Мало отметок</span></div>
<p class="st" id="st">Загружаю линии электропередачи из OpenStreetMap…</p></section>
<aside class="side"><h2>Отметь свет у себя</h2>
<div class="box"><b>Мукачево, Щепкіна 17 · очередь 1.2</b><br><span class="src">По графику сегодня света нет 13:30–16:30 и 19:30–22:30</span></div>
<button class="b1" type="button" data-m="off">Свет выключили</button><button class="b2" type="button" data-m="on">Свет включили</button>
<p class="box" id="ok" hidden></p>
<p class="src">Отмечать могут пользователи бота @JOYDAO_bot: один человек — один адрес. Точный адрес на карте никто не видит, только линию рядом.</p>
<p class="src">Пример на карте: 7 декабря в 16:30–17:00 на Щепкіна свет пропал вне графика — линии рядом оранжевые.</p></aside></div>
<p class="src">Карта © участники OpenStreetMap. Линии электропередачи — данные OpenStreetMap, могут быть неполными.</p></main>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>(function(){var C=[48.4394,22.7178],m=L.map("map").setView(C,14),st=document.getElementById("st");
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,attribution:"© OpenStreetMap"}).addTo(m);
function d(a,p){var k=Math.cos(a[0]*Math.PI/180);return Math.hypot((a[0]-p.lat)*111,(a[1]-p.lon)*111*k)}
fetch("/svet/lines?lat="+C[0]+"&lon="+C[1]).then(function(r){return r.json()}).then(function(j){
 var ws=j.elements.filter(function(e){return e.geometry}),me=null;
 ws.forEach(function(e){if(e.tags.highway){var g=e.geometry[Math.floor(e.geometry.length/2)];me=me||[g.lat,g.lon]}});
 var n=0;ws.forEach(function(e){var t=e.tags,ll=e.geometry.map(function(p){return [p.lat,p.lon]});
  if(t.power==="substation")return L.polygon(ll,{color:"#1F2A24",weight:1,fillColor:"#F3E8CF",fillOpacity:.9}).bindTooltip("Подстанция"+(t.name?": "+t.name:"")).addTo(m);
  if(t.highway)return;n++;
  var near=me&&e.geometry.some(function(p){return d(me,p)<.5}),hv=t.power==="line";
  L.polyline(ll,{color:near?"#E39A3B":"#2E9A62",weight:hv?5:3,opacity:.9}).bindTooltip((hv?"ЛЭП":"Линия 0,4–10 кВ")+(t.voltage?" · "+(+t.voltage/1000)+" кВ":"")+(near?" · рядом отметка: свет пропал вне графика":"")).addTo(m)});
 if(me){L.circleMarker(me,{radius:9,color:"#fff",weight:3,fillColor:"#E39A3B",fillOpacity:1}).bindTooltip("Отметка жителя: 16:30–17:00 без света вне графика").addTo(m)}
 st.textContent=n?"Линий на карте: "+n+". Наведи на линию, чтобы увидеть подробности.":"В OpenStreetMap здесь пока мало линий — их можно дорисовать."}).catch(function(){st.textContent="Не получилось загрузить линии. Обнови страницу через минуту."});
document.querySelectorAll("[data-m]").forEach(function(x){x.onclick=function(){var o=document.getElementById("ok"),t=new Date().toTimeString().slice(0,5);
 o.hidden=false;o.textContent=(x.dataset.m==="off"?"Отметили: свет выключили в ":"Отметили: свет включили в ")+t+". В макете отметка не сохраняется."}})})()</script>
%(tg)s</body></html>"""


def page() -> HTMLResponse:
    return HTMLResponse(PAGE % {"i18n": landing.I18N, "icon": landing.ICON, "css": landing.CSS, "hcss": landing.HEADER_CSS,
                                "header": landing.header("/svet"), "tg": landing.tg_js()})
