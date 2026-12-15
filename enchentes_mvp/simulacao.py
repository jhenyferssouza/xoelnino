# -*- coding: utf-8 -*-
"""
Xô El Niño — Motor Multiagente e Regras Hidrológicas (Backend Python Puro)
"""
import io
import json
import math
import os
import random
import struct
import sys
import wave
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import plotly.graph_objects as go

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agentes.comunicacao import (
    CommunicationAlertAgent,
    ConsolidatedInput,
    RiskLevel,
    SafeLocation,
    UserPreference,
)
from agentes.geo_client import RIVER_REGISTRY, consultar_impacto_e_abrigos
from orquestrador import OrquestradorHidrologico, carregar_comm_agent, salvar_comm_agent

# ═══ 0. CONSTANTES E RIOS DA CIDADE (FONTE ÚNICA COMPARTILHADA) ══════════════
ENCERRADO = "Encerrado (Pós-Inundação)"
SCENARIOS = ["Normal", "Atenção", "Alerta", "Emergência", ENCERRADO]
STATE_LABEL = {
    "Normal": "Normal",
    "Atenção": "Atenção",
    "Alerta": "Alerta",
    "Emergência": "Emergência",
    ENCERRADO: "Encerrado",
}
SCN_COLOR = {
    "Normal": "#10B981",
    "Atenção": "#F59E0B",
    "Alerta": "#F97316",
    "Emergência": "#EF4444",
    ENCERRADO: "#06B6D4",
}
COTA_COLOR = {"Atenção": "#F59E0B", "Alerta": "#F97316", "Transbordamento": "#EF4444"}
FREQ_LIMIT = 5
STATE_FILE = Path(__file__).with_name(".estado_hidroalerta.json")

_ORQUESTRADOR = OrquestradorHidrologico()

VIATURAS_DISPONIVEIS = [
    "VTR-01 • Defesa Civil",
    "VTR-02 • Defesa Civil",
    "AB-04 • Corpo de Bombeiros",
    "USA-02 • SAMU 192",
    "EQ-AS01 • Assistência Social",
]

RESCUE_STATUS_ORDER = {
    "Pendente": 0,
    "Viatura Despachada": 1,
    "Resgate Concluído": 2,
}

RIVERS = [dict(RIVER_REGISTRY[rid]) for rid in ("quilombo", "atibaia", "anhumas")]
RIVERS_BY_ID = {r["id"]: r for r in RIVERS}


def m(v, d=2):
    return f"{v:.{d}f}".replace(".", ",")


# ═══ 1. SINCRONISMO COMPARTILHADO ENTRE OS ARQUIVOS ══════════════════════════
_PRESET_BASE = {
    "Normal": dict(level=1.42, rate=0.0, fail=False, receding=False),
    "Atenção": dict(level=2.68, rate=0.4, fail=False, receding=False),
    "Alerta": dict(level=3.62, rate=0.9, fail=False, receding=False),
    "Emergência": dict(level=4.38, rate=1.8, fail=True, receding=False),
    ENCERRADO: dict(level=2.05, rate=-1.2, fail=False, receding=True),
}

_ESTADO_WOKWI_TO_SCN = {
    "Normal": "Normal",
    "Atencao": "Atenção",
    "Alerta": "Alerta",
    "Emergencia": "Emergência",
}


def preset_values(river, scn):
    base = _PRESET_BASE[scn]
    sc = river["level_scale"]
    lvl = round(min(river["ruler_max"], base["level"] * sc), 2)
    rate = round(base["rate"] * sc, 1)
    return lvl, rate, base["fail"], base["receding"]


def run_pipeline_via_orquestrador(state, rid):
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    event_id = rs.get("alert_id") or f"EVT-{rid.upper()}"
    comm_store = state.setdefault(
        "comm_agent",
        {"user_history": {}, "audit_log": [], "pending_human_queue": {}},
    )

    resultado = _ORQUESTRADOR.executar_ciclo(
        river=river,
        river_state=rs,
        comm_store=comm_store,
        event_id=event_id,
    )

    geo_res = consultar_impacto_e_abrigos(
        river_id=rid,
        water_level_m=float(rs["sim_level"]),
        scn=rs["scn"],
    )
    resolved_geo = geo_res.get("resolved", {})
    risco_atual = dict(resultado.get("risco") or {})
    for k, v in resolved_geo.items():
        if k in ("main", "alt") and isinstance(v, dict) and v.get("nome") not in (None, "", "A", "B"):
            risco_atual[k] = v
        elif k in ("areas", "route") and isinstance(v, list) and len(v) > 0:
            risco_atual[k] = v
        elif k in ("pop_total", "vuln_total", "avoid", "t_walk", "t_car") and v is not None:
            risco_atual[k] = v

    resultado["risco"] = risco_atual
    rs["pipeline_cache"] = resultado
    return resultado


def classify_scenario(river, level, rate, receding=False, wokwi_estado=None):
    cotas = river["cotas"]
    if receding and rate <= 0 and level < cotas["Atenção"]:
        return ENCERRADO
    emg_limit = round(cotas["Transbordamento"] - 0.15, 2)
    if level >= emg_limit:
        return "Emergência"
    if level >= cotas["Alerta"]:
        return "Alerta"
    if level >= cotas["Atenção"]:
        return "Atenção"
    if receding and rate <= 0:
        return ENCERRADO
    return "Normal"


def _atomic_write(state):
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    os.replace(tmp, STATE_FILE)


def create_initial_state():
    state = {
        "version": 1,
        "rivers": {},
        "alert_seq": 411,
        "rescue_seq": 421,
        "sent_count": 0,
        "comm_agent": {
            "user_history": {},
            "audit_log": [],
            "pending_human_queue": {},
        },
    }
    for r in RIVERS:
        rid = r["id"]
        lvl, rate, fail, rec = preset_values(r, r["default_scn"])
        state["rivers"][rid] = dict(
            scn="Normal",
            sim_level=lvl,
            sim_rate=rate,
            sim_fail=fail,
            sim_receding=rec,
            wokwi_monitor={},
            wokwi_output={},
            pipeline_cache={},
            audit=[],
            queue=seed_queue(r),
            alert_id=None,
            authorized=False,
            held=False,
            show_routes=False,
            show_rescue=False,
            show_dc_details=False,
            rescue_ok=None,
            custom_drafts={},
        )
        sync_simulation_to_river(state, rid, source="Inicialização", persist=False)
    _atomic_write(state)
    return state


def _normalize_queue_items(state):
    for r in RIVERS:
        rs = state["rivers"][r["id"]]
        for item in rs.get("queue", []):
            item.setdefault("status", "Pendente")
            item.setdefault("viatura", None)
            item.setdefault("despachado_em", None)
            item.setdefault("concluido_em", None)


def load_state():
    if STATE_FILE.exists():
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "rivers" in data and all(r["id"] in data["rivers"] for r in RIVERS):
                _normalize_queue_items(data)
                return data
        except Exception:
            pass
    return create_initial_state()


def save_state(state):
    state["version"] = int(state.get("version", 0)) + 1
    _atomic_write(state)


# ═══ 2. INTERFACES DOS AGENTES (CONSUMINDO O ORQUESTRADOR) ═══════════════════
def _get_river_sim(river, state=None):
    state = state or load_state()
    rs = state["rivers"][river["id"]]
    return rs["scn"], rs["sim_level"], rs["sim_rate"], rs["sim_fail"], rs["sim_receding"]


def _ensure_pipeline(river, state=None):
    state = state or load_state()
    rs = state["rivers"][river["id"]]
    cache = rs.get("pipeline_cache")
    if not cache or "previsao" not in cache or "risco" not in cache:
        cache = run_pipeline_via_orquestrador(state, river["id"])
    return cache


def agent1(river, state=None):
    state = state or load_state()
    rs = state["rivers"][river["id"]]
    scn, level, rate, fail, _ = _get_river_sim(river, state)
    wokwi_out = rs.get("wokwi_output") or {}
    w_diag = wokwi_out.get("diagnostico_sensor", "OK")
    ok = 3 if fail else 4
    diag = (
        f"Falha detectada ({w_diag}): leitura ausente no {river['sensor_fail_name']}. "
        "Estimativa mantida com 3 sensores redundantes (confiança reduzida)."
        if fail
        else f"Sensores ativos e coerentes (Wokwi: {w_diag})."
    )
    return dict(
        level=round(level, 2),
        rate=round(rate, 1),
        ok=ok,
        total=4,
        fail=fail,
        diag=diag,
        state=STATE_LABEL[scn],
        wokwi=wokwi_out,
    )


def _amortecer_curva_transbordo(river, nivel_atual, a2):
    c_tra = float(river["cotas"]["Transbordamento"])
    mid_orig = list(a2.get("mid", []))
    up_orig = list(a2.get("upper", []))
    lo_orig = list(a2.get("lower", []))

    if not mid_orig:
        return a2

    mid_adj, up_adj, lo_adj = [], [], []
    prev_orig = float(nivel_atual)
    prev_adj = float(nivel_atual)

    for idx, m_val in enumerate(mid_orig):
        m_val = float(m_val)
        delta = m_val - prev_orig

        if prev_adj >= c_tra and delta > 0:
            fator_planicie = 0.22 / (1.0 + 0.25 * idx)
            novo_m = prev_adj + delta * fator_planicie
        elif prev_adj < c_tra and m_val > c_tra and delta > 0:
            parte_varzea = m_val - c_tra
            fator_planicie = 0.22 / (1.0 + 0.25 * idx)
            novo_m = c_tra + parte_varzea * fator_planicie
        else:
            novo_m = prev_adj + delta

        spread_up = max(0.06, (float(up_orig[idx]) - m_val) if idx < len(up_orig) else 0.12)
        spread_lo = max(0.06, (m_val - float(lo_orig[idx])) if idx < len(lo_orig) else 0.12)
        if novo_m > c_tra:
            spread_up *= 1.25
            spread_lo *= 1.15

        mid_adj.append(round(novo_m, 2))
        up_adj.append(round(novo_m + spread_up, 2))
        lo_adj.append(round(max(0.05, novo_m - spread_lo), 2))

        prev_orig = m_val
        prev_adj = novo_m

    out = dict(a2)
    out["mid"] = mid_adj
    out["upper"] = up_adj
    out["lower"] = lo_adj
    return out


def agent2(river, state=None):
    state = state or load_state()
    cache = _ensure_pipeline(river, state)
    _, level, _, _, _ = _get_river_sim(river, state)
    return _amortecer_curva_transbordo(river, level, cache["previsao"])


def history(river, state=None):
    scn, level, rate, _, receding = _get_river_sim(river, state)
    c_tra = river["cotas"]["Transbordamento"]
    rnd = random.Random(f"{river['id']}_{scn}_{round(level, 2)}_{round(rate, 1)}")
    rows = []

    if scn == ENCERRADO or (receding and rate < 0):
        peak = max(level + 1.8, c_tra + 0.25)
        anchors = [(6.0, round(peak * 0.82, 2)), (4.5, round(peak, 2)), (2.5, round((peak + level) / 2, 2)), (0.0, level)]
        for i in range(25):
            h = 6.0 - i * 0.25
            v = anchors[-1][1]
            for a, b in zip(anchors, anchors[1:]):
                if a[0] >= h >= b[0]:
                    v = a[1] + (b[1] - a[1]) * ((a[0] - h) / (a[0] - b[0]))
                    break
            v = max(0.10, v + (rnd.uniform(-0.02, 0.02) if i < 24 else 0.0))
            rows.append({"h": -h, "nivel": v})
    else:
        v_mh = rate * 0.60
        for i in range(25):
            h = 6.0 - i * 0.25
            if i == 24:
                v = level
            else:
                delta = v_mh * h * 0.72
                v = max(0.15, level - delta + rnd.uniform(-0.02, 0.02))
            rows.append({"h": -h, "nivel": v})
    return pd.DataFrame(rows)


def _resolve_geo_for_river(river, state=None):
    state = state or load_state()
    scn, level, _, _, _ = _get_river_sim(river, state)
    geo = consultar_impacto_e_abrigos(river["id"], float(level), scn=scn)
    return geo["resolved"]


def agent3(river, state=None):
    state = state or load_state()
    cache = _ensure_pipeline(river, state)
    risco = cache.get("risco") or {}
    resolved = _resolve_geo_for_river(river, state)

    areas = risco.get("areas") or resolved["areas"]
    pop_total = risco.get("pop_total") if risco.get("pop_total") is not None else resolved["pop_total"]
    vuln_total = risco.get("vuln_total") if risco.get("vuln_total") is not None else resolved["vuln_total"]
    critical = risco.get("critical") if risco.get("critical") is not None else resolved["critical"]

    return dict(
        areas=areas,
        pop_total=int(pop_total or 0),
        critical=critical,
        vuln_total=int(vuln_total or 0),
    )


def agent4(river, state=None):
    state = state or load_state()
    cache = _ensure_pipeline(river, state)
    risco = cache.get("risco") or {}
    resolved = _resolve_geo_for_river(river, state)

    raw_main = risco.get("main")
    raw_alt = risco.get("alt")

    main_sh = raw_main if (isinstance(raw_main, dict) and raw_main.get("nome") not in (None, "", "A", "B")) else resolved["main"]
    alt_sh = raw_alt if (isinstance(raw_alt, dict) and raw_alt.get("nome") not in (None, "", "A", "B")) else resolved["alt"]

    return dict(
        main=main_sh,
        alt=alt_sh,
        route=risco.get("route") or resolved["route"],
        avoid=risco.get("avoid") or resolved["avoid"],
        t_walk=risco.get("t_walk") or resolved["t_walk"],
        t_car=risco.get("t_car") or resolved["t_car"],
    )


def maps_route_url(a4, city="Campinas, SP"):
    main_sh = a4.get("main") or {}
    if main_sh.get("lat") is not None and main_sh.get("lon") is not None:
        dest = f"{main_sh['lat']},{main_sh['lon']}"
    else:
        dest = quote(f"{main_sh.get('end', '')}, {city}")
    origin = quote(f"{a4['route'][0]}, {city}") if a4.get("route") else ""
    wp = "|".join(f"{p.split('(')[0].strip()}, {city}" for p in a4.get("route", [])[1:-1])
    return (
        "https://www.google.com/maps/dir/?api=1"
        + (f"&origin={origin}" if origin else "")
        + f"&destination={dest}"
        + (f"&waypoints={quote(wp)}" if wp else "")
        + "&travelmode=walking"
    )


VUL_PTS = {
    "Acamado": 25,
    "Mobilidade reduzida": 15,
    "Idoso": 12,
    "Gestante": 12,
    "Bebê": 10,
    "Criança": 8,
    "Pessoa com deficiência": 15,
}
URG = {"Preciso de orientação": 2, "Estou isolado e a água está subindo": 4, "Risco imediato à vida": 5}
SEED_VISIBLE = ("Alerta", "Emergência", ENCERRADO)


def q_score(r):
    return r["urg"] * 20 + sum(VUL_PTS.get(v, 0) for v in r["vuln"]) + max(0, r["pessoas"] - 1) * 2


def q_label(sc):
    return ("Crítica", "#EF4444") if sc >= 95 else (("Alta", "#F97316") if sc >= 70 else ("Média", "#F59E0B"))


def seed_queue(river):
    a = river["areas"]
    return [
        dict(
            id="R-0412",
            hora="14:21",
            local=f"{a[1]['rua']}, 1180 • {a[1]['bairro']}",
            pessoas=3,
            urg=4,
            vuln=["Acamado"],
            obs="Idoso acamado, água chegando à calçada",
            origem="Linha 199",
            seed=True,
            status="Pendente",
            viatura=None,
            despachado_em=None,
            concluido_em=None,
        ),
        dict(
            id="R-0415",
            hora="14:26",
            local=f"{a[min(4, len(a) - 1)]['rua']}, 64 • {a[min(4, len(a) - 1)]['bairro']}",
            pessoas=2,
            urg=3,
            vuln=["Bebê"],
            obs="Família com bebê de 4 meses",
            origem="Linha 199",
            seed=True,
            status="Pendente",
            viatura=None,
            despachado_em=None,
            concluido_em=None,
        ),
        dict(
            id="R-0418",
            hora="14:29",
            local=f"{a[0]['rua']}, 210 • {a[0]['bairro']}",
            pessoas=1,
            urg=2,
            vuln=["Mobilidade reduzida"],
            obs="Usa cadeira de rodas",
            origem="Linha 199",
            seed=True,
            status="Pendente",
            viatura=None,
            despachado_em=None,
            concluido_em=None,
        ),
    ]


CLOSURE_CARE = [
    "Evite contato com a água e a lama da enchente: há risco de leptospirose.",
    "Higienize mãos, objetos e superfícies com água sanitária, seguindo a orientação da Vigilância Sanitária.",
    "Não religue a energia com a instalação molhada; chame a concessionária.",
    "Descarte alimentos que tocaram a água e ferva ou clore a água de beber.",
    "Febre, dor de cabeça, dor nas panturrilhas ou olhos vermelhos em até 30 dias: procure a UBS.",
]

SCN_TO_RISK = {
    "Normal": RiskLevel.OBSERVACAO,
    "Atenção": RiskLevel.ATENCAO,
    "Alerta": RiskLevel.ALERTA,
    "Emergência": RiskLevel.EMERGENCIA,
    ENCERRADO: RiskLevel.ENCERRAMENTO,
}


def get_comm_agent(state) -> CommunicationAlertAgent:
    store = state.setdefault("comm_agent", {"user_history": {}, "audit_log": [], "pending_human_queue": {}})
    return carregar_comm_agent(store)


def build_consolidated_input(river, scn, state, profile="GERAL") -> ConsolidatedInput:
    a1, a2, a3, a4 = agent1(river, state), agent2(river, state), agent3(river, state), agent4(river, state)
    rs = state["rivers"][river["id"]]
    event_id = rs.get("alert_id") or f"EVT-{river['id'].upper()}"

    affected = [a["bairro"] for a in a3["areas"] if a["eta"] is not None] or [river["areas"][0]["bairro"]]
    main_area = affected[0]

    locations = [
        SafeLocation(name=a4["main"]["nome"], address=a4["main"]["end"], accessibility=["rampa"]),
        SafeLocation(name=a4["alt"]["nome"], address=a4["alt"]["end"], accessibility=[]),
    ]

    rate_txt = f"subindo {m(abs(a1['rate']), 1)} cm/min" if a1["rate"] > 0 else "estável/baixando"
    justification = (
        f"Nível do {river['name']} em {m(a1['level'])} m ({rate_txt}), "
        f"probabilidade de transbordo de {a2['prob']}% ({a2['ttc']})."
    )

    users = [
        UserPreference(
            user_id=f"citizen_{river['id']}_{profile.lower()}",
            area=main_area,
            audience_profile=profile,
            channels=["push", "whatsapp"],
            accessibility_needs=["texto", "audio", "icones"],
        )
    ]

    return ConsolidatedInput(
        event_id=event_id,
        risk_level=SCN_TO_RISK[scn],
        affected_areas=affected,
        safe_locations=locations,
        recommended_routes=[" → ".join(a4["route"])],
        alert_justification=justification,
        target_users=users,
    )


def agent5(river, scn, authorized, state=None, profile="GERAL"):
    state = state or load_state()
    rs = state["rivers"][river["id"]]
    a4 = agent4(river, state)
    rname = river["name"]
    dest = f"{a4['main']['nome']} • {a4['t_walk']} min a pé ({a4['t_car']} min de carro)"

    draft_kind = {
        "Normal": "normal",
        "Atenção": "atencao",
        "Alerta": "alerta",
        "Emergência": "emergencia",
        ENCERRADO: "encerrado",
    }[scn]

    comm = get_comm_agent(state)
    c_input = build_consolidated_input(river, scn, state, profile=profile)
    custom = rs.get("custom_drafts", {}).get(scn)
    if isinstance(custom, dict) and custom.get("why"):
        c_input.alert_justification = custom["why"]

    preview_payload = comm._build_message_content(c_input, c_input.target_users[0])
    texto_gerado = str(preview_payload.get("text", ""))

    steps = []
    if scn != "Normal":
        if scn == ENCERRADO:
            steps = [
                "Não beba água da torneira sem ferver ou tratar com hipoclorito; descarte alimentos molhados.",
                "Evite contato com lama ou água parada sem botas e luvas para prevenir leptospirose.",
                "Só religue a energia com o local seco e verifique rachaduras antes de entrar.",
            ]
        else:
            steps = [
                "Mantenha a calma e desligue a energia elétrica se estiver em área segura.",
                f"Dirija-se para {a4['main']['nome']} ({a4['main']['end']}).",
                f"Siga pela rota recomendada: {' → '.join(a4['route'])}.",
            ]

    titles = {
        "normal": f"Sem risco de alagamento no {rname}",
        "atencao": f"Atenção: chuva forte e elevação do {rname}",
        "alerta": f"Alerta: risco de transbordamento no {rname}",
        "emergencia": f"EMERGÊNCIA ({rname}): risco iminente de inundação. Saia agora",
        "encerrado": f"Alerta encerrado no {rname}: cuidados ao retornar",
    }

    title_final = custom["title"] if (isinstance(custom, dict) and custom.get("title")) else titles[draft_kind]

    draft = dict(
        kind=draft_kind,
        header=f"DEFESA CIVIL • {rname.upper()} • {scn.upper()}",
        color=SCN_COLOR[scn],
        title=title_final,
        why=c_input.alert_justification,
        steps=steps,
        dest=dest,
        tone=draft_kind,
        authorized=authorized,
        audio_text=texto_gerado,
        audio_ssml=preview_payload.get("audio_ssml", ""),
        icons=preview_payload.get("icons", []),
    )

    has_citizen_alert = scn != "Normal" and bool(authorized)
    needs_auth = scn != "Normal" and not bool(authorized)
    return dict(draft=draft, citizen=draft if has_citizen_alert else None, needs_auth=needs_auth)


# ═══ 3. ÁUDIO OFFLINE ════════════════════════════════════════════════════════
@lru_cache(maxsize=16)
def make_wav(kind):
    sr = 22050

    def tone(f, d, vol=0.5):
        n, fade = int(sr * d), int(sr * 0.012)
        return [vol * min(1, i / fade, (n - i) / fade) * math.sin(2 * math.pi * f * i / sr) for i in range(n)]

    def sweep(f0, f1, d, vol=0.5):
        n, ph, out = int(sr * d), 0.0, []
        for i in range(n):
            ph += 2 * math.pi * (f0 + (f1 - f0) * i / n) / sr
            out.append(vol * min(1, i / 300, (n - i) / 300) * math.sin(ph))
        return out

    gap = lambda d: [0.0] * int(sr * d)
    s = []
    if kind == "emergencia":
        for _ in range(3):
            s += sweep(600, 1000, 0.45) + sweep(1000, 600, 0.45)
        s += gap(0.25) + tone(880, 0.18) + gap(0.1) + tone(880, 0.18) + gap(0.1) + tone(880, 0.35)
    elif kind == "alerta":
        for _ in range(2):
            for _ in range(3):
                s += tone(740, 0.22) + gap(0.14)
            s += gap(0.35)
    elif kind == "atencao":
        s += tone(523, 0.3, 0.4) + gap(0.1) + tone(659, 0.45, 0.4)
    elif kind == "encerrado":
        s += tone(523, 0.3, 0.4) + gap(0.1) + tone(659, 0.3, 0.4) + gap(0.1) + tone(784, 0.55, 0.4)
    else:
        s += tone(440, 0.4, 0.3)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x)) * 32767)) for x in s))
    return buf.getvalue()


# ═══ 4. CSS DA RÉGUA HIDROMÉTRICA ════════════════════════════════════════════
CSS = """
<style>
.rw{position:relative;height:360px;width:100%;max-width:340px;}
.rw .ruler{position:absolute;left:44px;top:0;bottom:0;width:86px;border:2px solid rgba(186,230,253,.55);border-radius:8px;background:rgba(2,10,22,.65);overflow:hidden;}
.water{position:absolute;left:0;right:0;bottom:0;background:linear-gradient(180deg,#2DD4BF 0%,#22A7C9 35%,#075985 100%);transition:height .8s;}
.water::before{content:"";position:absolute;left:0;right:0;top:-10px;height:12px;background:radial-gradient(circle at 10px 12px,#2DD4BF 8px,transparent 9px) repeat-x;background-size:20px 12px;animation:wv 2.6s linear infinite;}
.tk{position:absolute;left:0;width:38px;text-align:right;font:600 12.5px 'IBM Plex Sans',sans-serif;color:#94A3B8;transform:translateY(50%);}
.tl{position:absolute;left:44px;width:14px;height:1px;background:rgba(224,242,254,.85);z-index:2;}.tl.h{width:8px;opacity:.6;}
.cl{position:absolute;left:40px;right:0;border-top:2px dashed var(--c);z-index:3;}
.cl span{position:absolute;left:102px;top:-17px;font:700 12px 'IBM Plex Sans',sans-serif;color:var(--c);white-space:nowrap;}
.lvl{position:absolute;left:48px;width:78px;text-align:center;transform:translateY(50%);z-index:4;background:rgba(4,20,31,.92);border:1px solid #38BDF8;border-radius:8px;font:700 15px 'IBM Plex Mono',monospace;padding:2px 0;color:#EDF2FA;}
@keyframes wv{from{background-position-x:0}to{background-position-x:20px}}
</style>
"""


# ═══ 5. CALLBACKS E LOGS ═════════════════════════════════════════════════════
def log_river(state, rid, stage, detail):
    rs = state["rivers"][rid]
    rs["audit"].insert(
        0,
        dict(
            ts=datetime.now().strftime("%H:%M:%S"),
            alert=rs["alert_id"] or "—",
            stage=stage,
            detail=detail,
        ),
    )


def sync_simulation_to_river(state, rid, source="Simulação", persist=True):
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    old_scn = rs["scn"]

    resultado_pipeline = run_pipeline_via_orquestrador(state, rid)
    saida_mon = resultado_pipeline["monitoramento"]

    new_scn = classify_scenario(
        river,
        rs["sim_level"],
        rs["sim_rate"],
        rs["sim_receding"],
        wokwi_estado=saida_mon.get("estado_ponto"),
    )

    if new_scn != old_scn:
        rs["scn"] = new_scn
        rs["authorized"] = False
        rs["held"] = False
        rs["show_routes"] = False
        rs["show_rescue"] = False
        rs["rescue_ok"] = None

        if new_scn == "Normal":
            rs["alert_id"] = None
            run_pipeline_via_orquestrador(state, rid)
            log_river(
                state,
                rid,
                "Monitorado",
                f"[{source}] {river['name']} em {m(rs['sim_level'])} m (Wokwi: {saida_mon.get('diagnostico_sensor', 'OK')}). "
                "Nenhuma minuta de alerta gerada.",
            )
        else:
            state["alert_seq"] += 1
            rs["alert_id"] = f"ALR-{state['alert_seq']:04d}"
            resultado_pipeline = run_pipeline_via_orquestrador(state, rid)
            a2 = resultado_pipeline["previsao"]
            base = f"Nível {m(rs['sim_level'])} m ({'+' if rs['sim_rate'] > 0 else ''}{m(rs['sim_rate'], 1)} cm/min) • prob. {a2['prob']}%"
            extra = f" • Wokwi: {saida_mon.get('diagnostico_sensor')}" if rs["sim_fail"] else ""

            log_river(
                state,
                rid,
                "Gerado",
                f"[{source}] Minuta de alerta ({new_scn}) gerada para {river['name']}. {base}{extra}. "
                "Disparo automático BLOQUEADO: aguardando revisão e assinatura humana da Defesa Civil.",
            )
    else:
        run_pipeline_via_orquestrador(state, rid)

    if persist:
        save_state(state)


# ═══ 6. COMPONENTES VISUAIS COMPARTILHADOS ═══════════════════════════════════
def ruler_html(river, level):
    rmax = river["ruler_max"]
    cotas = river["cotas"]
    pct = max(0, min(100, level / rmax * 100))
    ticks = ""
    for i in range(int(rmax) + 1):
        ticks += f"<div class='tk' style='bottom:{i / rmax * 100}%'>{i} m</div><div class='tl' style='bottom:{i / rmax * 100}%'></div>"
        if i + 0.5 <= rmax:
            ticks += f"<div class='tl h' style='bottom:{(i + .5) / rmax * 100}%'></div>"
    cotas_html = "".join(
        f"<div class='cl' style='bottom:{v / rmax * 100}%;--c:{COTA_COLOR[k]}'><span>Cota de {k} • {m(v)} m</span></div>"
        for k, v in cotas.items()
    )
    return (
        f"<div class='rw'><div class='ruler'><div class='water' style='height:{pct}%'></div></div>"
        f"{ticks}{cotas_html}<div class='lvl' style='bottom:{pct}%'>{m(level)} m</div></div>"
    )


def build_chart(river, state, height=320):
    a1, a2, hist = agent1(river, state), agent2(river, state), history(river, state)
    cotas = river["cotas"]
    fx = list(range(7))
    up, lo = [a1["level"]] + a2["upper"], [a1["level"]] + a2["lower"]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=fx + fx[::-1],
            y=up + lo[::-1],
            fill="toself",
            fillcolor="rgba(45,212,191,0.17)",
            line=dict(width=0),
            hoverinfo="skip",
            name="Incerteza",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=hist["h"],
            y=hist["nivel"],
            mode="lines",
            name="Nível medido",
            line=dict(color="#2DD4BF", width=3, shape="spline", smoothing=0.6),
            fill="tozeroy",
            fillcolor="rgba(34,167,201,0.28)",
            hovertemplate="%{y:.2f} m<extra>medido</extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fx,
            y=[a1["level"]] + a2["mid"],
            mode="lines+markers",
            name="Previsão",
            line=dict(color="#E0F2FE", width=2.5, dash="dash"),
            marker=dict(size=7),
            hovertemplate="%{y:.2f} m<extra>previsto</extra>",
        )
    )
    for k, v in cotas.items():
        fig.add_hline(
            y=v,
            line=dict(
                color=COTA_COLOR[k],
                width=2.5 if k == "Transbordamento" else 1.2,
                dash="solid" if k == "Transbordamento" else "dot",
            ),
            annotation_text=f"Cota de {k.lower()} {m(v)} m",
            annotation_position="top left",
            annotation_font=dict(color=COTA_COLOR[k], size=11),
        )
    fig.add_vline(x=0, line=dict(color="rgba(148,163,184,.55)", width=1, dash="dot"))
    ymax = max(max(up), max(hist["nivel"]), cotas["Transbordamento"] + 0.4) + 0.4
    fig.update_layout(
        height=height,
        margin=dict(l=40, r=8, t=8, b=30),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="IBM Plex Sans, sans-serif", color="#BFE3EE", size=13),
        hovermode="x unified",
        legend=dict(orientation="h", y=-0.2, x=0, font=dict(size=12)),
        xaxis=dict(
            tickvals=[-6, -4, -2, 0, 1, 2, 3, 4, 5, 6],
            ticktext=["-6h", "-4h", "-2h", "agora", "+1h", "+2h", "+3h", "+4h", "+5h", "+6h"],
            gridcolor="rgba(45,212,191,.08)",
            zeroline=False,
        ),
        yaxis=dict(range=[0, ymax], title="m", gridcolor="rgba(45,212,191,.08)", zeroline=False),
    )
    return fig