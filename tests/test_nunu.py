"""Игра «Ну-ну» отдаётся как страница."""
import os

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import pause  # noqa: E402


def test_nunu_page():
    r = TestClient(pause.app).get("/nunu")
    assert r.status_code == 200 and "Ну-ну" in r.text


def test_nunu_stage1():
    """Этап 1: лестница уровней, «Проехали», мост вместо счёта, шаг недели."""
    t = TestClient(pause.app).get("/nunu").text
    for marker in ("const C0=[", "const C1=[", "const DEEP=[", "Проехали", "function bridge(", "function stepWeek(", "!loc&&\"where\"", "Семена намерений</h1>", "const LADDER=b=>b<10?0:b<30?1:b<60?2:3", "function bottleNew(", "const E1=[", "const ES=[", "r.className=s.e?\"duo\""):
        assert marker in t
    assert "очков из" not in t


def test_my_plot():
    """«Мой участок» (раздел «Динамическое равновесие»): кнопка в паспорте своего острова, анкета уходит на сервер вместе с садом."""
    t = TestClient(pause.app).get("/nunu").text
    for marker in ('tile("pl","plot","Мой участок"', "function plotHome(", '"nunu-plot":typeof PS==="object"&&PS.guest?PS.guest.own:plot', "DeviceOrientation", "LocationManager",
                   "function plotMap(", "function plotQuick(", "function pLay(", "function pSun(", "function pMode(", "function pEdgeSeg(", "function pSlope(", "function merge3(", "base:sync.rev", "function markSeed(", "loc?plotMap({fresh:", "function pPoly(", "function pPlace(", "function pMeasure(", "/nunu/api/tile/", "function pMig(", "function plot3d(", "three@0.170.0", "function pD3Panel(", "function pWinAuto(", "function pDwTap(", "function pRoofSpan(", "const DECK1=", "NUNU_CFG", "function goalTree(", "nunu-goals", "function subForm(", "nunu-seen", "pWalls=o=>", "function pLockUI(", "function guestGo("):
        assert marker in t


def test_every_card_asks_about_friend():
    """23.12: в партии «отвечаем друг за друга» вопрос говорит прямо о друге. У каждой карточки игры есть такой вопрос (FQ) с именем и столько же ответов."""
    import json
    import re
    from pathlib import Path
    t = (Path(__file__).resolve().parent.parent / "static" / "nunu.html").read_text(encoding="utf-8")

    def arr(name):
        a = t.index(f"const {name}=[") + len(f"const {name}=")
        return json.JSONDecoder().raw_decode(re.sub(r",\s*\]", "]", t[a:a + 60000]))[0]
    fq = json.JSONDecoder().raw_decode(t[t.index("const FQ=") + 9:])[0]
    cards = {a[0]: len(a[1]) for n in ("C0", "CT", "EYE") for a in arr(n)}
    cards |= {a[1]: len(a[2]) for a in arr("C3")} | {a[1]: 6 for a in arr("S")}
    assert cards.keys() == fq.keys()
    bad = [q for q, v in fq.items() if v[0].count("{}") != 1 or v[1] not in (0, 1) or len(v) > 2 and len(v[2]) != cards[q]]
    assert not bad, bad
