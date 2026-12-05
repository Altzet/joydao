"""Игра «Ну-ну» отдаётся как страница."""
import os

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import api  # noqa: E402


def test_nunu_page():
    r = TestClient(api.app).get("/nunu")
    assert r.status_code == 200 and "Ну-ну" in r.text


def test_nunu_stage1():
    """Этап 1: лестница уровней, «Проехали», мост вместо счёта, шаг недели."""
    t = TestClient(api.app).get("/nunu").text
    for marker in ("const C0=[", "const C1=[", "const DEEP=[", "Проехали", "function bridge(", "function stepWeek(", "Семена намерений</h1>", "const LADDER=b=>b<10?0:b<30?1:b<60?2:3", "function bottleNew(", "const E1=[", "const ES=[", "r.className=s.e?\"duo\""):
        assert marker in t
    assert "очков из" not in t


def test_my_plot():
    """«Мой участок» (раздел «Динамическое равновесие»): кнопка на карточке своего острова, анкета уходит на сервер вместе с садом."""
    t = TestClient(api.app).get("/nunu").text
    for marker in ('btn("pl","🏡 Мой участок")', "function plotHome(", '"nunu-plot":typeof PS==="object"&&PS.guest?PS.guest.own:plot', "DeviceOrientation", "LocationManager",
                   "function plotMap(", "function pSun(", "function pMode(", "function pEdgeSeg(", "function pSlope(", "function merge3(", "base:sync.rev", "function markSeed(", "loc?plotMap({fresh:", "function pPoly(", "function pPlace(", "function pMeasure(", "/nunu/api/tile/", "function pMig(", "function plot3d(", "three@0.170.0", "function pD3Panel(", "function pWinAuto(", "function pDwTap(", "function pRoofSpan(", "const DECK1=", "NUNU_CFG", "function goalTree(", "nunu-goals", "function subForm(", "nunu-seen", "pWalls=o=>", "function pLockUI(", "function guestGo("):
        assert marker in t
