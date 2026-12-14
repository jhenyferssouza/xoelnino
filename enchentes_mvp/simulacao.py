# -*- coding: utf-8 -*-
"""
Xô El Niño — Motor Multiagente e Tela de Simulação (Apresentação)
Executar: streamlit run simulacao.py --server.port 8501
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
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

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
from orquestrador import OrquestradorHidrologico, carregar_comm_agent, salvar_comm_agent

# ═══ 0. CONSTANTES E RIOS DA CIDADE ══════════════════════════════════════════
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

RIVERS = [
    dict(
        id="quilombo",
        name="Ribeirão Quilombo",
        station="Estação Ponte Norte",
        cotas={"Atenção": 2.50, "Alerta": 3.50, "Transbordamento": 4.50},
        ruler_max=6.5,
        level_scale=1.0,
        default_scn="Alerta",
        sensor_fail_name="Sensor Ponte Norte",
        areas=[
            dict(rua="Rua das Paineiras", bairro="Jd. Margarida", pop=340, crit=["EMEF Prof. Alda Nogueira"], vuln=0),
            dict(rua="Av. Beira-Rio", bairro="Vila Ponte Nova", pop=520, crit=[], vuln=14),
            dict(rua="Rua dos Ipês", bairro="Jd. Margarida", pop=210, crit=["UBS Jd. Margarida"], vuln=0),
            dict(rua="Travessa do Lavapés", bairro="Vila Ponte Nova", pop=180, crit=[], vuln=0),
            dict(rua="Rua Tupinambás", bairro="Parque Várzea", pop=410, crit=[], vuln=9),
            dict(rua="Rua Capitão Mor", bairro="Parque Várzea", pop=260, crit=[], vuln=0),
            dict(rua="Av. Industrial", bairro="Distrito Sul", pop=150, crit=[], vuln=3),
        ],
        shelters={
            "A": dict(nome="Ginásio Municipal Jardim Esperança", end="Av. Esperança, 500", alt=11.2),
            "B": dict(nome="EMEF Prof. Carlos Drummond", end="Rua Rio Branco, 120", alt=9.0),
        },
        route=["Rua das Paineiras", "Rua Tupinambás (subida)", "Av. Esperança"],
        avoid="Av. Beira-Rio (trecho baixo), Rua dos Ipês e Travessa do Lavapés (alagáveis)",
        t_walk=8,
        t_car=4,
    ),
    dict(
        id="atibaia",
        name="Rio Atibaia",
        station="Estação Sousas • Ponte Férrea",
        cotas={"Atenção": 3.00, "Alerta": 4.20, "Transbordamento": 5.40},
        ruler_max=7.5,
        level_scale=1.20,
        default_scn="Atenção",
        sensor_fail_name="Sensor Ponte Férrea",
        areas=[
            dict(rua="Rua Maneco Rosa", bairro="Sousas", pop=410, crit=["Centro de Saúde Sousas"], vuln=11),
            dict(rua="Av. Isabelita Vieira", bairro="Joaquim Egídio", pop=290, crit=[], vuln=7),
            dict(rua="Rua 13 de Maio", bairro="Sousas", pop=360, crit=["EE Thomaz Alves"], vuln=0),
            dict(rua="Estrada das Cabras (trecho baixo)", bairro="Joaquim Egídio", pop=190, crit=[], vuln=4),
            dict(rua="Rua dos Expedicionários", bairro="Vila Santana", pop=240, crit=[], vuln=0),
        ],
        shelters={
            "A": dict(nome="Ginásio Poliesportivo de Sousas", end="Rua Monsenhor Dr. Emílio José Salim, 110", alt=14.5),
            "B": dict(nome="EE Prof. Normélio Pereira", end="Av. Antônio Carlos Couto de Barros, 840", alt=12.1),
        },
        route=["Rua Maneco Rosa", "Av. Antônio Carlos Couto de Barros (subida)", "Rua Monsenhor Dr. Emílio José Salim"],
        avoid="Margem da Ponte Férrea, Rua 13 de Maio (trecho baixo) e Estrada das Cabras",
        t_walk=10,
        t_car=5,
    ),
    dict(
        id="anhumas",
        name="Ribeirão Anhumas",
        station="Estação Parque Prado • Av. Norte-Sul",
        cotas={"Atenção": 2.00, "Alerta": 2.80, "Transbordamento": 3.60},
        ruler_max=5.5,
        level_scale=0.80,
        default_scn="Normal",
        sensor_fail_name="Sensor Av. Norte-Sul",
        areas=[
            dict(rua="Av. José de Souza Campos (Norte-Sul)", bairro="Cambuí / Taquaral", pop=620, crit=[], vuln=12),
            dict(rua="Rua Dr. Sampaio Peixoto", bairro="Cambuí", pop=310, crit=["Pronto Atendimento Centro"], vuln=0),
            dict(rua="Av. Princesa d'Oeste (trecho baixo)", bairro="Jardim Proença", pop=480, crit=["EMEF Padre Melico"], vuln=15),
            dict(rua="Rua Vital Brasil", bairro="Taquaral", pop=270, crit=[], vuln=6),
            dict(rua="Av. Orosimbo Maia", bairro="Vila Itapura", pop=390, crit=[], vuln=0),
        ],
        shelters={
            "A": dict(nome="Ginásio do Taquaral (Portão 7)", end="Av. Dr. Heitor Penteado, 1671", alt=9.8),
            "B": dict(nome="Centro de Vivência Bosque", end="Rua Coronel Quirino, 910", alt=8.4),
        },
        route=["Av. Princesa d'Oeste", "Rua Coronel Quirino (subida)", "Av. Dr. Heitor Penteado"],
        avoid="Av. Norte-Sul (canal), Av. Orosimbo Maia e baixada da Princesa d'Oeste",
        t_walk=9,
        t_car=4,
    ),
]
RIVERS_BY_ID = {r["id"]: r for r in RIVERS}


def m(v, d=2):
    return f"{v:.{d}f}".replace(".", ",")


def H(html):
    return "".join(line.strip() for line in html.strip().splitlines())


def md(html):
    st.markdown(H(html), unsafe_allow_html=True)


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
    rs["pipeline_cache"] = resultado
    return resultado


def classify_scenario(river, level, rate, receding=False, wokwi_estado=None):
    cotas = river["cotas"]
    if receding and rate <= 0 and level < cotas["Atenção"]:
        return ENCERRADO
    if wokwi_estado and wokwi_estado in _ESTADO_WOKWI_TO_SCN:
        return _ESTADO_WOKWI_TO_SCN[wokwi_estado]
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
    st.session_state["_synced_ver"] = state["version"]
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
    st.session_state["_synced_ver"] = state["version"]


def sync_session_widgets(state):
    if st.session_state.get("_synced_ver") != state["version"]:
        for r in RIVERS:
            rid = r["id"]
            rs = state["rivers"][rid]
            st.session_state[f"sim_lvl_{rid}"] = float(rs["sim_level"])
            st.session_state[f"sim_rate_{rid}"] = float(rs["sim_rate"])
            st.session_state[f"sim_fail_{rid}"] = bool(rs["sim_fail"])
            st.session_state[f"sim_rec_{rid}"] = bool(rs["sim_receding"])
            st.session_state.setdefault(f"rev_ok_{rid}", False)
        st.session_state["_synced_ver"] = state["version"]


def reset_demo():
    for k in list(st.session_state.keys()):
        if k.startswith(("rev_ok_", "rf_", "sim_", "_synced_ver", "edit_msg_open_", "draft_", "vtr_sel_")):
            st.session_state.pop(k, None)
    state = create_initial_state()
    sync_session_widgets(state)


# ═══ 2. INTERFACES DOS AGENTES (CONSUMINDO O ORQUESTRADOR) ═══════════════════
def _get_river_sim(river, state=None):
    state = state or load_state()
    rs = state["rivers"][river["id"]]
    return rs["scn"], rs["sim_level"], rs["sim_rate"], rs["sim_fail"], rs["sim_receding"]


def _ensure_pipeline(river, state=None):
    state = state or load_state()
    rs = state["rivers"][river["id"]]
    cache = rs.get("pipeline_cache")
    if not cache or "previsao" not in cache:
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
    """Amortece o crescimento vertical quando a lâmina supera a cota de transbordamento
    (espraiamento na planície de inundação), formando um platô realista."""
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
            # Já transbordou: 80% do volume espraia lateralmente, subida vertical cai para ~20% e desacelera com o tempo
            fator_planicie = 0.22 / (1.0 + 0.25 * idx)
            novo_m = prev_adj + delta * fator_planicie
        elif prev_adj < c_tra and m_val > c_tra and delta > 0:
            # Cruzou a cota de transbordamento nesta hora: sobe livre até a calha cheia, depois amortece
            parte_calha = c_tra - prev_adj
            parte_varzea = m_val - c_tra
            fator_planicie = 0.22 / (1.0 + 0.25 * idx)
            novo_m = c_tra + parte_varzea * fator_planicie
        else:
            novo_m = prev_adj + delta

        # Preserva e alarga levemente a banda de incerteza quando está em planície de inundação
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


def agent3(river, state=None):
    cache = _ensure_pipeline(river, state)
    risco = cache["risco"]
    return dict(
        areas=risco.get("areas", []),
        pop_total=risco.get("pop_total", 0),
        critical=risco.get("critical", []),
        vuln_total=risco.get("vuln_total", 0),
    )


def agent4(river, state=None):
    cache = _ensure_pipeline(river, state)
    risco = cache["risco"]
    return dict(
        main=risco["main"],
        alt=risco["alt"],
        route=risco["route"],
        avoid=risco["avoid"],
        t_walk=risco["t_walk"],
        t_car=risco["t_car"],
    )


def maps_route_url(a4, city="Campinas, SP"):
    wp = "|".join(f"{p.split('(')[0].strip()}, {city}" for p in a4["route"][1:-1])
    return (
        "https://www.google.com/maps/dir/?api=1"
        f"&origin={quote(a4['route'][0] + ', ' + city)}&destination={quote(a4['main']['end'] + ', ' + city)}"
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

    draft = dict(
        kind=draft_kind,
        header=f"DEFESA CIVIL • {rname.upper()} • {scn.upper()}",
        color=SCN_COLOR[scn],
        title=titles[draft_kind],
        why=c_input.alert_justification,
        steps=steps,
        dest=dest,
        tone=draft_kind,
        authorized=authorized,
        audio_text=texto_gerado,
        audio_ssml=preview_payload.get("audio_ssml", ""),
        icons=preview_payload.get("icons", []),
    )

    # Trava absoluta: somente se authorized == True existe citizen alert ativo
    has_citizen_alert = scn != "Normal" and bool(authorized)
    needs_auth = scn != "Normal" and not bool(authorized)
    return dict(draft=draft, citizen=draft if has_citizen_alert else None, needs_auth=needs_auth)


# ═══ 3. ÁUDIO OFFLINE ════════════════════════════════════════════════════════
@st.cache_data(show_spinner=False)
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


# ═══ 4. CSS COMPARTILHADO ════════════════════════════════════════════════════
def _topo():
    paths = "".join(
        f"<path d='M-20 {60 + k * 44} C 90 {10 + k * 44}, 170 {120 + k * 44}, 290 {60 + k * 44} "
        f"S 480 {10 + k * 44}, 620 {70 + k * 44}'/>"
        for k in range(14)
    )
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' width='600' height='640' viewBox='0 0 600 640'>"
        "<g fill='none' stroke='#2DD4BF' stroke-opacity='0.07' stroke-width='1.2'>" + paths + "</g></svg>"
    )
    return "data:image/svg+xml;utf8," + quote(svg)


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,800&family=Figtree:wght@400;500;600;700&family=JetBrains+Mono:wght@400;700&display=swap');
:root{--card:#0C2F44;--bd:rgba(45,212,191,.28);--cy:#2DD4BF;--cy2:#22A7C9;--tx:#EAF7FA;--mut:#9CC4D4;}
html{font-size:17px;}
.stApp{background-image:url("__TOPO__"),radial-gradient(900px 420px at 80% -8%,rgba(45,212,191,.16),transparent 65%),linear-gradient(180deg,#04141F 0%,#08283A 70%,#0B3550 100%);background-attachment:fixed;font-family:'Figtree',system-ui,sans-serif;}
header[data-testid="stHeader"],footer,#MainMenu,[data-testid="stToolbar"],[data-testid="stDecoration"]{display:none!important;}
.block-container{padding:1.4rem 2.4rem 4rem!important;max-width:1320px!important;}
:where(.stApp) :where(p,li,label,span,div){color:var(--tx);line-height:1.55;}
.mono{font-family:'JetBrains Mono',monospace;}
div[data-baseweb="select"]>div{background:#0C2F44!important;border:1px solid rgba(45,212,191,.4)!important;color:var(--tx)!important;min-height:50px;font-size:16px!important;border-radius:14px!important;}
div[data-baseweb="select"] *{color:var(--tx)!important;}
div[data-baseweb="popover"] ul,div[data-baseweb="popover"] li{background:#0C2F44!important;color:var(--tx)!important;}
div[data-baseweb="popover"] li:hover{background:#12506F!important;}
input,textarea{background:#0C2F44!important;color:var(--tx)!important;font-size:16px!important;}
div[role="radiogroup"] label{background:rgba(12,47,68,.8);border:1px solid var(--bd);border-radius:999px;padding:9px 18px;font-size:15px;}
.stButton>button,.stFormSubmitButton>button{width:100%;min-height:50px;background:linear-gradient(180deg,#0F3A52,#0A2A3D);color:var(--tx);border:1px solid rgba(45,212,191,.5);border-radius:14px;font-weight:700;font-size:16px;padding:.8rem 1rem;}
.stButton>button:hover,.stFormSubmitButton>button:hover{border-color:var(--cy);color:#fff;box-shadow:0 0 0 3px rgba(45,212,191,.18);}
.stButton>button[kind="primary"],.stFormSubmitButton>button[kind="primary"]{background:linear-gradient(180deg,#10B981,#047857);border-color:#6EE7B7;color:#fff;font-size:17px;}
.stButton>button:disabled{opacity:.4;}
.stCheckbox label p{font-size:16px;}
button[data-baseweb="tab"]{padding:14px 22px;height:auto;}
button[data-baseweb="tab"] p{color:var(--mut);font-weight:700;font-size:16.5px;}
button[data-baseweb="tab"][aria-selected="true"] p{color:var(--cy);}
div[data-baseweb="tab-highlight"]{background:var(--cy)!important;height:3px!important;}
div[data-baseweb="tab-border"]{background:rgba(45,212,191,.18)!important;}
div[data-baseweb="tab-list"]{gap:8px;overflow-x:auto;}
audio{width:100%;height:46px;border-radius:30px;}
.hx-brand{font:800 34px 'Bricolage Grotesque',sans-serif;letter-spacing:-.5px;}
.hx-brand::after{content:"";display:block;height:14px;margin-top:8px;background:radial-gradient(circle at 10px 14px,transparent 9px,var(--cy) 10px,var(--cy) 11.5px,transparent 12.5px) repeat-x;background-size:20px 14px;opacity:.7;}
.hx-sub{color:var(--mut);font-size:15px;margin:2px 0 14px;}
.sim-hero{background:linear-gradient(135deg,#0F3A52,#08283A 75%);border:1px solid var(--bd);border-radius:22px;padding:22px 26px;margin-bottom:20px;}
.sim-hero h3{margin:0 0 6px;font:800 24px 'Bricolage Grotesque',sans-serif;letter-spacing:-.3px;}
.sim-card{background:var(--card);border:1px solid var(--bd);border-top:5px solid var(--c);border-radius:20px;padding:20px 22px;margin-bottom:12px;}
.sim-lvl{font:800 34px 'Bricolage Grotesque',sans-serif;line-height:1.1;margin:10px 0 4px;}
.sim-lvl small{font-size:15px;color:var(--mut);font-weight:600;}
.sim-bar-wrap{position:relative;height:22px;background:rgba(4,20,31,.75);border:1px solid rgba(45,212,191,.28);border-radius:999px;margin:18px 0 8px;overflow:visible;}
.sim-bar-fill{height:100%;border-radius:999px;background:linear-gradient(90deg,#22A7C9,var(--c));transition:width .25s ease;}
.sim-mark{position:absolute;top:-5px;bottom:-5px;width:2px;background:var(--mc);z-index:2;}
.sim-mark span{position:absolute;top:-18px;transform:translateX(-50%);font:700 10.5px 'JetBrains Mono',monospace;color:var(--mc);white-space:nowrap;}
.sim-cotas{display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap;font:600 12.5px 'JetBrains Mono',monospace;color:var(--mut);margin-top:6px;}
[class*="st-key-dc_"]{width:100%;max-width:100%;gap:1.25rem;}
.dc-divider{border:0;border-top:1px solid rgba(45,212,191,.22);margin:14px 0 6px;}
.dc-row{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;}
.dc-s{color:var(--mut);font-size:14.5px;margin-top:4px;}
.badge{display:inline-block;border-radius:999px;padding:7px 18px;font-weight:800;font-size:14.5px;color:#fff;background:var(--c);white-space:nowrap;}
.badge.pulse{animation:pulse 1.4s infinite;}
.chip{display:inline-block;border-radius:10px;padding:4px 11px;font-size:13px;font-weight:700;margin:6px 6px 0 0;background:rgba(45,212,191,.14);border:1px solid rgba(45,212,191,.3);}
.chip.red{background:rgba(239,68,68,.18);border-color:rgba(239,68,68,.55);color:#FECACA;}
.chip.amb{background:rgba(245,158,11,.16);border-color:rgba(245,158,11,.5);color:#FDE68A;}
.gauge{display:flex;flex-direction:column;gap:18px;background:rgba(12,47,68,.8);border:1px solid var(--bd);border-radius:22px;padding:24px;}
.rw{position:relative;height:360px;width:100%;max-width:340px;}
.rw .ruler{position:absolute;left:44px;top:0;bottom:0;width:86px;border:2px solid rgba(186,230,253,.55);border-radius:8px;background:rgba(2,10,22,.65);overflow:hidden;}
.water{position:absolute;left:0;right:0;bottom:0;background:linear-gradient(180deg,#2DD4BF 0%,#22A7C9 35%,#075985 100%);transition:height .8s;}
.water::before{content:"";position:absolute;left:0;right:0;top:-10px;height:12px;background:radial-gradient(circle at 10px 12px,#2DD4BF 8px,transparent 9px) repeat-x;background-size:20px 12px;animation:wv 2.6s linear infinite;}
.tk{position:absolute;left:0;width:38px;text-align:right;font:600 12.5px 'Figtree',sans-serif;color:var(--mut);transform:translateY(50%);}
.tl{position:absolute;left:44px;width:14px;height:1px;background:rgba(224,242,254,.85);z-index:2;}.tl.h{width:8px;opacity:.6;}
.cl{position:absolute;left:40px;right:0;border-top:2px dashed var(--c);z-index:3;}
.cl span{position:absolute;left:102px;top:-17px;font:700 12px 'Figtree',sans-serif;color:var(--c);white-space:nowrap;}
.lvl{position:absolute;left:48px;width:78px;text-align:center;transform:translateY(50%);z-index:4;background:rgba(4,20,31,.92);border:1px solid var(--cy);border-radius:8px;font:700 15px 'JetBrains Mono',monospace;padding:2px 0;}
.tiles{display:flex;flex-direction:column;gap:12px;}
.tile{background:rgba(4,20,31,.55);border:1px solid rgba(45,212,191,.18);border-radius:16px;padding:16px 18px;}
.tile .k{font-size:14px;color:var(--mut);}
.tile .v{font:800 30px 'Bricolage Grotesque',sans-serif;line-height:1.2;}
.tile .v small{font-size:14px;color:var(--mut);font-weight:600;}
.pbar{height:8px;border-radius:5px;background:rgba(148,163,184,.25);margin-top:8px;overflow:hidden;}.pbar i{display:block;height:100%;background:var(--c);}
.sens{border-radius:14px;padding:14px 18px;font-size:14.5px;line-height:1.45;border:1px solid;}
.sens.ok{background:rgba(16,185,129,.12);border-color:rgba(16,185,129,.45);}.sens.bad{background:rgba(245,158,11,.14);border-color:rgba(245,158,11,.55);}
.banner{border-radius:16px;padding:16px 20px;font-weight:700;font-size:15.5px;border:1px solid var(--c);background:rgba(4,20,31,.7);}
.banner.pulse{animation:pulse 1.4s infinite;}
.card{background:var(--card);border:1px solid var(--bd);border-radius:20px;padding:24px 28px;margin-bottom:16px;}
.card h4{margin:0 0 12px;font:800 20px 'Bricolage Grotesque',sans-serif;}
.shelter-box{background:rgba(4,20,31,.45);border:1px solid rgba(45,212,191,.18);border-radius:16px;padding:18px;margin-bottom:12px;}.shelter-box:last-child{margin-bottom:0;}
.fx{display:flex;gap:12px;align-items:flex-start;font-size:15px;padding:10px 0;border-bottom:1px solid rgba(45,212,191,.1);}.fx:last-child{border-bottom:0;}
.fx-dot{flex:0 0 8px;height:8px;border-radius:50%;background:var(--cy);margin-top:8px;}
.trow,.qrow{display:flex;gap:14px;padding:14px 0;border-bottom:1px solid rgba(45,212,191,.12);}.trow:last-child,.qrow:last-child{border-bottom:0;}
.eta{flex:0 0 96px;text-align:center;border-radius:12px;padding:9px 4px;background:rgba(4,20,31,.6);border:1px solid var(--c);}
.eta b{display:block;font:800 18px 'Bricolage Grotesque',sans-serif;color:var(--c);}.eta small{font-size:11.5px;color:var(--mut);}
.tmain b{font-size:16.5px;}.tmain span.s{display:block;font-size:14px;color:var(--mut);}
.qn{flex:0 0 36px;height:36px;border-radius:50%;background:var(--c);display:flex;align-items:center;justify-content:center;font:800 16px 'JetBrains Mono',monospace;color:#fff;}
.log{position:relative;padding-left:16px;border-left:2px solid rgba(45,212,191,.25);margin-left:6px;}
.le{position:relative;padding:0 0 16px 8px;font-size:14px;}
.le::before{content:"";position:absolute;left:-14px;top:4px;width:10px;height:10px;border-radius:50%;background:var(--c);box-shadow:0 0 0 3px rgba(4,20,31,.9);}
.le .t{font:600 12px 'JetBrains Mono',monospace;color:var(--mut);}
.map-btn{display:flex;align-items:center;justify-content:center;width:100%;margin-top:14px;padding:13px 16px;border-radius:14px;background:rgba(34,167,201,.22);border:1px solid rgba(45,212,191,.55);color:#E0F2FE!important;font-weight:700;font-size:15px;text-decoration:none!important;}
.map-btn:hover{background:rgba(34,167,201,.38);border-color:var(--cy);}
.msg-hero{position:relative;overflow:hidden;border-radius:24px;padding:30px 34px 32px;background:linear-gradient(180deg,rgba(15,58,82,.95),rgba(8,40,58,.95));border:1px solid var(--bd);border-top:6px solid var(--c);margin-bottom:18px;}
.msg-top{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:16px;}
.msg-kind{font-weight:700;font-size:14.5px;letter-spacing:.3px;color:var(--mut);}
.msg-title{font:800 32px 'Bricolage Grotesque',sans-serif;line-height:1.18;letter-spacing:-.5px;margin-bottom:12px;}
.msg-why{font-size:18.5px;line-height:1.55;max-width:85ch;margin-bottom:22px;color:#DDF1F5;}
.msg-steps{display:flex;flex-direction:column;gap:10px;margin-bottom:22px;}
.msg-step{display:flex;gap:14px;align-items:center;padding:14px 18px;border-radius:14px;background:rgba(4,20,31,.55);border:1px solid rgba(45,212,191,.2);}
.msg-step .num{flex:0 0 32px;height:32px;border-radius:10px;display:flex;align-items:center;justify-content:center;font:700 13px 'JetBrains Mono',monospace;background:rgba(45,212,191,.16);color:var(--cy);}
.msg-step .tx{font-size:16.5px;font-weight:600;line-height:1.4;}
.msg-meta{display:flex;gap:12px;flex-wrap:wrap;}
.msg-meta span{font-size:14.5px;font-weight:600;padding:8px 14px;border-radius:12px;background:rgba(4,20,31,.6);border:1px solid rgba(45,212,191,.25);}
@keyframes pulse{0%{box-shadow:0 0 0 0 rgba(239,68,68,.65)}70%{box-shadow:0 0 0 13px rgba(239,68,68,0)}100%{box-shadow:0 0 0 0 rgba(239,68,68,0)}}
@keyframes wv{from{background-position-x:0}to{background-position-x:20px}}
</style>
""".replace("__TOPO__", _topo())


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
        # Garantia absoluta: mudança de cenário nunca sai autorizada
        rs["authorized"] = False
        rs["held"] = False
        rs["show_routes"] = False
        rs["show_rescue"] = False
        rs["rescue_ok"] = None
        st.session_state[f"rev_ok_{rid}"] = False

        if new_scn == "Normal":
            rs["alert_id"] = None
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

    if persist:
        save_state(state)


def apply_preset_to_sim(rid, scn, source="Simulação"):
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    lvl, rate, fail, rec = preset_values(river, scn)
    rs["sim_level"] = lvl
    rs["sim_rate"] = rate
    rs["sim_fail"] = fail
    rs["sim_receding"] = rec
    st.session_state[f"sim_lvl_{rid}"] = float(lvl)
    st.session_state[f"sim_rate_{rid}"] = float(rate)
    st.session_state[f"sim_fail_{rid}"] = bool(fail)
    st.session_state[f"sim_rec_{rid}"] = bool(rec)
    sync_simulation_to_river(state, rid, source=source, persist=True)


def on_sim_control_change(rid):
    state = load_state()
    rs = state["rivers"][rid]
    rs["sim_level"] = round(float(st.session_state[f"sim_lvl_{rid}"]), 2)
    rs["sim_rate"] = round(float(st.session_state[f"sim_rate_{rid}"]), 1)
    rs["sim_fail"] = bool(st.session_state[f"sim_fail_{rid}"])
    rs["sim_receding"] = bool(st.session_state[f"sim_rec_{rid}"])
    sync_simulation_to_river(state, rid, source="Painel de Simulação", persist=True)


def river_tab_label(river, state):
    rs = state["rivers"][river["id"]]
    scn = rs["scn"]
    lvl_txt = f"{m(rs['sim_level'])} m"
    if scn == "Normal":
        return f"{river['name']} ({lvl_txt}) • Normal"
    if rs["authorized"]:
        return f"{river['name']} ({lvl_txt}) • {STATE_LABEL[scn]} (Ativo)"
    return f"{river['name']} ({lvl_txt}) • {STATE_LABEL[scn]} (Bloqueado)"


def render_topbar(subtitle, state):
    h1, h2, h3 = st.columns([2.2, 0.4, 0.4], gap="small")
    with h1:
        md(f"<div class='hx-brand'>Xô El Niño</div><div class='hx-sub'>{subtitle}</div>")
    with h2:
        st.button("Atualizar", key="btn_refresh")
    with h3:
        st.button("Reiniciar", key="btn_reset", on_click=reset_demo)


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


def build_chart(river, state, height=340):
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
        font=dict(family="Figtree, sans-serif", color="#BFE3EE", size=13),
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


def show_plot(fig, key):
    cfg = {"displayModeBar": False}
    try:
        st.plotly_chart(fig, use_container_width=True, config=cfg, key=key)
    except TypeError:
        st.plotly_chart(fig, width="stretch", config=cfg, key=key)


def steps_html(steps):
    if not steps:
        return "<div class='stx'>Nenhuma ação necessária agora.</div>"
    return "".join(
        f"<div class='step'><div class='snum'>{idx}</div><div class='stx'>{tx}</div></div>"
        for idx, tx in enumerate(steps, 1)
    )


def msg_hero_html(msg, status, status_color, audience):
    steps = "".join(
        f"<div class='msg-step'><div class='num'>{idx:02d}</div><div class='tx'>{tx}</div></div>"
        for idx, tx in enumerate(msg["steps"], 1)
    )
    steps = f"<div class='msg-steps'>{steps}</div>" if steps else ""
    return (
        f"<div class='msg-hero' style='--c:{msg['color']}'><div class='msg-top'><span class='msg-kind'>{msg['header']}</span>"
        f"<span class='badge' style='--c:{status_color}'>{status}</span></div>"
        f"<div class='msg-title'>{msg['title']}</div><div class='msg-why'>{msg['why']}</div>{steps}"
        f"<div class='msg-meta'><span>Abrigo: {msg['dest']}</span><span>Alcance estimado: ≈ {audience} pessoas</span>"
        f"<span>Áudio offline disponível</span></div></div>"
    )


# ═══ 7. TELA DE SIMULAÇÃO ═══════════════════════════════════════════════════
def sim_bar_html(river, level, col):
    rmax = river["ruler_max"]
    cotas = river["cotas"]
    fill_pct = max(0.0, min(100.0, level / rmax * 100.0))
    marks = ""
    short = {"Atenção": "At.", "Alerta": "Al.", "Transbordamento": "Tr."}
    for k, v in cotas.items():
        pos = max(2.0, min(98.0, v / rmax * 100.0))
        marks += (
            f"<div class='sim-mark' style='left:{pos:.1f}%;--mc:{COTA_COLOR[k]}'>"
            f"<span>{short[k]} {m(v, 1)}m</span></div>"
        )
    return (
        f"<div class='sim-bar-wrap' style='--c:{col}'>"
        f"<div class='sim-bar-fill' style='width:{fill_pct:.1f}%'></div>{marks}</div>"
    )


def render_simulation(state):
    md(
        "<div class='sim-hero'>"
        "<h3>Simulação Hidrológica — Painel de Apresentação</h3>"
        "<div class='dc-s'>Altere o nível dos rios e a velocidade de subida para acionar o pipeline multiagente. "
        "<b>Disparos automáticos estão bloqueados por política operacional:</b> toda minuta fica retida aguardando autorização humana na Defesa Civil.</div>"
        "</div>"
    )

    cols = st.columns(len(RIVERS), gap="large")
    for col_box, river in zip(cols, RIVERS):
        rid = river["id"]
        rs = state["rivers"][rid]
        scn = rs["scn"]
        col = SCN_COLOR[scn]
        a1 = agent1(river, state)
        a2 = agent2(river, state)
        cotas = river["cotas"]

        if scn == "Normal":
            auth_chip = "<span class='chip'>Sem alerta ativo</span>"
        elif rs["authorized"]:
            auth_chip = "<span class='chip' style='border-color:#10B981;color:#A7F3D0'>Autorizado pela Defesa Civil</span>"
        else:
            auth_chip = "<span class='chip amb'>Bloqueado • Aguardando Defesa Civil</span>"

        rate = a1["rate"]
        arrow = "▲" if rate > 0 else ("▼" if rate < 0 else "■")
        rate_str = f"{'+' if rate > 0 else ('−' if rate < 0 else '')}{m(abs(rate), 1)} cm/min"
        pulse = " pulse" if scn == "Emergência" else ""

        with col_box:
            md(
                f"<div class='sim-card' style='--c:{col}'>"
                f"<div class='dc-row'><div><b style='font-size:19px'>{river['name']}</b>"
                f"<div class='dc-s'>{river['station']}</div></div>"
                f"<span class='badge{pulse}' style='--c:{col}'>{STATE_LABEL[scn]}</span></div>"
                f"<div class='sim-lvl'>{m(a1['level'])} <small>m • {arrow} {rate_str}</small></div>"
                f"<div class='dc-s'>Prob. transbordo: <b>{a2['prob']}%</b> • {a2['ttc']}</div>"
                f"{sim_bar_html(river, a1['level'], col)}"
                f"<div class='sim-cotas'>"
                f"<span style='color:#F59E0B'>Atenção: {m(cotas['Atenção'])} m</span>"
                f"<span style='color:#F97316'>Alerta: {m(cotas['Alerta'])} m</span>"
                f"<span style='color:#EF4444'>Transbordo: {m(cotas['Transbordamento'])} m</span>"
                f"</div><div style='margin-top:8px'>{auth_chip}</div></div>"
            )

            st.slider(
                f"Nível do {river['name']} (m)",
                min_value=0.0,
                max_value=float(river["ruler_max"]),
                step=0.05,
                format="%.2f m",
                key=f"sim_lvl_{rid}",
                on_change=on_sim_control_change,
                args=(rid,),
            )

            st.slider(
                f"Taxa de variação ({river['name']})",
                min_value=-2.0,
                max_value=3.0,
                step=0.1,
                format="%+.1f cm/min",
                key=f"sim_rate_{rid}",
                on_change=on_sim_control_change,
                args=(rid,),
            )

            st.checkbox(
                f"Falha no {river['sensor_fail_name']}",
                key=f"sim_fail_{rid}",
                on_change=on_sim_control_change,
                args=(rid,),
            )
            st.checkbox(
                "Modo pós-inundação (recuo abaixo da cota de atenção)",
                key=f"sim_rec_{rid}",
                on_change=on_sim_control_change,
                args=(rid,),
            )

            st.caption("Presets para este rio:")
            b_row1 = st.columns(3, gap="small")
            with b_row1[0]:
                st.button("Normal", key=f"pre_norm_{rid}", on_click=apply_preset_to_sim, args=(rid, "Normal"))
            with b_row1[1]:
                st.button("Atenção", key=f"pre_att_{rid}", on_click=apply_preset_to_sim, args=(rid, "Atenção"))
            with b_row1[2]:
                st.button("Alerta", key=f"pre_ale_{rid}", on_click=apply_preset_to_sim, args=(rid, "Alerta"))

            b_row2 = st.columns(2, gap="small")
            with b_row2[0]:
                st.button("Emergência", key=f"pre_emg_{rid}", on_click=apply_preset_to_sim, args=(rid, "Emergência"))
            with b_row2[1]:
                st.button("Encerrado", key=f"pre_enc_{rid}", on_click=apply_preset_to_sim, args=(rid, ENCERRADO))


def main():
    st.set_page_config(
        page_title="Xô El Niño • Simulação",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    state = load_state()
    sync_session_widgets(state)
    md(CSS)
    render_topbar("Painel de Simulação Hidrológica • Disparos automáticos desativados (aprovação humana obrigatória)", state)
    render_simulation(state)


if __name__ == "__main__":
    main()