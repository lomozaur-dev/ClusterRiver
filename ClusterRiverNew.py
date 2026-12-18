# cluster_merged.py — pyqtgraph: кластеры, свечи, объёмы, зоны,
# паттерны, дивергенции, метки баров, тренды, сканер по всем парам
import datetime as dt
import glob
import os
import sys
import time
import traceback
from collections import defaultdict

import numpy as np
import MetaTrader5 as mt5
from psutil import process_iter

import pyqtgraph as pg
from pyqtgraph.Qt import QtWidgets, QtCore, QtGui
import faulthandler
faulthandler.enable()


# ====================== НАСТРОЙКИ ======================
SYMBOL = "EURUSD"
CLUSTER_STEP = {"M1": 5, "M5": 5, "M15": 8, "M30": 24, "H1": 24, "H4": 120, "D1": 500}
HISTORY_DAYS = {"M1": 1, "M5": 1, "M15": 1, "M30": 1, "H1": 7, "H4": 30, "D1": 30}
MAX_HISTORY_DAYS = max(HISTORY_DAYS.values())
VIEW_BARS = 40
SHIFT_BARS = 20
REFRESH_MS = 300
REDRAW_MS = 700
TIMEFRAMES = {
    "M1": (mt5.TIMEFRAME_M1, 60), "M5": (mt5.TIMEFRAME_M5, 300),
    "M15": (mt5.TIMEFRAME_M15, 900), "M30": (mt5.TIMEFRAME_M30, 1800),
    "H1": (mt5.TIMEFRAME_H1, 3600), "H4": (mt5.TIMEFRAME_H4, 14400),
    "D1": (mt5.TIMEFRAME_D1, 86400),
}
ORDER = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"]
ORDER_NAMES = {mt5.ORDER_TYPE_BUY_LIMIT: "Buy Limit",
               mt5.ORDER_TYPE_SELL_LIMIT: "Sell Limit",
               mt5.ORDER_TYPE_BUY_STOP: "Buy Stop",
               mt5.ORDER_TYPE_SELL_STOP: "Sell Stop",
               mt5.ORDER_TYPE_BUY_STOP_LIMIT: "Buy StopLimit",
               mt5.ORDER_TYPE_SELL_STOP_LIMIT: "Sell StopLimit"}
SYMBOLS = [
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF",
    "AUDUSD", "USDCAD", "NZDUSD",
    "EURGBP", "EURJPY", "EURCHF", "EURAUD", "EURCAD", "EURNZD",
    "GBPJPY", "GBPCHF", "GBPAUD", "GBPCAD", "GBPNZD",
    "AUDJPY", "AUDNZD", "AUDCAD", "AUDCHF",
    "NZDJPY", "NZDCAD", "NZDCHF",
    "CADJPY", "CADCHF", "CHFJPY",
]
CANDLE_WIDTH = {"M1": 18, "M5": 60, "M15": 170, "M30": 340,
                "H1": 650, "H4": 2600, "D1": 10400}
DELTA_GOLD = {"M1": 30, "M5": 70, "M15": 200, "M30": 500,
              "H1": 1000, "H4": 4000, "D1": 20000}
PERIOD_SEC = {"M5": 1800, "M15": 14400, "M30": 86400}
ZONE_BARS = {"M1": 4, "M5": 5, "M15": 6, "M30": 10, "H1": 10, "H4": 10, "D1": 10}
ZONE_TICKS = {"M1": 2, "M5": 3, "M15": 4, "M30": 5, "H1": 5, "H4": 5, "D1": 5}
GLOBAL_TOP = 2        # сколько глобальных зон держать на графике
VA_SHARE = 0.70
POC_SHARE = 0.30
MIN_IMB_STEPS = 3
IMB_EATEN = 0.5
IMB_MAX_AGE = 24
MIN_OB_STEPS = 3
OB_EATEN = 0.5
LIQ_MAX_MARKS = 5
LIQ_VOL_SHARE = 0.6
TREND_TFS = ["H1", "H4", "D1"]
TREND_EMA = 20
TREND_FLAT_PTS = 30
SCAN_TFS = {"M1": 9, "M5": 9, "M15": 9, "M30": 9, "H1": 9}
SCAN_INTERVAL = 300
DRAG_SPEED = 200.0    # сколько пикселей тяги = изменение диапазона в 2 раза
MORDA_TOL = 0.5
MORDA_AWAY = 2.0
MARK_OFF = 3
LEVEL_TOP = 5
NEAR_PTS = 30        # пунктов до ТП/СЛ, ближе которых они подсвечиваются
HINT_EDGE = 0.25      # край свечи: верх/низ — 25% её диапазона
MARKS_MODES = ["выкл", "Бары", "Подсказки"]
BG = "#0d1117"
TEXT_C = "#e6edf3"
GRID_C = "#30363d"
UP_C = "#26a69a"
DOWN_C = "#ef5350"
POC_C = "#f0b429"
PERIOD_C = "#8b949e"
VA_C = "#f0883e"
IMB_C = "#58a6ff"
OB_C = "#bc8cff"
GOLD_ZONE_C = "#ffd54f"
GOLD_C = "#ffd54f"
STOP_C = "#e3b341"
DRIVE_C = "#3fb950"
DIV_BULL_C = "#3fb950"
DIV_BEAR_C = "#ef5350"
MORDA_C = "#f0b429"
PAT_C = "#ffffff"
SCAN_ALERT_C = "#ffd54f"
PANEL_NONE_C = "#8b949e"

BAR_LABELS = {
    "SU1": "Торм. бычий с дыркой", "SU2": "Торм. бычий",
    "SD1": "Торм. медв. с дыркой", "SD2": "Торм. медв.",
    "DU1": "Толчок бычий (хвост)", "DU2": "Толчок бычий",
    "DU3": "Подталк бычий", "PU": "Притормаж бычий",
    "DD1": "Толчок медв. (хвост)", "DD2": "Толчок медв.",
    "DD3": "Подталк медв.", "PD": "Притормаж медв.",
}
DEFAULT_MT5_PATHS = [
    r"C:\Program Files\MetaTrader 5\terminal64.exe",
    r"C:\Program Files (x86)\MetaTrader 5\terminal64.exe",
]
CONFIG_NAME = "mt5_path.txt"

# ====================== СОСТОЯНИЕ ======================
point = None
current_tf = "M5"
tick_chunks = []
clusters = []            # [t0, t1, levels, delta]
cluster_map = {}
view_end = None
following = True
last_processed_msc = 0
prev_price_state = None
new_bar_seen = False
rates_cache = {"tf": None, "rates": None, "ts": 0.0, "count": 0}
bar_x = {}
candle_by_time = {}
num_mode = "max"       # "sides" — buy+sell в ячейках; "max" — только POC
marks_on = False
poc_zones_on = True
patterns_on = True
patterns_last = True
zoom_y = 1.0
view_bars_cur = VIEW_BARS
in_set_range = False
force_view = True
last_redraw_ts = 0.0
view_x = (0.0, 1.0)
view_y = (0.0, 1.0)
vol_max = 1e-9
cluster_step_price = 1e-5
cur_tf_sec = 300
vol_cache = defaultdict(lambda: [0.0, 0.0, 0])
vol_vmax = 0.0
vol_hot = None
vol_hot_rate = 0.0
vol_hot2 = None
vol_hot2_rate = 0.0
vah_level = None
val_level = None
poc_zones = []
imb_zones = []
global_zones = []
ob_zones = []
liq_marks = []
trend_lines = []
last_pattern = None
scan_alerts = []
scan_last_slot = -1
scan_found = {}        # {(символ, ТФ): [паттерны сканера]}
patterns_cache = {"key": None, "items": []}   # сканер паттернов из истории, кэша
pos_items = []          # элементы линий сделок на графике
marks_idx = 1        # старт: «Бары», как раньше
mt5_path = None          # путь найденного terminal64.exe
last_reconnect = 0.0     # время последней попытки переподключения


# ====================== MT5 ======================
def find_mt5_path():
    here = os.path.dirname(os.path.abspath(sys.argv[0]))
    cfg = os.path.join(here, CONFIG_NAME)
    if os.path.isfile(cfg):
        with open(cfg, encoding="utf-8") as f:
            p = f.read().strip().strip('"')
        if p and os.path.isfile(p):
            return p
        print(f"Внимание: в {CONFIG_NAME} указан несуществующий путь — игнорирую")
    p = os.environ.get("MT5_PATH")
    if p and os.path.isfile(p):
        return p
    for p in DEFAULT_MT5_PATHS:
        if os.path.isfile(p):
            return p
    for proc in process_iter(["name", "exe"]):
        if proc.info["name"] and proc.info["name"].lower() == "terminal64.exe":
            return proc.info["exe"]
    for drive in ("C:\\", "D:\\"):
        for p in glob.glob(os.path.join(drive, "**", "terminal64.exe"),
                           recursive=True):
            if "metatrader" in p.lower():
                return p
    return None

def select_symbol():
    global point
    info = mt5.symbol_info(SYMBOL)
    if info is None:
        return False
    if not info.visible:
        if not mt5.symbol_select(SYMBOL, True):
            return False
        info = mt5.symbol_info(SYMBOL)
    if not info.point:
        for _ in range(10):
            time.sleep(0.5)
            info = mt5.symbol_info(SYMBOL)
            if info is not None and info.point:
                break
        else:
            print(f"Символ {SYMBOL}: point не получен")
            return False
    point = info.point
    return True

def init_mt5():
    global point, mt5_path
    mt5_path = find_mt5_path()
    if mt5_path is None:
        raise SystemExit(
            "terminal64.exe не найден. Укажите путь в файле "
            f"{CONFIG_NAME} рядом с программой или в переменной окружения MT5_PATH")
    print(f"Терминал: {mt5_path}")
    if not mt5.initialize(path=mt5_path):
        raise SystemExit(f"MT5 не подключился: {mt5.last_error()}")
    if not select_symbol():
        all_symbols = [s.name for s in (mt5.symbols_get() or [])]
        print(f"Символ '{SYMBOL}' не найден. Примеры: {all_symbols[:15]}")
        mt5.shutdown()
        raise SystemExit(1)
    term = mt5.terminal_info()
    print(f"Терминал: {term.name} | Символ: {SYMBOL} | point: {point}")

def utc_naive(ts):
    return dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).replace(tzinfo=None)

def all_ticks():
    if not tick_chunks:
        return None
    if len(tick_chunks) > 1:
        tick_chunks[:] = [np.concatenate(tick_chunks)]
    return tick_chunks[0]

def step_points():
    return CLUSTER_STEP[current_tf]

def load_history():
    global tick_chunks
    ticks_to = int(time.time()) + 86400      # сутки вперёд — MT5 сам обрежет лишнее
    ticks_from = ticks_to - MAX_HISTORY_DAYS * 86400 - 86400
    print("Загрузка тиков из истории...")
    raw = mt5.copy_ticks_range(SYMBOL, ticks_from, ticks_to, mt5.COPY_TICKS_ALL)
    if raw is None or len(raw) == 0:
        print("Тиков за период нет (выходные или малая глубина истории брокера).")
        tick_chunks = []
        return
    tick_chunks = [raw]
    print(f"Загружено тиков: {len(raw)}")

def now_tick_msc():
    t = mt5.symbol_info_tick(SYMBOL)
    return int(t.time_msc) if t else 0

def sync_to_now():
    """Дотягивает тики до последнего тика терминала."""
    if not tick_chunks:
        return
    last_msc = int(tick_chunks[-1]["time_msc"][-1])
    now_msc = now_tick_msc()
    if now_msc <= 0:
        return
    gap = (now_msc - last_msc) / 1000
    print(f"История кончается: {utc_naive(last_msc / 1000):%d.%m %H:%M}, "
          f"терминал на: {utc_naive(now_msc / 1000):%d.%m %H:%M}, "
          f"отставание {gap:.0f} с")
    for _ in range(60):
        if now_msc - last_msc < 15_000:
            return
        ticks = mt5.copy_ticks_from(SYMBOL, last_msc // 1000, 50000,
                                    mt5.COPY_TICKS_ALL)
        if ticks is None or len(ticks) == 0:
            return
        fresh = ticks[ticks["time_msc"] > last_msc]
        if len(fresh) == 0:
            return
        tick_chunks.append(fresh)
        absorb_new_ticks(fresh, TIMEFRAMES[current_tf][1])
        new_last = int(fresh["time_msc"][-1])
        if new_last <= last_msc:
            return
        last_msc = new_last

def fmt_price(sym, val):
    si = mt5.symbol_info(sym)
    d = si.digits if si else 5
    return f"{val:.{d}f}"

def positions_html():
    poss = mt5.positions_get() or []
    if not poss:
        return "<span style='color:#8b949e'>Сделок нет</span>"
    th = "style='padding:0 18px 0 0;color:#8b949e;font-size:8pt;text-align:center'"
    head = (f"<tr><th {th}>Пара</th><th {th}>Сделка</th>"
            f"<th {th}>Открытие</th><th {th}>Цена</th>"
            f"<th {th}>TP</th><th {th}>SL</th><th {th}>Profit</th></tr>")
    rows = []
    for p in poss:
        si = mt5.symbol_info(p.symbol)
        d = si.digits if si else 5
        pt = si.point if si else 1e-5
        side = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
        tick = mt5.symbol_info_tick(p.symbol)
        cur = tick.bid if tick and tick.bid > 0 else None

        def cell(level, color):
            if not level:
                return f"<span style='color:{PERIOD_C}'>---</span>"
            near = cur is not None and abs(cur - level) <= NEAR_PTS * pt
            txt = f"{level:.{d}f}"
            if near:
                return (f"<span style='color:{color};font-weight:bold;"
                        f"background:#5a3a20'>&#9888; {txt}</span>")
            return f"<span style='color:{color}'>{txt}</span>"

        profit_c = UP_C if p.profit >= 0 else DOWN_C
        cur_s = fmt_price(p.symbol, cur) if cur is not None else "---"
        td = "style='padding:0 18px 0 0;white-space:nowrap'"
        td_c = f"style='padding:0 18px 0 0;color:#8b949e;text-align:center'"
        rows.append(
            "<tr>"
            f"<td {td}>{p.symbol}</td>"
            f"<td {td}>{side} {p.volume:.2f}</td>"
            f"<td {td}>{fmt_price(p.symbol, p.price_open)}</td>"
            f"<td {td}>{cur_s}</td>"
            f"<td {td}>{cell(p.tp, UP_C)}</td>"
            f"<td {td}>{cell(p.sl, DOWN_C)}</td>"
            f"<td {td}><span style='color:{profit_c};font-weight:bold'>"
            f"{p.profit:+.2f}</span></td>"
            "</tr>")

    return ("<table cellspacing='0' cellpadding='0'>"
            + head + "".join(rows) + "</table>")

def orders_html():
    orders = mt5.orders_get() or []
    if not orders:
        return f"<span style='color:{PERIOD_C}'>Отложенных нет</span>"
    ONAMES = {mt5.ORDER_TYPE_BUY_LIMIT: "Buy Limit",
              mt5.ORDER_TYPE_SELL_LIMIT: "Sell Limit",
              mt5.ORDER_TYPE_BUY_STOP: "Buy Stop",
              mt5.ORDER_TYPE_SELL_STOP: "Sell Stop"}
    th = "style='padding:0 18px 0 0;color:#8b949e;font-size:8pt;text-align:center'"
    head = (f"<tr><th {th}>Пара</th><th {th}>Тип</th><th {th}>Объём</th>"
            f"<th {th}>Цена</th><th {th}>TP</th><th {th}>SL</th>"
            f"<th {th}>Ticket</th></tr>")
    rows = []
    for o in orders:
        si = mt5.symbol_info(o.symbol)
        d = si.digits if si else 5
        td = "style='padding:0 18px 0 0;white-space:nowrap'"
        rows.append(
            "<tr>"
            f"<td {td}>{o.symbol}</td>"
            f"<td {td}>{ONAMES.get(o.type, o.type)}</td>"
            f"<td {td}>{o.volume_current:.2f}</td>"
            f"<td {td}>{o.price_open:.{d}f}</td>"
            f"<td {td}>{fmt_price(o.symbol, o.tp) if o.tp else '---'}</td>"
            f"<td {td}>{fmt_price(o.symbol, o.sl) if o.sl else '---'}</td>"
            f"<td {td}>{o.ticket}</td>"
            "</tr>")
    return ("<table cellspacing='0' cellpadding='0'>"
            + head + "".join(rows) + "</table>")

def update_positions():
    html = positions_html() + "<br>" + orders_html()
    if html == getattr(pos_edit, "_last_html", None):
        return
    sb = pos_edit.verticalScrollBar()
    pos = sb.value()
    was_max = (pos >= sb.maximum())
    pos_edit.setHtml(html)
    pos_edit._last_html = html
    QtCore.QTimer.singleShot(0, lambda: sb.setValue(pos if not was_max
                                                    else sb.maximum()))


# ====================== ТОРГОВЛЯ ======================
TRADE_MAGIC = 7777001
TRADE_DEVIATION = 20          # пункты допустимого проскальзывания для рынка
TRADE_COMMENT = "ClusterRiver"
ORDER_KINDS = ["Рынок BUY", "Рынок SELL",
               "Buy Limit", "Sell Limit", "Buy Stop", "Sell Stop"]

def _fillings_for(sym):
    """Режимы заливки, которые терминал принимает по символу."""
    si = mt5.symbol_info(sym)
    fm = getattr(si, "filling_mode", 0) if si else 0
    out = []
    if fm & 1:
        out.append(mt5.ORDER_FILLING_FOK)
    if fm & 2:
        out.append(mt5.ORDER_FILLING_IOC)
    out.append(mt5.ORDER_FILLING_RETURN)
    return out

def send_order(sym, kind, lot, price, tp, sl):
    si = mt5.symbol_info(sym)
    if si is None or si.point == 0:
        print(f"Символ {sym} недоступен для торговли")
        return False
    tick = mt5.symbol_info_tick(sym)
    if tick is None or tick.bid <= 0:
        print("Нет тика — цену не получить")
        return False
    lot = round(lot / si.volume_step) * si.volume_step
    lot = max(si.volume_min, min(si.volume_max, lot))
    market = kind in ("Рынок BUY", "Рынок SELL")
    pmap = {"Buy Limit": mt5.ORDER_TYPE_BUY_LIMIT,
            "Sell Limit": mt5.ORDER_TYPE_SELL_LIMIT,
            "Buy Stop": mt5.ORDER_TYPE_BUY_STOP,
            "Sell Stop": mt5.ORDER_TYPE_SELL_STOP}
    if market:
        action = mt5.TRADE_ACTION_DEAL
        side = (mt5.ORDER_TYPE_BUY if kind == "Рынок BUY"
                else mt5.ORDER_TYPE_SELL)
        px = tick.ask if side == mt5.ORDER_TYPE_BUY else tick.bid
    else:
        action = mt5.TRADE_ACTION_PENDING
        side = pmap[kind]
        if price is None:
            print("Для отложенного ордера укажите цену")
            return False
        px = round(price, si.digits)
        bad = ((side == mt5.ORDER_TYPE_BUY_LIMIT and px >= tick.ask) or
               (side == mt5.ORDER_TYPE_SELL_LIMIT and px <= tick.bid) or
               (side == mt5.ORDER_TYPE_BUY_STOP and px <= tick.ask) or
               (side == mt5.ORDER_TYPE_SELL_STOP and px >= tick.bid))
        if bad:
            print(f"{kind}: цена {px:.{si.digits}f} не с той стороны рынка "
                  f"(ask {tick.ask:.{si.digits}f}, bid {tick.bid:.{si.digits}f})")
            return False
    buys = side in (mt5.ORDER_TYPE_BUY, mt5.ORDER_TYPE_BUY_LIMIT,
                    mt5.ORDER_TYPE_BUY_STOP)
    if tp is not None and ((buys and tp <= px) or (not buys and tp >= px)):
        print("TP стоит не с той стороны — проверьте цену")
        return False
    if sl is not None and ((buys and sl >= px) or (not buys and sl <= px)):
        print("SL стоит не с той стороны — проверьте цену")
        return False
    for filling in _fillings_for(sym):
        req = dict(action=action, symbol=sym, volume=lot, type=side,
                   price=round(px, si.digits),
                   sl=round(sl, si.digits) if sl else 0.0,
                   tp=round(tp, si.digits) if tp else 0.0,
                   deviation=TRADE_DEVIATION, magic=TRADE_MAGIC,
                   comment=TRADE_COMMENT,
                   type_time=mt5.ORDER_TIME_GTC,
                   type_filling=filling)
        res = mt5.order_send(req)
        if res is None:
            print(f"order_send вернул None: {mt5.last_error()}")
            continue
        if res.retcode == mt5.TRADE_RETCODE_DONE:
            ex = (f" по {res.price:.{si.digits}f}" if market
                  else " — ордер поставлен")
            print(f"OK: {kind} {lot:.2f} {sym} @{px:.{si.digits}f}{ex}, "
                  f"ticket {res.order}")
            update_positions()
            return True
        if res.retcode != mt5.TRADE_RETCODE_INVALID_FILL:
            print(f"Отказ: retcode {res.retcode} — {res.comment}")
            return False
    print("Ни один режим заливки не принят брокером")
    return False

# ====================== КЛАСТЕРЫ ======================
def build_clusters(tf_sec):
    """Полная пересборка кластеров из кэша тиков (векторизовано)."""
    global clusters, view_end, cluster_map, last_processed_msc, prev_price_state
    clusters, cluster_map = [], {}
    last_processed_msc, prev_price_state = 0, None
    raw = all_ticks()
    if raw is None:
        view_end = None
        return
    cutoff = int(raw["time_msc"][-1]) - HISTORY_DAYS[current_tf] * 86400 * 1000
    raw = raw[raw["time_msc"] >= cutoff]
    if len(raw) == 0:
        view_end = 0
        return
    tms = raw["time_msc"].astype(np.int64)
    price = np.where(raw["bid"] > 0, raw["bid"], (raw["bid"] + raw["ask"]) / 2)
    vol = np.where(raw["volume"] > 0, raw["volume"], 1.0)
    side = np.full(len(raw), -1, dtype=np.int8)
    side[(raw["flags"] & mt5.TICK_FLAG_BUY) != 0] = 0
    side[(raw["flags"] & mt5.TICK_FLAG_SELL) != 0] = 1
    noflag = side < 0
    if noflag.any():
        prev_p = np.empty(len(raw), dtype=price.dtype)
        prev_p[0] = np.nan
        prev_p[1:] = price[:-1]
        with np.errstate(invalid="ignore"):
            side[noflag] = (price[noflag] >= prev_p[noflag]).astype(np.int8)
        if noflag[0]:
            side[0] = -1
    keep = side >= 0
    keep[1:] &= tms[1:] > tms[:-1]
    tms, price, vol, side = tms[keep], price[keep], vol[keep], side[keep]
    if len(tms) == 0:
        view_end = 0
        return
    step = step_points() * point
    bucket_ms = tf_sec * 1000
    bs = (tms // bucket_ms) * bucket_ms
    lv_code = np.round(price / step).astype(np.int64)
    order = np.lexsort((side, lv_code, bs))
    bs_s, lv_s, sd_s, vol_s = bs[order], lv_code[order], side[order], vol[order]
    n = len(bs_s)
    new_pair = np.empty(n, dtype=bool)
    new_pair[0] = True
    np.not_equal(bs_s[1:], bs_s[:-1], out=new_pair[1:])
    new_pair[1:] |= lv_s[1:] != lv_s[:-1]
    pair_idx = np.cumsum(new_pair) - 1
    n_rows = int(pair_idx[-1]) + 1
    row_bs = bs_s[new_pair]
    lv_price = lv_s[new_pair] * step
    buy_m = sd_s == 0
    buy = np.bincount(pair_idx[buy_m], weights=vol_s[buy_m], minlength=n_rows)
    sell = np.bincount(pair_idx[~buy_m], weights=vol_s[~buy_m], minlength=n_rows)
    new_cl = np.empty(n_rows, dtype=bool)
    new_cl[0] = True
    np.not_equal(row_bs[1:], row_bs[:-1], out=new_cl[1:])
    cl_start = np.flatnonzero(new_cl)
    nc = len(cl_start)
    t0s = row_bs[cl_start] / 1000.0
    cbuy = np.add.reduceat(buy, cl_start)
    csell = np.add.reduceat(sell, cl_start)
    delta = (cbuy - csell).tolist()
    clusters, cluster_map = [], {}
    lv_list = lv_price.tolist()
    buy_list = buy.tolist()
    sell_list = sell.tolist()
    ends = cl_start[1:].tolist() + [n_rows]
    for i in range(nc):
        a, b = cl_start[i], ends[i]
        levels = {lv: [by, sl]
                  for lv, by, sl in zip(lv_list[a:b], buy_list[a:b], sell_list[a:b])}
        t0 = float(t0s[i])
        clusters.append([t0, t0 + tf_sec, levels, delta[i]])
        cluster_map[int(t0 * 1000)] = i
    view_end = len(clusters)
    last_processed_msc = int(raw["time_msc"][-1])
    prev_price_state = float(price[-1])
    print(f"ТФ {current_tf}: собрано кластеров — {len(clusters)}")

def absorb_new_ticks(fresh, tf_sec):
    global last_processed_msc, prev_price_state, new_bar_seen
    step = step_points() * point
    bucket_ms = tf_sec * 1000
    for t in fresh:
        tms = int(t["time_msc"])
        if tms <= last_processed_msc:
            continue
        price = t["bid"] if t["bid"] > 0 else (t["bid"] + t["ask"]) / 2
        if t["flags"] & mt5.TICK_FLAG_BUY:
            side = 0
        elif t["flags"] & mt5.TICK_FLAG_SELL:
            side = 1
        else:
            prev = prev_price_state
            side = 0 if prev is None or price >= prev else 1
        prev_price_state = price
        vol = t["volume"] if t["volume"] > 0 else 1
        bs = tms // bucket_ms * bucket_ms
        idx = cluster_map.get(bs)
        if idx is None:
            clusters.append([bs / 1000.0, (bs + bucket_ms) / 1000.0, {}, 0.0])
            idx = len(clusters) - 1
            cluster_map[bs] = idx
            new_bar_seen = True
        cl = clusters[idx]
        lv = cl[2].setdefault(round(price / step) * step, [0.0, 0.0])
        lv[side] += vol
        cl[3] += vol if side == 0 else -vol
        last_processed_msc = tms

def pull_new_ticks():
    global tick_chunks, view_end
    if not tick_chunks:
        return False
    last_msc = int(tick_chunks[-1]["time_msc"][-1])
    ticks = mt5.copy_ticks_from(SYMBOL, last_msc // 1000, 50000,
                                mt5.COPY_TICKS_ALL)
    fresh = None
    if ticks is not None and len(ticks):
        fresh = ticks[ticks["time_msc"] > last_msc]
    if fresh is None or len(fresh) == 0:
        return False
    at_end = (view_end == len(clusters))
    tick_chunks.append(fresh)
    absorb_new_ticks(fresh, TIMEFRAMES[current_tf][1])
    if at_end:
        view_end = len(clusters)
    return True


def view_slice(view_bars=None):
    n = view_bars if view_bars is not None else VIEW_BARS
    start = max(0, view_end - n)
    return start, clusters[start:view_end]

def get_rates(tf_code, count):
    now = time.time()
    if (rates_cache["tf"] == tf_code and rates_cache["rates"] is not None
            and rates_cache.get("count", 0) >= count
            and now - rates_cache["ts"] < 2.0):
        return rates_cache["rates"]
    rates = mt5.copy_rates_from_pos(SYMBOL, tf_code, 0, count)
    rates_cache.update(tf=tf_code, rates=rates, ts=now, count=count)
    return rates

def build_bar_x():
    tf_sec = TIMEFRAMES[current_tf][1]
    return {c[0]: i * tf_sec for i, c in enumerate(clusters)}

def clusters_map_levels(t0):
    idx = cluster_map.get(int(round(t0 * 1000)))
    return clusters[idx][2] if idx is not None else None

# ====================== АНАЛИЗ ======================
def _poc(levels):
    return max(levels, key=lambda lv: levels[lv][0] + levels[lv][1])

def compute_volumes():
    global vol_cache, vol_vmax, vol_hot, vol_hot_rate
    vol_cache = defaultdict(lambda: [0.0, 0.0, 0])
    for _, _, levels, _ in clusters[:-1]:
        for lv, (buy, sell) in levels.items():
            v = vol_cache.get(lv)
            if v is None:
                v = vol_cache[lv] = [0.0, 0.0, 0]
            v[0] += buy
            v[1] += sell
            v[2] += 1
    vol_vmax = max((b + s for b, s, _ in vol_cache.values()), default=0.0)
    tf_sec = TIMEFRAMES[current_tf][1]
    vol_hot, vol_hot_rate = None, 0.0
    for lv, (buy, sell, n) in vol_cache.items():
        rate = (buy + sell) / max(n * tf_sec, 1)
        if rate > vol_hot_rate:
            vol_hot, vol_hot_rate = lv, rate

def compute_hot2_visible():
    global vol_hot2, vol_hot2_rate
    if not vol_cache or vol_vmax <= 0:
        vol_hot2, vol_hot2_rate = None, 0.0
        return
    lo_v, hi_v = view_y
    tf_sec = TIMEFRAMES[current_tf][1]
    best, best_rate = None, 0.0
    for lv, (buy, sell, n) in vol_cache.items():
        if lv < lo_v or lv > hi_v:
            continue
        rate = (buy + sell) / max(n * tf_sec, 1)
        if rate > best_rate:
            best, best_rate = lv, rate
    vol_hot2, vol_hot2_rate = best, best_rate

def compute_poc_zones():
    global poc_zones
    poc_zones = []
    n = len(clusters) - 1
    zb = ZONE_BARS[current_tf]
    if n < zb:
        return
    tol = ZONE_TICKS[current_tf] * step_points() * point
    pocs = [_poc(levels) if levels else None for _, _, levels, _ in clusters[:-1]]
    valid = []
    for i in range(n - zb + 1):
        w = pocs[i:i + zb]
        if None in w:
            continue
        hi, lo = max(w), min(w)
        if (hi - lo) <= tol:
            valid.append((i, i + zb - 1, lo, hi))
    if not valid:
        return
    valid.sort(key=lambda w: w[0])
    merged = []
    cs, ce, clo, chi = valid[0]
    for s, e, lo, hi in valid[1:]:
        if s <= ce + 1:
            ce = max(ce, e)
            clo, chi = min(clo, lo), max(chi, hi)
        else:
            merged.append((clo, chi))
            cs, ce, clo, chi = s, e, lo, hi
    merged.append((clo, chi))
    poc_zones = merged

def compute_global_zones():
    """Глобальные зоны: уровни, где POC встречался чаще всего за историю ТФ."""
    global global_zones
    global_zones = []
    if len(clusters) < 20:
        return
    step = step_points() * point
    hist = defaultdict(float)
    for _, _, levels, _ in clusters[:-1]:
        if not levels:
            continue
        poc = _poc(levels)
        hist[poc] += sum(b + s for b, s in levels.values())
    if not hist:
        return
    # сглаживание: корзина считается вместе с соседями
    score = {}
    for lv in hist:
        score[lv] = (hist[lv] + 0.5 * hist.get(lv - step, 0.0)
                     + 0.5 * hist.get(lv + step, 0.0))
    zones = []
    for lv in sorted(score, key=score.get, reverse=True):
        if len(zones) >= GLOBAL_TOP:
            break
        if any(lo - 2 * step <= lv <= hi + 2 * step for lo, hi in zones):
            continue
        lo = hi = lv
        while score.get(lo - step, 0.0) > 0.25 * score[lv]:
            lo -= step
        while score.get(hi + step, 0.0) > 0.25 * score[lv]:
            hi += step
        zones.append((lo, hi))
    global_zones = zones


def compute_value_area():
    global vah_level, val_level
    vah_level = val_level = None
    if not vol_cache or vol_vmax <= 0:
        return
    lvls = sorted(vol_cache)
    total = sum(b + s for b, s, _ in vol_cache.values())
    target = total * VA_SHARE
    poc = max(lvls, key=lambda lv: vol_cache[lv][0] + vol_cache[lv][1])
    i = lvls.index(poc)
    acc = vol_cache[poc][0] + vol_cache[poc][1]
    lo_i, hi_i = i, i
    while acc < target:
        up = sum(vol_cache[lvls[k]][0] + vol_cache[lvls[k]][1]
                 for k in range(hi_i + 1, min(hi_i + 3, len(lvls))))
        dn = sum(vol_cache[lvls[k]][0] + vol_cache[lvls[k]][1]
                 for k in range(max(lo_i - 2, 0), lo_i))
        if up >= dn and hi_i + 1 < len(lvls):
            hi_i = min(hi_i + 2, len(lvls) - 1)
        elif lo_i > 0:
            lo_i = max(lo_i - 2, 0)
        else:
            hi_i = min(hi_i + 2, len(lvls) - 1)
        acc = sum(vol_cache[lvls[k]][0] + vol_cache[lvls[k]][1]
                  for k in range(lo_i, hi_i + 1))
        if lo_i == 0 and hi_i == len(lvls) - 1:
            break
    val_level, vah_level = lvls[lo_i], lvls[hi_i]

def rebuild_analysis():
    compute_poc_zones()
    compute_global_zones()
    compute_value_area()

def compute_imbalances(ts, candles):
    zones = []
    if len(ts) < 3:
        return zones
    min_size = step_points() * point * MIN_IMB_STEPS
    for i in range(len(ts) - 2):
        a = candles[ts[i]]
        c = candles[ts[i + 2]]
        if c[2] - a[1] >= min_size:
            lo, hi, foe = a[1], c[2], 1
        elif a[2] - c[1] >= min_size:
            lo, hi, foe = c[1], a[2], 0
        else:
            continue
        impulse = 0.0
        for t in ts[i:i + 3]:
            cl = clusters_map_levels(t)
            if not cl:
                continue
            for lv, sides in cl.items():
                if lo <= lv <= hi:
                    impulse += sides[0] if foe == 1 else sides[1]
        eaten = 0.0
        pierced = False
        touched = False
        untouched = 0
        for t in ts[i + 3:]:
            o2, h2, l2, c2 = candles[t]
            if (foe == 1 and l2 < lo) or (foe == 0 and h2 > hi):
                pierced = True
                break
            if not touched:
                if h2 >= lo and l2 <= hi:
                    touched = True
                else:
                    untouched += 1
                    if untouched >= IMB_MAX_AGE:
                        break
            cl = clusters_map_levels(t)
            if not cl:
                continue
            for lv, sides in cl.items():
                if lo <= lv <= hi:
                    eaten += sides[foe]
        if pierced:
            continue
        if not touched and untouched >= IMB_MAX_AGE:
            continue
        if impulse > 0 and eaten >= IMB_EATEN * impulse:
            continue
        zones.append([lo, hi, foe == 1, ts[i + 1]])   # ts[i+1] — бар, где дыра
    zones.sort(key=lambda z: (z[0], not z[2]))
    merged = []
    for lo, hi, bull, t0 in zones:
        if merged and lo <= merged[-1][1] and merged[-1][2] == bull:
            merged[-1][1] = max(merged[-1][1], hi)
            merged[-1][3] = min(merged[-1][3], t0)
        else:
            merged.append([lo, hi, bull, t0])
    return [(lo, hi, bull, t0) for lo, hi, bull, t0 in merged]

def compute_order_blocks(ts, candles, diag=None):
    zones = []
    d = defaultdict(int)
    n = len(ts)
    if n < 2:
        d["мало баров"] = 1
        if diag is not None:
            diag.clear(); diag.update(d)
        return zones
    min_size = step_points() * point * MIN_OB_STEPS
    pmax = 0.0
    for t in ts:
        cl = clusters_map_levels(t)
        if cl:
            pmax = max(pmax, max((b + s for b, s in cl.values()), default=0.0))
    if pmax <= 0:
        d["нет кластеров с объёмом"] = 1
        if diag is not None:
            diag.clear(); diag.update(d)
        return zones
    for i in range(n - 1):
        a = candles[ts[i]]
        b = candles[ts[i + 1]]
        if (a[3] >= a[0]) == (b[3] >= b[0]):
            d["цвета не сменились"] += 1
            continue
        bull = a[3] < a[0]
        if bull:
            if b[1] <= a[1]:
                d["нет импульса вверх"] += 1
                continue
        else:
            if b[2] >= a[2]:
                d["нет импульса вниз"] += 1
                continue
        lo, hi = a[2], a[1]
        if hi - lo < min_size:
            d[f"тело < {MIN_OB_STEPS} шагов"] += 1
            continue
        cl = clusters_map_levels(ts[i])
        if not cl:
            d["нет кластера на баре"] += 1
            continue
        pocv = max(by + sl for by, sl in cl.values())
        if pocv < pmax * POC_SHARE:
            d[f"POC слабый (< {POC_SHARE:.0%} макc.)"] += 1
            continue
        ret = 0.0
        for t in ts[i + 1:]:
            cl_t = clusters_map_levels(t)
            if not cl_t:
                continue
            for lv, (by, sl) in cl_t.items():
                if lo <= lv <= hi:
                    ret += by + sl
        if ret >= OB_EATEN * pocv:
            d["съеден возвратом"] += 1
            continue
        zones.append([lo, hi, bull])
    zones.sort(key=lambda z: z[0])
    merged = []
    for lo, hi, bull in zones:
        if merged and lo <= merged[-1][1] and merged[-1][2] == bull:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi, bull])
    if diag is not None:
        diag.clear(); diag.update(d)
    return [(lo, hi, bull) for lo, hi, bull in merged]

def compute_liquidity(ts, candles):
    marks = []
    n = len(ts)
    if n < 2:
        return marks
    vols = []
    for t in ts:
        cl = clusters_map_levels(t)
        vols.append(sum(b + s for b, s in cl.values()) if cl else 0.0)
    vmax = max(vols) if vols else 0.0
    if vmax <= 0:
        return marks
    thr = vmax * LIQ_VOL_SHARE
    hi_max, lo_min = None, None
    for i in range(n):
        o, h, l, c = candles[ts[i]]
        if hi_max is not None and h > hi_max and vols[i] >= thr:
            marks.append([hi_max, True, ts[i]])
            hi_max = h
        elif hi_max is None or h > hi_max:
            hi_max = h
        if lo_min is not None and l < lo_min and vols[i] >= thr:
            marks.append([lo_min, False, ts[i]])
            lo_min = l
        elif lo_min is None or l < lo_min:
            lo_min = l
    return marks[-LIQ_MAX_MARKS:]

def compute_trends():
    global trend_lines
    trend_lines = []
    for tf in TREND_TFS:
        code, sec = TIMEFRAMES[tf]
        rates = get_rates(code, TREND_EMA * 3)
        if rates is None or len(rates) < TREND_EMA + 5:
            trend_lines.append((tf, None))
            continue
        closes = np.array([r["close"] for r in rates], dtype=float)
        alpha = 2.0 / (TREND_EMA + 1)
        ema = np.empty_like(closes)
        ema[0] = closes[0]
        for i in range(1, len(closes)):
            ema[i] = alpha * closes[i] + (1 - alpha) * ema[i - 1]
        c, e = closes[-1], ema[-1]
        slope = ema[-1] - ema[-5]
        tol = TREND_FLAT_PTS * point
        if c > e and slope > tol:
            t = "BUY"
        elif c < e and -slope > tol:
            t = "SELL"
        else:
            t = "FLAT"
        trend_lines.append((tf, t))

def update_zones():
    global imb_zones, ob_zones, liq_marks
    imb_zones, ob_zones, liq_marks = [], [], []
    if not clusters or view_end is None:
        return
    tf_sec = TIMEFRAMES[current_tf][1]
    count = int((clusters[-1][1] - clusters[0][0]) / tf_sec) + 6
    rates = get_rates(TIMEFRAMES[current_tf][0], count)
    if rates is None or len(rates) == 0:
        return
    closed = {int(c[0]) for c in clusters[:-1]}
    candles = {int(r["time"]): (r["open"], r["high"], r["low"], r["close"])
               for r in rates if int(r["time"]) in closed}
    ts = sorted(candles)
    imb_zones = compute_imbalances(ts, candles)
    diag = {}
    ob_zones = compute_order_blocks(ts, candles, diag)
    liq_marks = compute_liquidity(ts, candles)
    compute_trends()
    print(f"Зоны: имбаланс — {len(imb_zones)}, ордер-блоки — {len(ob_zones)}, "
          f"снятий ликвидности — {len(liq_marks)}")
    if ob_zones:
        for lo_z, hi_z, bull in ob_zones[-3:]:
            side = "BUY" if bull else "SELL"
            print(f"  OB {side} {lo_z:.5f}-{hi_z:.5f}")
    elif diag:
        top = sorted(diag.items(), key=lambda kv: -kv[1])[:3]
        print("  Ордер-блоков нет: "
              + "; ".join(f"{k} — {v}" for k, v in top))

# ====================== ПАТТЕРНЫ И ТИПЫ БАРОВ ======================
def bar_type(o, c, poc, step):
    bull = c >= o
    lo, hi = (o, c) if bull else (c, o)
    if hi - lo <= step * 2:
        return None
    half = (hi - lo) / 2

    def at(p):
        return abs(poc - p) <= step * 0.5

    if bull:
        if at(c):
            return "SU2"
        if poc > hi + step:
            return "SU1"
        if at(o):
            return "DU2"
        if poc < lo - step:
            return "DU1"
        if poc < lo + half:
            return "DU3"
        return "PU"
    else:
        if at(c):
            return "SD2"
        if poc < lo - step:
            return "SD1"
        if at(o):
            return "DD2"
        if poc > hi + step:
            return "DD1"
        if poc > lo + half:
            return "DD3"
        return "PD"

def candle_hint(o, h, l, c, levels):
    """Подсказка по макс-дельте: ПОВ/ПОН или None."""
    if not levels or h <= l:
        return None
    best_lv, best_d = None, 0.0
    for lv, (b, s) in levels.items():
        d = b - s
        if best_lv is None or abs(d) > abs(best_d):
            best_lv, best_d = lv, d
    if best_lv is None:
        return None
    pos = (best_lv - l) / (h - l)
    bull = c >= o
    at_top = pos >= 1.0 - HINT_EDGE
    at_bot = pos <= HINT_EDGE
    pos_d = best_d > 0
    if bull:
        # рост удержали покупки на верхушке → сигнал вниз
        if pos_d and at_top:
            return "ПОН"
        return "ПОВ"
    else:
        # падение удержали продажи на дне → сигнал вверх
        if (not pos_d) and at_bot:
            return "ПОВ"
        return "ПОН"

DIV_LOOKBACK = 5
DIV_HOLE_STEPS = 2

def _side_text(side):
    if side == "BUY":
        return "BUY", UP_C
    if side == "SELL":
        return "SELL", DOWN_C
    return "", PAT_C

def find_patterns_in_info(info, step):
    pmax = max((d["pocv"] for d in info if d), default=0.0)
    n = len(info)
    used = set()
    found = []

    def through(mover, base):
        up = (mover["c"] > mover["o"] and mover["o"] <= base["poc"] < mover["c"])
        dn = (mover["c"] < mover["o"] and mover["o"] > base["poc"] >= mover["c"])
        return up, dn

    for i in range(1, n - 1):
        a, b, c = info[i - 1], info[i], info[i + 1]
        if not (a and b and c):
            continue
        if any(k in used for k in (i - 1, i, i + 1)):
            continue
        bull_a = a["c"] >= a["o"]
        bull_b = b["c"] >= b["o"]
        bull_c = c["c"] >= c["o"]
        if abs(a["poc"] - c["poc"]) <= step * MORDA_TOL:
            if (bull_a and bull_b and not bull_c
                    and b["poc"] >= a["poc"] + step * MORDA_AWAY):
                found.append((a["t0"], c["t0"], "морда", "SELL", a["poc"]))
                used.update((i - 1, i, i + 1))
                continue
            if (not bull_a and bull_b and bull_c
                    and b["poc"] <= a["poc"] - step * MORDA_AWAY):
                found.append((a["t0"], c["t0"], "морда", "BUY", a["poc"]))
                used.update((i - 1, i, i + 1))
                continue
        if a["pocv"] >= pmax * POC_SHARE:
            btype = bar_type(b["o"], b["c"], b["poc"], step)
            up, dn = through(b, a)
            if (btype in ("DU1", "DU2") and up
                    and a["c"] < a["o"] and c["c"] > c["o"]):
                found.append((a["t0"], c["t0"], "через объём", "BUY", a["poc"]))
                used.update((i - 1, i, i + 1))
                continue
            if (btype in ("DD1", "DD2") and dn
                    and a["c"] >= a["o"] and c["c"] < c["o"]):
                found.append((a["t0"], c["t0"], "через объём", "SELL", a["poc"]))
                used.update((i - 1, i, i + 1))
                continue
        if (bull_a == bull_b and bull_c != bull_a):
            ctype = bar_type(c["o"], c["c"], c["poc"], step)
            if bull_a and b["poc"] > a["poc"] and c["poc"] < a["poc"]:
                if ctype in ("DD2", "DD3"):
                    found.append((a["t0"], c["t0"], "один-двух", "SELL", a["poc"]))
                    used.update((i - 1, i, i + 1))
            elif not bull_a and b["poc"] < a["poc"] and c["poc"] > a["poc"]:
                if ctype in ("DU2", "DU3"):
                    found.append((a["t0"], c["t0"], "один-двух", "BUY", a["poc"]))
                    used.update((i - 1, i, i + 1))
    return found
# --------Паттерны из истории--------------
def patterns_full_history():
    if not clusters:
        return []
    tf_sec = TIMEFRAMES[current_tf][1]
    count = int((clusters[-1][1] - clusters[0][0]) / tf_sec) + 2
    rates = get_rates(TIMEFRAMES[current_tf][0], count)
    if rates is None or len(rates) == 0:
        return []
    cm = {int(r["time"]): (r["open"], r["high"], r["low"], r["close"])
          for r in rates}
    info = []
    for t0, _, levels, _ in clusters:
        ch = cm.get(int(t0))
        if ch is None or not levels:
            info.append(None)
            continue
        poc = _poc(levels)
        info.append({"t0": t0, "o": ch[0], "h": ch[1], "l": ch[2], "c": ch[3],
                     "poc": poc, "pocv": levels[poc][0] + levels[poc][1]})
    return find_patterns_in_info(info, cluster_step_price)


# ====================== СКАНЕР ======================
def _scan_levels(raw, tf_sec, step):
    tms = raw["time_msc"].astype(np.int64)
    price = np.where(raw["bid"] > 0, raw["bid"], (raw["bid"] + raw["ask"]) / 2)
    vol = np.where(raw["volume"] > 0, raw["volume"], 1.0)
    side = np.full(len(raw), -1, dtype=np.int8)
    side[(raw["flags"] & mt5.TICK_FLAG_BUY) != 0] = 0
    side[(raw["flags"] & mt5.TICK_FLAG_SELL) != 0] = 1
    noflag = side < 0
    if noflag.any():
        prev_p = np.empty(len(raw), dtype=price.dtype)
        prev_p[0] = np.nan
        prev_p[1:] = price[:-1]
        with np.errstate(invalid="ignore"):
            side[noflag] = (price[noflag] >= prev_p[noflag]).astype(np.int8)
        if noflag[0]:
            side[0] = -1
    keep = side >= 0
    keep[1:] &= tms[1:] > tms[:-1]
    tms, price, vol, side = tms[keep], price[keep], vol[keep], side[keep]
    if len(tms) == 0:
        return {}
    bucket_ms = tf_sec * 1000
    bs = (tms // bucket_ms) * bucket_ms
    lv_code = np.round(price / step).astype(np.int64)
    order = np.lexsort((side, lv_code, bs))
    bs_s, lv_s, sd_s, vol_s = bs[order], lv_code[order], side[order], vol[order]
    new_pair = np.empty(len(bs_s), dtype=bool)
    new_pair[0] = True
    np.not_equal(bs_s[1:], bs_s[:-1], out=new_pair[1:])
    new_pair[1:] |= lv_s[1:] != lv_s[:-1]
    pair_idx = np.cumsum(new_pair) - 1
    n_rows = int(pair_idx[-1]) + 1
    buy = np.bincount(pair_idx[sd_s == 0], weights=vol_s[sd_s == 0], minlength=n_rows)
    sell = np.bincount(pair_idx[sd_s != 0], weights=vol_s[sd_s != 0], minlength=n_rows)
    bs_first = bs_s[new_pair]
    lv_first = lv_s[new_pair] * step
    out = {}
    for i in range(n_rows):
        d = out.setdefault(int(bs_first[i] // 1000), {})
        d[float(lv_first[i])] = [float(buy[i]), float(sell[i])]
    return out

def scan_pair(symbol, tf):
    code, sec = TIMEFRAMES[tf]
    need = SCAN_TFS[tf] + 4
    rates = mt5.copy_rates_from_pos(symbol, code, 0, need)
    if rates is None or len(rates) < need:
        return [], []
    info_ = mt5.symbol_info(symbol)
    if info_ is None or not info_.point:
        return [], []
    step = CLUSTER_STEP[tf] * info_.point
    t_from = int(rates[0]["time"]) - sec
    raw = mt5.copy_ticks_range(symbol, t_from, int(time.time()) + 1,
                               mt5.COPY_TICKS_ALL)
    if raw is None or len(raw) == 0:
        return [], []
    levels = _scan_levels(raw, sec, step)
    info = []
    for r in rates:
        t0 = int(r["time"])
        lv = levels.get(t0)
        if not lv:
            continue
        poc = max(lv, key=lambda x: lv[x][0] + lv[x][1])
        info.append({"t0": t0, "o": float(r["open"]), "h": float(r["high"]),
                     "l": float(r["low"]), "c": float(r["close"]),
                     "poc": poc, "pocv": lv[poc][0] + lv[poc][1]})
    if len(info) < 3:
        return [], []
    found = find_patterns_in_info(info, step)
    t_last = info[-1]["t0"]
    recent = [f for f in found if f[1] >= t_last - (SCAN_TFS[tf] - 1) * sec]
    return found, recent

def run_scan(event=None):
    global scan_alerts, scan_last_slot
    scan_last_slot = int(time.time() // SCAN_INTERVAL)
    print("Скан мульти-ТФ фигур по всем парам...")
    t_start = time.time()
    scan_alerts = []
    all_res = {}
    for sym in SYMBOLS:
        mt5.symbol_select(sym, True)
        per_tf = []
        for tf in SCAN_TFS:
            all_pat, recent = scan_pair(sym, tf)
            scan_found[(sym, tf)] = all_pat
            for f in recent:
                per_tf.append((tf, f))
        if len(per_tf) >= 2:
            all_res[sym] = per_tf
            scan_alerts.append((sym, per_tf))
            txt = "; ".join(f"{tf} «{f[2]}» {f[3]} @ {f[4]:.5f}"
                            for tf, f in per_tf)
            print(f"  !!! {sym}: {txt}")
    if not scan_alerts:
        print("Мульти-ТФ сигналов не найдено")
    update_alert_panel(all_res)
    print(f"Скан завершён за {time.time() - t_start:.1f} с")

def update_alert_panel(all_res):
    cols = ("M1", "M5", "M15", "M30", "H1")
    head = "<tr><th style='padding:0 12px 0 0;color:#8b949e;font-size:8pt;" \
           "text-align:left'>Пара</th>"
    for c in cols:
        head += (f"<th style='padding:0 12px;color:#8b949e;font-size:8pt;"
                 f"text-align:left'>{c}</th>")
    head += "</tr>"
    rows = []
    for sym, per_tf in sorted(all_res.items()):
        alerted = sym in {s for s, _ in scan_alerts}
        sym_col = "#ffd54f" if alerted else "#e6edf3"
        tds = [f"<td style='padding:0 12px 0 0;color:{sym_col};"
               f"font-weight:bold'>{sym}</td>"]
        for tf in cols:
            f = next((f for tf2, f in per_tf if tf2 == tf), None)
            if f:
                c2 = "#26a69a" if f[3] == "BUY" else "#ef5350"
                tds.append(f"<td style='padding:0 12px;color:{c2};"
                           f"font-weight:bold'>{f[3]} {f[2]}</td>")
            else:
                tds.append("<td style='padding:0 12px;color:#8b949e'>---</td>")
        rows.append("<tr>" + "".join(tds) + "</tr>")
    if rows:
        alert_edit.setHtml(
            "<table cellspacing='0' cellpadding='0'>"
            + head + "".join(rows) + "</table>")
    else:
        alert_edit.setHtml("<span style='color:#8b949e'>нет сигналов</span>")
    alerted = {s for s, _ in scan_alerts}
    model = sym_box.model()
    for i in range(sym_box.count()):
        sym = sym_box.itemText(i)
        model.setData(model.index(i, 0),
                      QtGui.QColor("#ffd54f" if sym in alerted else "#e6edf3"),
                      QtCore.Qt.ItemDataRole.ForegroundRole)

# ====================== ГРАФИКА ======================
def mkcol(hex_c, alpha=1.0):
    c = pg.mkColor(hex_c)
    return pg.mkColor(c.red(), c.green(), c.blue(), int(alpha * 255))

class CandleItem(pg.GraphicsObject):
    def __init__(self):
        super().__init__()
        self.data = None

    def set_data(self, data):
        self.data = data
        self.update()

    def boundingRect(self):
        if not self.data:
            return QtCore.QRectF()
        xs = [c[0] for c in self.data]
        ys = [c[4] for c in self.data]
        return QtCore.QRectF(min(xs) - 2, min(ys), (max(xs) - min(xs)) + 4,
                             (max(ys) - min(ys)) or 1e-9)

    def paint(self, p, *args):
        if not self.data:
            return
        vb = self.getViewBox()
        y_lo, y_hi = vb.viewRange()[1] if vb else (-1e9, 1e9)
        for x, o, h, l, c in self.data:
            if h < y_lo or l > y_hi:
                continue
            color = UP_C if c >= o else DOWN_C
            p.setPen(pg.mkPen(color))
            p.setBrush(pg.mkBrush(color))
            p.drawLine(QtCore.QPointF(x, l), QtCore.QPointF(x, h))
            body = abs(c - o) or point * 0.5
            p.drawRect(QtCore.QRectF(x - CANDLE_WIDTH[current_tf] / 2,
                                     min(o, c), CANDLE_WIDTH[current_tf], body))


class ClusterItem(pg.GraphicsObject):
    def __init__(self):
        super().__init__()
        self.data = None
        self.show_text = True

    def set_data(self, data):
        self.data = data
        self.update()

    def boundingRect(self):
        if not self.data:
            return QtCore.QRectF()
        ch_half = CANDLE_WIDTH[current_tf] / 2
        xs = [d[0] for d in self.data]
        los = [min(d[1]) - 12 * point for d in self.data if d[1]]
        his = [max(d[1]) for d in self.data if d[1]]
        if not xs:
            return QtCore.QRectF()
        return QtCore.QRectF(min(xs), min(los),
                             (max(xs) - min(xs)) + ch_half * 2 + 2 * cur_tf_sec,
                             (max(his) - min(los)) or 1e-9)

    def _dev_text(self, p, tr, rect, text, font, cell_w, cell_h, color=TEXT_C,
                  auto_w=False):
        """Текст поверх масштабирования осей: рисуем в координатах устройства."""
        p.save()
        p.resetTransform()
        p.setFont(font)
        p.setOpacity(1.0)
        p.setPen(pg.mkPen(color))
        cx = (rect.left() + rect.right()) / 2
        cy = (rect.top() + rect.bottom()) / 2
        cpt = tr.map(QtCore.QPointF(cx, cy))
        if auto_w:
            fm = QtGui.QFontMetrics(font)
            cell_w = max(cell_w, fm.horizontalAdvance(text) + 6)
        p.drawText(QtCore.QRectF(cpt.x() - cell_w / 2, cpt.y() - cell_h / 2,
                                 cell_w, cell_h),
                   QtCore.Qt.AlignmentFlag.AlignCenter, text)
        p.restore()

    def paint(self, p, *args):
        if not self.data:
            return
        step_h = cluster_step_price or point or 1e-5
        half = cur_tf_sec * 0.30
        ch_half = CANDLE_WIDTH[current_tf] / 2
        gold_thr = DELTA_GOLD[current_tf]
        vb = self.getViewBox()
        y_lo, y_hi = vb.viewRange()[1] if vb else (-1e9, 1e9)
        tr = p.transform()
        dx = tr.m11()
        dy = -tr.m22()
        if dx <= 0 or dy <= 0:
            return
        cell_w = half * 2 * dx
        cell_h = step_h * dy
        if cell_h < 8:
            return
        from pyqtgraph.Qt import QtWidgets, QtCore, QtGui
        f = QtGui.QFont()
        f.setPixelSize(max(8, min(13, int(cell_h * 0.62))))
        max_mode = (num_mode == "max")
        delta_mode = (num_mode == "delta")
        for x, levels, delta in self.data:
            if not levels:
                continue
            x0 = x + ch_half              # левый край кластера — у правой грани свечи
            poc = _poc(levels)
            gold_lv = max(levels, key=lambda lv: abs(levels[lv][0] - levels[lv][1]))
            gold_on = abs(levels[gold_lv][0] - levels[gold_lv][1]) >= gold_thr
            clu_total = sum(b + s for b, s in levels.values()) or 1.0
            for lv, (buy, sell) in levels.items():
                if lv < y_lo - step_h or lv > y_hi + step_h:
                    continue
                total = buy + sell
                if total <= 0:
                    continue
                rect = QtCore.QRectF(x0, lv, half * 2, step_h)
                frac = total / clu_total
                share = max(buy, sell) / total
                if max_mode:
                    if lv != poc:
                        continue
                    p.setOpacity(0.60)
                    if gold_on and abs(buy - sell) >= gold_thr:
                        p.setPen(pg.mkPen(GOLD_C, width=1.2))
                    else:
                        p.setPen(pg.mkPen(None))
                    p.setBrush(pg.mkBrush(UP_C if buy >= sell else DOWN_C))
                    p.drawRect(rect)
                    self._dev_text(p, tr, rect, f"{max(buy, sell):.0f}",
                                   f, cell_w, cell_h)
                else:
                    d = buy - sell
                    if delta_mode:
                        if lv == gold_lv:          # макс. |разница| — заливка
                            p.setOpacity(0.60)
                            p.setPen(pg.mkPen(None))
                            p.setBrush(pg.mkBrush(UP_C if d > 0 else DOWN_C))
                            p.drawRect(rect)
                            self._dev_text(p, tr, rect, f"{abs(d):.0f}",
                                           f, cell_w, cell_h, color=TEXT_C)
                        else:                       # остальные — только цифра
                            p.setOpacity(1.0)
                            p.setPen(pg.mkPen(None))
                            self._dev_text(p, tr, rect, f"{abs(d):.0f}",
                                           f, cell_w, cell_h,
                                           color=(UP_C if d > 0 else
                                                  DOWN_C if d < 0 else PERIOD_C),
                                           auto_w=True)
                    else:
                        p.setOpacity(0.08 + 0.85 * frac)
                        if gold_on and lv == gold_lv:
                            p.setPen(pg.mkPen(GOLD_C, width=1.2))
                        else:
                            p.setPen(pg.mkPen(None))
                        p.setBrush(pg.mkBrush(UP_C if share >= 0.5 else DOWN_C))
                        p.drawRect(rect)
                        self._dev_text(p, tr, rect, f"{max(buy, sell):.0f}",
                                       f, cell_w, cell_h)




class VolumeItem(pg.GraphicsObject):
    """Профиль buy/sell, наложенный на левый край графика: обе стороны
    растут вправо, buy первым, sell следом. Ширина — доля видимой области."""
    def __init__(self):
        super().__init__()
        self.rows = []
        self.setZValue(3)

    def set_data(self, rows):
        self.rows = rows
        self.update()

    def _span(self):
        vb = self.getViewBox()
        if vb:
            return vb.viewRange()[0]        # (x0, x1) видимой области
        return (0.0, 1.0)

    def boundingRect(self):
        if not self.rows:
            return QtCore.QRectF()
        ys = [r[0] for r in self.rows]
        x0, x1 = self._span()
        w = (x1 - x0) * 0.12
        return QtCore.QRectF(x0, min(ys), w,
                             (max(ys) - min(ys)) or 1e-9)

    def paint(self, p, *args):
        if not self.rows:
            return
        x0, x1 = self._span()
        w_zone = (x1 - x0) * 0.12
        half = (cluster_step_price or point or 1e-5) * 0.45
        for price, b, s in self.rows:
            p.setPen(pg.mkPen(None))
            p.setOpacity(0.55)
            if b > 0:
                p.setBrush(pg.mkBrush(UP_C))
                bw = b * w_zone
                p.drawRect(QtCore.QRectF(x0, price - half, bw, half * 2))
                if s > 0:
                    p.setBrush(pg.mkBrush(DOWN_C))
                    p.drawRect(QtCore.QRectF(x0 + bw, price - half,
                                             s * w_zone, half * 2))
            elif s > 0:
                p.setBrush(pg.mkBrush(DOWN_C))
                p.drawRect(QtCore.QRectF(x0, price - half, s * w_zone, half * 2))

class PocItem(pg.GraphicsObject):
    def __init__(self):
        super().__init__()
        self.data = []
        self.setZValue(5)

    def set_data(self, data):
        self.data = data
        self.update()

    def boundingRect(self):
        if not self.data:
            return QtCore.QRectF()
        ys = [poc for _, poc in self.data]
        xs = [x for x, _ in self.data]
        return QtCore.QRectF(min(xs), min(ys), (max(xs) - min(xs)) or 1e-9,
                             (max(ys) - min(ys)) or 1e-9)

    def paint(self, p, *args):
        if not self.data:
            return
        w = cur_tf_sec * 0.15
        p.setPen(pg.mkPen(POC_C, width=2))
        for x, poc in self.data:
            p.drawLine(QtCore.QPointF(x - w, poc), QtCore.QPointF(x + w, poc))

class ZoneItem(pg.GraphicsObject):
    """Полупрозрачные горизонтальные полосы зон на всю ширину."""
    def __init__(self):
        super().__init__()
        self.data = []
        self.setZValue(1)

    def set_data(self, data):      # [(lo, hi, color, alpha)]
        self.data = data
        self.update()

    def boundingRect(self):
        if not self.data:
            return QtCore.QRectF()
        los = [z[0] for z in self.data]
        his = [z[1] for z in self.data]
        return QtCore.QRectF(-1e7, min(los), 2e7, (max(his) - min(los)) or 1e-9)

    def paint(self, p, *args):
        if not self.data:
            return
        vb = self.getViewBox()
        x0, x1 = vb.viewRange()[0] if vb else (-1e6, 1e6)
        for z in self.data:
            lo, hi, color, alpha = z[0], z[1], z[2], z[3]
            xs = z[4] if len(z) > 4 else x0
            left = max(x0, xs)
            p.setPen(pg.mkPen(None))
            p.setBrush(pg.mkBrush(mkcol(color, alpha)))
            p.drawRect(QtCore.QRectF(left, lo, x1 - left, hi - lo))


class HLineItem(pg.GraphicsObject):
    """Горизонтальные линии от x_start до правого края + подписи — пулом."""
    def __init__(self):
        super().__init__()
        self.data = []          # [(y, color, x_start, dashed)]
        self.setZValue(4)

    def set_data(self, data):
        self.data = data
        self.update()

    def boundingRect(self):
        if not self.data:
            return QtCore.QRectF()
        ys = [d[0] for d in self.data]
        return QtCore.QRectF(-1e7, min(ys), 2e7, (max(ys) - min(ys)) or 1e-9)

    def paint(self, p, *args):
        if not self.data:
            return
        vb = self.getViewBox()
        x0, x1 = vb.viewRange()[0] if vb else (-1e6, 1e6)
        for y, color, x_start, dashed in self.data:
            pen = pg.mkPen(color, width=1.3)
            if dashed:
                pen.setStyle(QtCore.Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(QtCore.QPointF(max(x0, x_start), y), QtCore.QPointF(x1, y))

class SegItem(pg.GraphicsObject):
    """Отрезки с текстом: дивергенции, метки баров."""
    def __init__(self):
        super().__init__()
        self.segs = []          # [(x1,y1,x2,y2,color,dash)]
        self.marks = []         # [(x,y_from,y_to,color,label)]
        self.setZValue(6)

    def set_data(self, segs, marks):
        self.segs, self.marks = segs, marks
        self.update()

    def boundingRect(self):
        pts = []
        for x1, y1, x2, y2, _, _ in self.segs:
            pts += [(x1, y1), (x2, y2)]
        for x, y0, y1, _, _ in self.marks:
            pts += [(x, y0), (x, y1)]
        if not pts:
            return QtCore.QRectF()
        xs, ys = zip(*pts)
        return QtCore.QRectF(min(xs), min(ys), (max(xs) - min(xs)) or 1e-9,
                             (max(ys) - min(ys)) or 1e-9)

    def paint(self, p, *args):
        for x1, y1, x2, y2, color, dash in self.segs:
            pen = pg.mkPen(color, width=1.4)
            if dash:
                pen.setStyle(QtCore.Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(QtCore.QPointF(x1, y1), QtCore.QPointF(x2, y2))
        off = MARK_OFF * point
        for x, y0, y1, color, _ in self.marks:
            p.setPen(pg.mkPen(color, width=1.4))
            p.drawLine(QtCore.QPointF(x, y1), QtCore.QPointF(x, y0))
            p.setBrush(pg.mkBrush(color))
            p.setPen(pg.mkPen(None))
            dy = off if y1 > y0 else -off
            tri_path = QtGui.QPainterPath(QtCore.QPointF(x, y0))
            tri_path.lineTo(x - off * 0.5, y0 + dy)
            tri_path.lineTo(x + off * 0.5, y0 + dy)
            tri_path.closeSubpath()
            p.fillPath(tri_path, pg.mkBrush(color))

class PatternItem(pg.GraphicsObject):
    def __init__(self):
        super().__init__()
        self.rects = []         # [(x0, y0, x1, y1, color)]
        self.pocs = []          # [(x_start, y, color)]
        self.setZValue(7)

    def set_data(self, rects, pocs):
        self.rects, self.pocs = rects, pocs
        self.update()

    def boundingRect(self):
        pts = []
        for r in self.rects:
            pts += [(r[0], r[1]), (r[2], r[3])]
        for x, y, _ in self.pocs:
            pts.append((x, y))
        if not pts:
            return QtCore.QRectF()
        xs, ys = zip(*pts)
        return QtCore.QRectF(min(xs), min(ys), (max(xs) - min(xs)) or 1e-9,
                             (max(ys) - min(ys)) or 1e-9)

    def paint(self, p, *args):
        vb = self.getViewBox()
        x1 = vb.viewRange()[0][1] if vb else 1e6
        for x0, y0, xe, ye, color in self.rects:
            p.setPen(pg.mkPen(color, width=1.8))
            p.setBrush(pg.mkBrush(None))
            p.drawRect(QtCore.QRectF(x0, y0, xe - x0, ye - y0))
        for xs, y, color in self.pocs:
            pen = pg.mkPen(color, width=1.2)
            pen.setStyle(QtCore.Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(QtCore.QPointF(xs, y), QtCore.QPointF(x1, y))

class VLineItem(pg.GraphicsObject):
    """Вертикальные линии разбивки периодов."""
    def __init__(self):
        super().__init__()
        self.data = []          # [(x, color)]
        self.setZValue(2)

    def set_data(self, data):
        self.data = data
        self.update()

    def boundingRect(self):
        if not self.data:
            return QtCore.QRectF()
        xs = [x for x, _ in self.data]
        return QtCore.QRectF(min(xs), -1e7, (max(xs) - min(xs)) or 1e-9, 2e7)

    def paint(self, p, *args):
        if not self.data:
            return
        vb = self.getViewBox()
        y0, y1 = vb.viewRange()[1] if vb else (-1e6, 1e6)
        pen = pg.mkPen(PERIOD_C, width=0.8)
        pen.setStyle(QtCore.Qt.PenStyle.DashLine)
        p.setPen(pen)
        for x, _ in self.data:
            p.drawLine(QtCore.QPointF(x, y0), QtCore.QPointF(x, y1))

class LabelPool:
    """Пул pg.TextItem с постоянным размером шрифта."""
    def __init__(self, plot):
        self.plot = plot
        self.items = []

    def update(self, specs):     # [(x, y, text, color, anchor)]
        while len(self.items) < len(specs):
            it = pg.TextItem("")
            self.plot.addItem(it)
            self.items.append(it)
        for it in self.items[len(specs):]:
            it.setHtml("")
        for it, (x, y, text, color, anchor) in zip(self.items, specs):
            it.anchor = pg.Point(*anchor)          # якорь — как атрибут
            it.setHtml(f'<span style="color:{color};font-size:8pt">{text}</span>')
            it.setPos(x, y)

class PriceAxis(pg.AxisItem):
    def tickStrings(self, values, scale, spacing):
        return [f"{v:.5f}" for v in values]

    def wheelEvent(self, ev):
        global zoom_y, force_view
        try:
            d = ev.angleDelta().y()      # PyQt6
        except AttributeError:
            d = ev.delta()               # старые версии PyQt5
        step = 1.15 if d > 0 else 1 / 1.15
        zoom_y = min(6.0, max(0.05, zoom_y * step))
        force_view = True
        draw()
        ev.accept()

# ====================== ПРИЛОЖЕНИЕ ======================
app = QtWidgets.QApplication([])
pg.setConfigOptions(background=BG, foreground="w", antialias=False)

win = QtWidgets.QWidget()
win.setWindowTitle("Cluster — pyqtgraph")
root = QtWidgets.QVBoxLayout()
win.setLayout(root)
top = QtWidgets.QHBoxLayout()
center = QtWidgets.QVBoxLayout()
root.addLayout(center, stretch=1)

glw = pg.GraphicsLayoutWidget()
plot = glw.addPlot(row=0, col=0, axisItems={"right": PriceAxis("right")})
plot.showGrid(x=False, y=False, alpha=0.25)
plot.getAxis("bottom").setStyle(showValues=False)
plot.hideButtons()
vb = plot.getViewBox()
_vb_wheel_old = vb.wheelEvent

def vb_wheel(ev, _old=_vb_wheel_old):
    if (QtWidgets.QApplication.keyboardModifiers()
            & QtCore.Qt.KeyboardModifier.ControlModifier):
        global zoom_y, force_view
        try:
            d = ev.angleDelta().y()      # PyQt6
        except AttributeError:
            d = ev.delta()               # старые версии PyQt5
        step = 1.15 if d > 0 else 1 / 1.15
        zoom_y = min(6.0, max(0.05, zoom_y * step))
        force_view = True
        draw()
        ev.accept()
        return
    _old(ev)

vb.wheelEvent = vb_wheel
try:
    LEFT_BTN = QtCore.Qt.MouseButton.LeftButton      # PyQt6
except AttributeError:
    LEFT_BTN = QtCore.Qt.LeftButton                  # PyQt5

try:
    EV_PRESS = QtCore.QEvent.Type.MouseButtonPress          # PyQt6
    EV_MOVE = QtCore.QEvent.Type.MouseMove
    EV_RELEASE = QtCore.QEvent.Type.MouseButtonRelease
except AttributeError:
    EV_PRESS = QtCore.QEvent.MouseButtonPress               # PyQt5
    EV_MOVE = QtCore.QEvent.MouseMove
    EV_RELEASE = QtCore.QEvent.MouseButtonRelease

_margin_drag = {}

def _ev_pos(ev):
    p = ev.position() if hasattr(ev, "position") else ev.pos()
    return p, p.toPoint() if hasattr(p, "toPoint") else p

def _plot_right_px():
    """Левая граница зоны: правый край области свечей (начало оси цены)."""
    r = vb.sceneBoundingRect()
    return glw.mapFromScene(QtCore.QPointF(r.right(), 0)).x()

class _MarginDragFilter(QtCore.QObject):
    """Зажатая ЛКМ в зоне от оси цены до края окна — масштаб по оси цены."""
    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == EV_PRESS:
            if ev.button() != LEFT_BTN:
                return False
            p, ip = _ev_pos(ev)
            if p.x() < _plot_right_px():
                return False
            v = vb.mapSceneToView(glw.mapToScene(ip))
            _margin_drag.update(y0=p.y(), p0=v.y(), r0=vb.viewRange()[1])
            glw.viewport().grabMouse()      # пока тянем — события только к фильтру
            return True
        if t == EV_MOVE and _margin_drag:
            p, ip = _ev_pos(ev)
            d = _margin_drag["y0"] - p.y()             # вверх — плюс
            f = 2.0 ** (-d / DRAG_SPEED)               # вверх -> приближение
            lo, hi = _margin_drag["r0"]
            p0 = _margin_drag["p0"]
            vb.setYRange(p0 - (p0 - lo) * f, p0 + (hi - p0) * f, padding=0)
            return True
        if t == EV_RELEASE and _margin_drag:
            _margin_drag.clear()
            glw.viewport().releaseMouse()
            return True
        return False

_margin_filter = _MarginDragFilter()
glw.viewport().installEventFilter(_margin_filter)



# ---- верхняя строка: выбор пары + кнопки ТФ ----
tf_row = QtWidgets.QHBoxLayout()
sym_box = QtWidgets.QComboBox()
sym_box.addItems(SYMBOLS)
sym_box.setCurrentText(SYMBOL)
sym_box.setFixedWidth(110)
sym_box.setStyleSheet(
    f"QComboBox {{ background:#161b22; color:{TEXT_C}; }}"
    "QComboBox QAbstractItemView { background:#161b22; color:#e6edf3; "
    "selection-background-color:#1f6feb; }")
tf_row.addWidget(sym_box)
tf_row.addSpacing(10)
tf_buttons = {}
for tf in ORDER:
    b = QtWidgets.QPushButton(tf)
    b.setCheckable(True)
    b.setFixedWidth(46)
    tf_buttons[tf] = b
    tf_row.addWidget(b)
tf_row.addStretch(1)
center.addLayout(tf_row)               # ТФ — над графиком

center.addWidget(glw, stretch=20)
btn_row1 = QtWidgets.QHBoxLayout()
btn_row1.setSpacing(0)
btns = {}
for name in ["⟳", "⇄", "Метки", "Фиг: посл.", "Зоны POC", "Шаг"]:
    b = QtWidgets.QPushButton(name)
    b.setStyleSheet("font-size:11pt; padding:4px 14px;")
    b.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed,
                    QtWidgets.QSizePolicy.Policy.Fixed)
    btns[name] = b
    btn_row1.addWidget(b)
btn_row1.addStretch(1)
btns["Зоны POC"].setCheckable(True)
btns["Зоны POC"].setChecked(False)
center.addLayout(btn_row1)             # действия — самой нижней строкой
pos_edit = QtWidgets.QTextEdit()
pos_edit.setReadOnly(True)
pos_edit.setFixedHeight(90)
pos_edit.setStyleSheet(
    f"QTextEdit {{ background:#0d1117; color:{TEXT_C}; "
    f"border:1px solid {GRID_C}; }}")
root.addWidget(pos_edit)               # панель открытых сделок
trade_row = QtWidgets.QHBoxLayout()    # панель заключения сделок
trade_row.setSpacing(6)

def _tstyle(w):
    w.setStyleSheet(f"font-size:11pt; padding:2px 4px; "
                    f"background:#161b22; color:{TEXT_C};")

lot_edit = QtWidgets.QLineEdit("0.10"); _tstyle(lot_edit); lot_edit.setFixedWidth(60)
type_box = QtWidgets.QComboBox(); type_box.addItems(ORDER_KINDS); _tstyle(type_box)
price_edit = QtWidgets.QLineEdit(); _tstyle(price_edit); price_edit.setFixedWidth(100)
price_edit.setPlaceholderText("цена")
tp_edit = QtWidgets.QLineEdit(); _tstyle(tp_edit); tp_edit.setFixedWidth(100)
tp_edit.setPlaceholderText("TP (пусто — нет)")
sl_edit = QtWidgets.QLineEdit(); _tstyle(sl_edit); sl_edit.setFixedWidth(100)
sl_edit.setPlaceholderText("SL (пусто — нет)")
send_btn = QtWidgets.QPushButton("Отправить")
for lbl, w in (("Лот", lot_edit), ("Тип", type_box), ("Цена", price_edit),
               ("TP", tp_edit), ("SL", sl_edit)):
    cap = QtWidgets.QLabel(lbl)
    cap.setStyleSheet(f"color:{PERIOD_C}")
    trade_row.addWidget(cap)
    trade_row.addWidget(w)
trade_row.addWidget(send_btn)
trade_row.addStretch(1)
root.insertLayout(root.indexOf(pos_edit) + 1, trade_row)

def _opt(edit):
    s = edit.text().strip().replace(",", ".")
    return float(s) if s else None

def send_trade():
    sym = sym_box.currentText()
    try:
        lot = float(lot_edit.text().strip().replace(",", "."))
        price = _opt(price_edit)
        tp = _opt(tp_edit)
        sl = _opt(sl_edit)
    except ValueError:
        print("Лот, цена, TP и SL — числа (точка или запятая)")
        return
    send_order(sym, type_box.currentText(), lot, price, tp, sl)

send_btn.clicked.connect(send_trade)

alert_edit = QtWidgets.QTextEdit()
alert_edit.setReadOnly(True)
alert_edit.setFixedHeight(130)
alert_edit.setStyleSheet(f"background:#161b22;color:{TEXT_C};font-size:9pt;")
root.addWidget(alert_edit)
trend_item = pg.TextItem("", anchor=(1, 0))
trend_item.setZValue(20)
trend_item.ignoreBounds = True
plot.addItem(trend_item)

candle_item = CandleItem()
cluster_item = ClusterItem()
volume_item = VolumeItem()
poc_item = PocItem()
zone_item = ZoneItem()
line_item = HLineItem()
seg_item = SegItem()
pattern_item = PatternItem()
vline_item = VLineItem()
plot.addItem(zone_item)
plot.addItem(vline_item)
plot.addItem(line_item)
plot.addItem(cluster_item)
plot.addItem(candle_item)
plot.addItem(poc_item)
plot.addItem(seg_item)
plot.addItem(pattern_item)
plot.addItem(volume_item)
plot.disableAutoRange()
main_labels = LabelPool(plot)
vol_labels = LabelPool(plot)
pat_labels = LabelPool(plot)

# ====================== ОТРИСОВКА ======================
def period_id(t0):
    if current_tf in ("H1", "D1"):
        d = utc_naive(t0).date()
        return d - dt.timedelta(days=d.weekday())
    if current_tf == "H4":
        return utc_naive(t0).date()
    return int(t0) // PERIOD_SEC[current_tf]

def collect_window(view_bars=None):
    start, win = view_slice(view_bars)
    tf_sec = TIMEFRAMES[current_tf][1]
    t_from = win[0][0] if win else 0
    t_to = win[-1][1] if win else 0
    candle_by_time.clear()
    candles = []
    if win:
        count = int((clusters[-1][1] - t_from) / tf_sec) + 6
        rates = get_rates(TIMEFRAMES[current_tf][0], count)
        if rates is not None:
            for r in rates:
                if not (t_from - tf_sec <= r["time"] <= t_to):
                    continue
                xs = bar_x.get(int(r["time"]))
                if xs is None:
                    continue
                o, h, l, c = r["open"], r["high"], r["low"], r["close"]
                candle_by_time[int(r["time"])] = (o, h, l, c)
                candles.append((xs + tf_sec / 2, o, h, l, c))
    return win, candles

def draw():
    global bar_x, view_x, view_y, vol_max, cluster_step_price, cur_tf_sec
    global force_view, last_redraw_ts, in_set_range, last_pattern
    if view_end is None or not clusters:
        return
    tf_sec = TIMEFRAMES[current_tf][1]
    cur_tf_sec = tf_sec
    cluster_step_price = step_points() * point
    # динамическое окно: чем сильнее отдаление, тем больше баров видно
    bar_x = build_bar_x()
    win_c, candles = collect_window(view_bars_cur)
    if not win_c:
        return
    start = view_slice(view_bars_cur)[0]
    # кластеры окна
    cl_data = []
    los, his = [], []
    for t0, t1, levels, delta in win_c:
        if not levels:
            continue
        tc = bar_x[t0] + tf_sec / 2
        cl_data.append((tc, levels, delta))
        los.append(min(levels) - 12 * point)
        his.append(max(levels) + cluster_step_price)
    vol_max = 1e-9
    for _, levels, _ in cl_data:
        for b, s in levels.values():
            vol_max = max(vol_max, b + s)
    #n_cells = sum(len(levels) for _, levels, _ in cl_data)
    cluster_item.show_text = True
    cluster_item.set_data(cl_data)
    #print(f"n_cells={n_cells}, show_text={cluster_item.show_text}, num_mode={num_mode}")
    candle_item.set_data(candles)

    poc_data = [(tc, _poc(levels)) for tc, levels, _ in cl_data if levels]
    poc_item.set_data(poc_data)

    # ценовой диапазон окна
    for x, o, h, l, c in candles:
        los.append(l)
        his.append(h)
    if not los:
        return
    lo, hi = min(los), max(his)
    pad_d = pad_u = 12 * point
    if marks_on:
        pad_d += MARK_OFF * point * 4
        pad_u += MARK_OFF * point * 4
    if patterns_on:
        pad_u += 15 * point
    lo -= pad_d
    hi += pad_u
    full_h = hi - lo
    x_first = bar_x[win_c[0][0]]
    x_last = bar_x[win_c[-1][0]]
    full_span = (x_last - x_first) + tf_sec
    if following:
        left = x_first - full_span * 0.05
        right = x_last + tf_sec + full_span * 0.35
    else:
        m = full_span * 0.20
        left, right = x_first - m, x_last + tf_sec + m
    cy = (lo + hi) / 2
    h = max(full_h * zoom_y, point * 10)
    cy = min(max(cy, hi - h / 2), lo + h / 2)
    view_x = (left, right)
    view_y = (cy - h / 2, cy + h / 2)
    if force_view:
        in_set_range = True
        plot.setXRange(*view_x, padding=0)
        plot.setYRange(*view_y, padding=0)
        in_set_range = False
        force_view = False
        compute_hot2_visible()
    else:
        (vx0, vx1), (vy0, vy1) = plot.getViewBox().viewRange()
        view_x, view_y = (vx0, vx1), (vy0, vy1)


    # ---- зоны ----
    labels = []          # <-- добавить
    ldata = []           # <-- добавить
    zdata = []
    for lo_z, hi_z in global_zones:
        zdata.append((lo_z, hi_z, VA_C, 0.15))
        labels.append((view_x[1], hi_z,
                       f"глобальная зона POC {lo_z:.5f}-{hi_z:.5f}",
                       VA_C, (1, 0.0)))
    for lo_z, hi_z, bull, t0_z in imb_zones:
        xs_z = bar_x.get(int(t0_z), view_x[0])
        zdata.append((lo_z, hi_z, IMB_C, 0.10, xs_z))
        tag = "BUY" if bull else "SELL"
        labels.append((view_x[1], hi_z,
                       f"имбаланс {tag}, вернёмся {lo_z:.5f}-{hi_z:.5f}",
                       IMB_C, (1, 0.0)))
    for lo_z, hi_z, bull in ob_zones:
        zdata.append((lo_z, hi_z, OB_C, 0.10))
        tag = "докупить BUY" if bull else "докупить SELL"
        labels.append((view_x[1], hi_z, f"ордер-блок: {tag} {lo_z:.5f}-{hi_z:.5f}",
                       OB_C, (1, 0.0)))
    # ---- Зоны РОС --------
    if poc_zones_on:
        for hi_z, lo_z in poc_zones:
            zdata.append((lo_z, hi_z, GOLD_ZONE_C, 0.18))
            labels.append((view_x[1], hi_z,
                           f"зона застоя POC {lo_z:.5f}-{hi_z:.5f}",
                           GOLD_ZONE_C, (1, 0.0)))

    # ---- горизонтальные линии ----
    if vah_level is not None:
        ldata.append((vah_level, VA_C, x0 := view_x[0], False))
        labels.append((x1r := view_x[1], vah_level, f"VAH {vah_level:.5f}", VA_C, (1, 0.0)))
        ldata.append((val_level, VA_C, view_x[0], False))
        labels.append((view_x[1], val_level, f"VAL {val_level:.5f}", VA_C, (1, 0.0)))
    for level, bull, t_sweep in liq_marks:
        xs = bar_x.get(float(t_sweep))
        if xs is None or level < view_y[0] or level > view_y[1]:
            continue
        color = UP_C if bull else DOWN_C
        ldata.append((level, color, xs, True))
        side = "BUY" if bull else "SELL"
        labels.append((view_x[1], level, f"ликвидность снята {side} {level:.5f}",
                       color, (1, 0.0)))

    zone_item.set_data(zdata)
    line_item.set_data(ldata)
    for p in (mt5.positions_get(symbol=SYMBOL) or []):
        color = UP_C if p.type == mt5.POSITION_TYPE_BUY else DOWN_C
        side = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
        xs = bar_x.get(float(p.time), view_x[0])
        ldata.append((p.price_open, color, xs, True))
        labels.append((view_x[1], p.price_open,
                       f"{side} {p.volume:.2f} @ "
                       f"{fmt_price(p.symbol, p.price_open)} "
                       f"{p.profit:+.2f}",
                       color, (1, 0.0)))
    for o in (mt5.orders_get(symbol=SYMBOL) or []):
        bull = o.type in (mt5.ORDER_TYPE_BUY_LIMIT, mt5.ORDER_TYPE_BUY_STOP,
                          mt5.ORDER_TYPE_BUY_STOP_LIMIT)
        color = UP_C if bull else DOWN_C
        name = ORDER_NAMES.get(o.type, str(o.type))
        ldata.append((o.price_open, color, view_x[0], True))
        labels.append((view_x[1], o.price_open,
                       f"{name} {o.volume_current:.2f} @ "
                       f"{fmt_price(SYMBOL, o.price_open)}",
                       color, (1, 0.0)))

    # ---- паттерны ----
    rects, ppocs = [], []
    if patterns_on:
        info = []
        for t0, _, levels, _ in win_c:
            ch = candle_by_time.get(int(t0))
            if ch is None or not levels:
                info.append(None)
            else:
                poc = _poc(levels)
                info.append({"t0": t0, "o": ch[0], "h": ch[1], "l": ch[2],
                             "c": ch[3], "poc": poc,
                             "pocv": levels[poc][0] + levels[poc][1]})
        found = find_patterns_in_info(info, cluster_step_price)
        if patterns_last:                     # «Фиг: посл.» — сканер
            src = scan_found.get((SYMBOL, current_tf)) or []
            if current_tf in SCAN_TFS and src:
                found = [f for f in src if win_c[0][0] <= f[0] <= win_c[-1][0]]
                found = found[-1:]
            else:                             # M1/D1 сканер не сканирует
                found = find_patterns_in_info(info, cluster_step_price)
                found = found[-1:] if found else []
        else:                                 # «Фиг: все» — вся история
            key = (SYMBOL, current_tf, cluster_step_price,
                   len(clusters), clusters[-1][0] if clusters else 0)
            if patterns_cache["key"] != key:
                patterns_cache["key"] = key
                patterns_cache["items"] = patterns_full_history()
            found = patterns_cache["items"]
        if not found and last_pattern:
            found = [last_pattern]
        if found:
            last_pattern = found[-1]
        for t0f, t0l, label, side, poc_line in found:
            t0f, t0l = float(t0f), float(t0l)
            _, col = _side_text(side)
            frame_c = col if side else MORDA_C
            if t0f in bar_x and t0l in bar_x:
                xa, xb = bar_x[t0f], bar_x[t0l] + tf_sec
                chs = []
                t = t0f
                while t <= t0l:
                    ch_tmp = candle_by_time.get(int(t))
                    if ch_tmp is not None:
                        chs.append(ch_tmp)
                    t += tf_sec
                if chs:
                    padp = point * 5
                    rlo = min(ch[2] for ch in chs) - padp
                    rhi = max(ch[1] for ch in chs) + padp
                    rects.append((xa - tf_sec * 0.1, rlo, xb + tf_sec * 0.1, rhi, frame_c))
                    full = f"{label.upper()} {side}" if side else label
                    labels.append(((xa + xb) / 2, rhi + padp * 2, full, frame_c, (0.5, 0.0)))
                if poc_line is not None:
                    ppocs.append((xa, poc_line, frame_c))
                    labels.append((view_x[1], poc_line, f"{poc_line:.5f}",
                                   frame_c, (1, 0.0)))
            elif poc_line is not None and win_c[0][0] <= t0f <= win_c[-1][0]:
                ppocs.append((view_x[0], poc_line, col if side else MORDA_C))
                labels.append((view_x[1], poc_line, f"{poc_line:.5f}",
                               col if side else MORDA_C, (1, 0.0)))
    pattern_item.set_data(rects, ppocs)

    # ---- дивергенции ----
    segs = []
    if len(win_c) >= DIV_LOOKBACK + 2:
        idx_of = {c[0]: start + k for k, c in enumerate(win_c)}
        for k in range(DIV_LOOKBACK, len(win_c)):
            t0 = win_c[k][0]
            ch = candle_by_time.get(int(t0))
            if ch is None:
                continue
            idx_i = idx_of[t0]
            delta_i = clusters[idx_i][3]
            prev = win_c[k - DIV_LOOKBACK:k]
            best = None
            for p_ in prev:
                chp = candle_by_time.get(int(p_[0]))
                if chp is None:
                    continue
                if best is None or chp[1] > best[1][1]:
                    best = (p_[0], chp, clusters[idx_of[p_[0]]][3])
            if best is None:
                continue
            t_prev, ch_prev, d_prev = best
            if ch[1] > best[1][1] and delta_i < d_prev:
                x1, x2 = bar_x[t_prev] + tf_sec / 2, bar_x[t0] + tf_sec / 2
                segs.append((x1, ch_prev[1], x2, ch[1], DIV_BEAR_C, True))
                labels.append((x2, ch[1], "DIV SELL", DIV_BEAR_C, (0.5, 0.0)))
                continue
            lows = [(p_[0], candle_by_time[p_[0]], clusters[idx_of[p_[0]]][3])
                    for p_ in prev if int(p_[0]) in candle_by_time]
            if lows:
                t_lp, ch_lp, d_lp = min(lows, key=lambda z: z[1][2])
                if ch[2] < ch_lp[2] and delta_i > d_lp:
                    x1, x2 = bar_x[t_lp] + tf_sec / 2, bar_x[t0] + tf_sec / 2
                    segs.append((x1, ch_lp[2], x2, ch[2], DIV_BULL_C, True))
                    labels.append((x2, ch[2], "DIV BUY", DIV_BULL_C, (0.5, 1.0)))
    seg_item.set_data(segs, [])

    # ---- метки баров ----
    marks = []
    if marks_on:
        step = cluster_step_price
        off = MARK_OFF * point
        for t0, _, _, _ in win_c:
            ch = candle_by_time.get(int(t0))
            cl = clusters_map_levels(t0)
            if ch is None or not cl:
                continue
            poc = _poc(cl)
            btype = bar_type(ch[0], ch[3], poc, step)
            if btype is None:
                continue
            x = bar_x[t0] + tf_sec / 2
            bull = ch[3] >= ch[0]
            is_stop = btype[0] in ("S", "P")
            color = STOP_C if is_stop else DRIVE_C
            if bull:
                y0, y1 = ((ch[1] + off, ch[1] + off * 4) if is_stop
                          else (ch[2] - off, ch[2] - off * 4))
            else:
                y0, y1 = ((ch[2] - off, ch[2] - off * 4) if is_stop
                          else (ch[1] + off, ch[1] + off * 4))
            marks.append((x, y0, y1, color, BAR_LABELS[btype]))
            labels.append((x, y1, BAR_LABELS[btype], color,
                           (0.5, 1.0) if y1 > y0 else (0.5, 0.0)))
    seg_item.set_data(segs, marks)
    if MARKS_MODES[marks_idx] == "Подсказки":
        for t, ch in candle_by_time.items():
            o, h, l, c = ch
            cl = clusters_map_levels(float(t))
            hint = candle_hint(o, h, l, c, cl)
            if not hint:
                continue
            x = bar_x.get(float(t))
            if x is None:
                continue
            if hint == "ПОВ":
                labels.append((x, h, "ПОВ ▲", UP_C, (0.5, 1.0)))
            else:
                labels.append((x, l, "ПОН ▼", DOWN_C, (0.5, 0.0)))

    # ---- периоды ----
    pdata = []
    if current_tf != "M1":
        prev = period_id(clusters[start - 1][0]) if start > 0 else None
        for t0, _, _, _ in win_c:
            pid = period_id(t0)
            if prev is not None and pid != prev:
                pdata.append((bar_x[t0], PERIOD_C))
                fmt = "%d.%m" if current_tf in ("H1", "H4", "D1") else "%H:%M"
                labels.append((bar_x[t0] + tf_sec * 0.1, view_y[1],
                               utc_naive(t0).strftime(fmt), PERIOD_C, (0.0, 1.1)))
            prev = pid
    vline_item.set_data(pdata)

    # ---- тренды в углу ----
    parts = []
    for tf, t in trend_lines:
        color = UP_C if t == "BUY" else DOWN_C if t == "SELL" else "#8b949e"
        parts.append(f'<span style="color:{color}">{tf} {t or "—"}'
                     f"</span>")
    trend_item.setHtml(
        f'<span style="font-size:9pt;font-weight:bold">'
        + "&nbsp;&nbsp;&nbsp;".join(parts) + "</span>")
    trend_item.setPos(view_x[1], view_y[1])

    # ---- объёмы слева ----
    rows = []
    vlabels = []
    step_h = cluster_step_price * 0.45
    for lv, (buy, sell, n) in sorted(vol_cache.items()):
        if lv < view_y[0] - step_h * 3 or lv > view_y[1] + step_h * 3:
            continue
        rows.append((lv, buy / vol_vmax if vol_vmax else 0.0,
                     sell / vol_vmax if vol_vmax else 0.0))
    volume_item.set_data(rows)
    if vol_hot is not None:
        buy, sell, n = vol_cache.get(vol_hot, [0, 0, 0])
        dom = "Покупка" if buy >= sell else "Продажа"
        share = max(buy, sell) / (buy + sell) * 100 if (buy + sell) > 0 else 0
        vlabels.append((view_x[0], vol_hot,
                        f"♥ {vol_hot:.5f} | {buy + sell:.0f} за {n} бар. | "
                        f"{dom} ({share:.0f}%)", POC_C, (0.0, 0.5)))
    if vol_hot2 is not None:
        buy2, sell2, n2 = vol_cache.get(vol_hot2, [0, 0, 0])
        vlabels.append((view_x[0], vol_hot2,
                        f"2: {vol_hot2:.5f} | {buy2 + sell2:.0f} за {n2} бар.",
                        POC_C, (0.0, 0.5)))
    main_labels.update(labels)
    vol_labels.update(vlabels)

    t0_str = utc_naive(win_c[0][0]).strftime("%d.%m %H:%M")
    t1_str = utc_naive(win_c[-1][1]).strftime("%d.%m %H:%M")
    plot.setTitle(f"{SYMBOL} {current_tf} | {t0_str} — {t1_str} (UTC) | "
                  f"зелёный buy / красный sell, жёлтый POC")

# ====================== УПРАВЛЕНИЕ ======================
def full_refresh():
    global force_view
    load_history()
    sync_to_now()
    build_clusters(TIMEFRAMES[current_tf][1])
    compute_volumes()
    rebuild_analysis()
    update_zones()
    force_view = True
    draw()


def on_range_changed():
    global view_bars_cur, view_end, following
    if in_set_range or force_view or view_end is None:
        return
    vb = plot.getViewBox()
    (x0, x1), (y0, y1) = vb.viewRange()
    tf_sec = TIMEFRAMES[current_tf][1]
    idx = int(round(x1 / tf_sec))
    new_end = max(1, min(len(clusters), idx))
    if new_end != view_end:
        view_end = new_end
        following = (view_end == len(clusters))
    n = max(10, min(int((x1 - x0) / tf_sec), len(clusters) or 10))
    view_bars_cur = n
    draw()
plot.getViewBox().sigRangeChanged.connect(on_range_changed)

def toggle_num_mode():
    global num_mode
    num_mode = {"max": "sides", "sides": "delta", "delta": "max"}[num_mode]
    draw()

def toggle_marks():
    global marks_idx, marks_on
    marks_idx = (marks_idx + 1) % len(MARKS_MODES)
    marks_on = MARKS_MODES[marks_idx] == "Бары"
    btns["Метки"].setText(MARKS_MODES[marks_idx])
    draw()

def toggle_poc_zones():
    global poc_zones_on
    poc_zones_on = not poc_zones_on
    draw()

def toggle_patterns():
    global patterns_last
    patterns_last = not patterns_last
    btns["Фиг: посл."].setText("Фиг: посл." if patterns_last else "Фиг: все")
    draw()

def switch_tf(tf):
    global current_tf, force_view
    if tf == current_tf:
        return
    current_tf = tf
    for k, b in tf_buttons.items():
        b.setChecked(k == current_tf)
    force_view = True
    full_refresh()

def switch_symbol(sym):
    global SYMBOL, force_view
    if sym == SYMBOL:
        return
    old = SYMBOL
    SYMBOL = sym
    if not select_symbol():
        print(f"Символ {SYMBOL} недоступен у брокера")
        SYMBOL = old
        sym_box.setCurrentText(SYMBOL)
        return
    global tick_chunks, clusters, cluster_map, view_end, last_processed_msc
    global prev_price_state, new_bar_seen, following
    global vol_cache, vol_vmax, vol_hot, vol_hot_rate, vol_hot2, vol_hot2_rate
    global poc_zones, last_pattern, imb_zones, ob_zones, liq_marks, rates_cache
    tick_chunks, clusters, cluster_map = [], [], {}
    view_end = None
    last_processed_msc, prev_price_state = 0, None
    new_bar_seen = False
    following = True
    vol_cache = defaultdict(lambda: [0.0, 0.0, 0])
    vol_vmax, vol_hot, vol_hot_rate = 0.0, None, 0.0
    vol_hot2, vol_hot2_rate = None, 0.0
    poc_zones, global_zones, last_pattern, imb_zones, ob_zones, liq_marks = \
        [], [], None, [], [], []
    rates_cache = {"tf": None, "rates": None, "ts": 0.0, "count": 0}
    candle_by_time.clear()
    force_view = True
    full_refresh()

def open_step_settings():
    dlg = QtWidgets.QDialog(win)
    dlg.setWindowTitle("Шаг кластера")
    dlg.setStyleSheet(
        f"QDialog, QLabel {{ background:#161b22; color:{TEXT_C}; }}"
        f"QSpinBox {{ background:#0d1117; color:{TEXT_C}; }}")
    lay = QtWidgets.QFormLayout(dlg)
    lay.setLabelAlignment(QtCore.Qt.AlignmentFlag.AlignRight)
    edits = {}
    for tf in ORDER:
        sp = QtWidgets.QSpinBox()
        sp.setRange(1, 1_000_000)
        sp.setValue(CLUSTER_STEP[tf])
        sp.setFixedWidth(120)
        lay.addRow(f"{tf}:", sp)
        edits[tf] = sp
    note = QtWidgets.QLabel("Шаг кластера в тиках (1 тик = point).\n"
                            "Меньше шаг — больше кластеров на свече.")
    note.setStyleSheet(f"color:{PERIOD_C};")
    lay.addRow(note)
    row = QtWidgets.QHBoxLayout()
    ok = QtWidgets.QPushButton("Применить")
    cancel = QtWidgets.QPushButton("Отмена")
    row.addStretch(1)
    row.addWidget(ok)
    row.addWidget(cancel)
    lay.addRow(row)

    def apply_():
        for tf, sp in edits.items():
            CLUSTER_STEP[tf] = sp.value()
        dlg.accept()
        full_refresh()

    ok.clicked.connect(apply_)
    cancel.clicked.connect(dlg.reject)
    dlg.exec()

btns["⟳"].clicked.connect(full_refresh)
btns["⇄"].clicked.connect(toggle_num_mode)
btns["Метки"].clicked.connect(toggle_marks)
btns["Фиг: посл."].clicked.connect(toggle_patterns)
btns["Зоны POC"].clicked.connect(toggle_poc_zones)
btns["Шаг"].clicked.connect(open_step_settings)
for tf, b in tf_buttons.items():
    b.clicked.connect(lambda checked, t=tf: switch_tf(t))
sym_box.activated.connect(lambda _: switch_symbol(sym_box.currentText()))

def live_update():
    update_positions()
    global last_redraw_ts
    if not check_mt5():
        return
    update_positions()
    slot = int(time.time() // SCAN_INTERVAL)
    if slot != scan_last_slot and scan_last_slot != -1:
        run_scan()
    if not pull_new_ticks():
        return
    global new_bar_seen
    if new_bar_seen:
        new_bar_seen = False
        compute_volumes()
        rebuild_analysis()
        update_zones()
        if following:
            force_view = True
        last_redraw_ts = time.time()
        draw()
        return
    now = time.time()
    if now - last_redraw_ts >= REDRAW_MS / 1000.0:
        last_redraw_ts = now
        draw()

def check_mt5():                # если закрыли терминал и опять открыли, переподключаемся
    """Терминал перезапустили — переподключаемся и перезагружаем историю."""
    global last_reconnect
    if mt5.terminal_info() is not None:
        return True
    now = time.time()
    if now - last_reconnect < 5.0:
        return False
    last_reconnect = now
    print("MT5 отключился — переподключаюсь...")
    mt5.shutdown()
    if not mt5.initialize(path=mt5_path):
        print(f"  пока не вышло: {mt5.last_error()}")
        return False
    if not select_symbol():
        print("  терминал запустился, но символ ещё не готов")
        return False
    print("MT5 переподключился — перезагружаю историю")
    full_refresh()
    QtCore.QTimer.singleShot(200, run_scan)
    return True

timer = QtCore.QTimer()
timer.timeout.connect(live_update)
timer.start(REFRESH_MS)

# ====================== ЗАПУСК ======================
try:
    init_mt5()
    load_history()
    sync_to_now()
    build_clusters(TIMEFRAMES[current_tf][1])
    compute_volumes()
    rebuild_analysis()
    update_zones()
    tf_buttons[current_tf].setChecked(True)
    draw()
    win.show()
    QtCore.QTimer.singleShot(200, run_scan)
    QtWidgets.QApplication.exec()
    print("Цикл событий завершился штатно (окно закрыто)")
except Exception:
    traceback.print_exc()
finally:
    os._exit(0)     # обходим фазу разрушения Python — там и падает
