# -*- coding: utf-8 -*-
"""
Defesa Civil — Centro de Operações e Alerta Hidrológico (COAH)
Executar: streamlit run defesa_civil.py --server.port 8502
(requer ui_moderno.py na mesma pasta)
"""
from datetime import datetime
import streamlit as st

from ui_moderno import (
    MODERN_CSS,
    render_authorize_controls,
    render_empty_state,
    render_status_strip,
)
from simulacao import (
    ENCERRADO,
    FREQ_LIMIT,
    RESCUE_STATUS_ORDER,
    RIVERS,
    RIVERS_BY_ID,
    SCN_COLOR,
    SEED_VISIBLE,
    VIATURAS_DISPONIVEIS,
    CSS,
    agent1,
    agent2,
    agent3,
    agent4,
    agent5,
    build_chart,
    build_consolidated_input,
    get_comm_agent,
    load_state,
    log_river,
    m,
    maps_route_url,
    md,
    msg_hero_html,
    q_label,
    q_score,
    river_tab_label,
    ruler_html,
    salvar_comm_agent,
    save_state,
    show_plot,
    sync_session_widgets,
)

OFFICIAL_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');

.stApp {
    --bg: #090E17;
    --bar: #0C1320;
    --surface: #101827;
    --surface-2: #152033;
    --surface-hover: #1A273E;
    --line: #223047;
    --line-soft: #182336;
    --text: #EDF2FA;
    --muted: #94A3B8;
    --faint: #64748B;
    --accent: #2563EB;
    --accent-2: #38BDF8;
    --water: #0EA5E9;
    --ok: #10B981;
    --warn: #EAB308;
    --alert: #F97316;
    --crit: #EF4444;
    background: var(--bg) !important;
    color: var(--text);
}

.stApp, .stApp p, .stApp label, .stApp button, .stApp input, .stApp textarea,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp [data-testid="stMarkdownContainer"] {
    font-family: 'IBM Plex Sans', 'Segoe UI', system-ui, -apple-system, Roboto, sans-serif;
}

#MainMenu, footer, header[data-testid="stHeader"], [data-testid="stToolbar"], .stDeployButton {
    display: none !important;
    visibility: hidden !important;
}

.block-container, [data-testid="stMainBlockContainer"] {
    padding: 0 !important;
    max-width: 100% !important;
}
[data-testid="stAppViewContainer"] > section > div:first-child {
    padding-top: 0 !important;
}

@keyframes rainFall {
    0% { transform: translateY(-4px); opacity: 0; }
    40% { opacity: 0.85; }
    100% { transform: translateY(5px); opacity: 0; }
}

@keyframes waterDrift {
    0% { transform: translateX(0); }
    100% { transform: translateX(-50%); }
}

@keyframes telemetryPulse {
    0%, 100% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.35); }
    50% { box-shadow: 0 0 0 5px rgba(16, 185, 129, 0); }
}

.rain-drop-1 { animation: rainFall 1.9s ease-in infinite 0s; }
.rain-drop-2 { animation: rainFall 1.9s ease-in infinite 0.55s; }
.rain-drop-3 { animation: rainFall 1.9s ease-in infinite 1.1s; }

[class*="st-key-top_nav_bar"] {
    width: 100% !important;
    background: var(--bar) !important;
    border-bottom: 1px solid var(--line);
    border-radius: 0 !important;
    padding: 12px 1rem !important;
    margin-bottom: 0 !important;
    position: relative;
    z-index: 999;
}

@media (min-width: 900px) {
    [class*="st-key-top_nav_bar"] {
        padding: 14px 2.5rem !important;
        position: sticky;
        top: 0;
    }
}

[class*="st-key-top_nav_bar"] [data-testid="stHorizontalBlock"] {
    align-items: center !important;
    gap: 10px !important;
}

.nav-brand {
    display: flex;
    flex-direction: column;
    justify-content: center;
    padding: 2px 0;
}
.nav-title {
    font-size: 15px;
    font-weight: 700;
    letter-spacing: -0.01em;
    color: var(--text);
    line-height: 1.2;
}
.nav-sub {
    font-size: 12px;
    color: var(--muted);
    line-height: 1.35;
    margin-top: 2px;
}

.nav-dot {
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--ok);
    animation: telemetryPulse 2.8s ease-in-out infinite;
    flex-shrink: 0;
}

[class*="st-key-top_nav_bar"] button {
    min-height: 42px !important;
    padding: 8px 14px !important;
    border-radius: 8px !important;
    font-size: 13px !important;
    font-weight: 500 !important;
    white-space: nowrap !important;
}
[class*="st-key-top_nav_bar"] button[kind="secondary"] {
    background: transparent !important;
    border: 1px solid transparent !important;
    color: var(--muted) !important;
}
[class*="st-key-top_nav_bar"] button[kind="secondary"]:hover {
    background: var(--surface-2) !important;
    border-color: var(--line-soft) !important;
    color: var(--text) !important;
}
[class*="st-key-top_nav_bar"] button[kind="primary"] {
    background: var(--surface-2) !important;
    border: 1px solid var(--line) !important;
    box-shadow: inset 0 -2px 0 var(--accent-2) !important;
    color: var(--text) !important;
    font-weight: 600 !important;
}

[class*="st-key-main_workspace"] {
    max-width: 1380px !important;
    margin: 0 auto !important;
    padding: 0 1rem 2.5rem 1rem !important;
    min-height: calc(100vh - 160px) !important;
}

@media (min-width: 900px) {
    [class*="st-key-main_workspace"] {
        padding: 0 2.5rem 3.5rem 2.5rem !important;
    }
}

.page-head {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    padding: 24px 0 18px 0;
}

@media (min-width: 900px) {
    .page-head {
        flex-direction: row;
        align-items: flex-end;
        gap: 24px;
        padding: 34px 0 22px 0;
    }
}

.page-head h1 {
    margin: 0;
    padding: 0;
    font-size: 22px;
    font-weight: 600;
    letter-spacing: -0.02em;
    line-height: 1.25;
    color: var(--text);
}

@media (min-width: 900px) {
    .page-head h1 { font-size: 26px; }
}

.page-head p {
    margin: 6px 0 0 0;
    font-size: 14px;
    line-height: 1.55;
    color: var(--muted);
    max-width: 64ch;
}

.page-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 12px 16px;
    font-size: 12.5px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
}

.live-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 12px;
    border-radius: 999px;
    background: var(--surface);
    border: 1px solid var(--line);
    color: var(--text);
    font-weight: 500;
}

[class*="st-key-section_tabs_bar"] {
    border-bottom: 1px solid var(--line);
    margin-bottom: 20px;
    padding-bottom: 0;
}
[class*="st-key-section_tabs_bar"] button {
    min-height: 42px !important;
    padding: 10px 14px !important;
    border-radius: 0 !important;
    font-size: 13.5px !important;
    font-weight: 500 !important;
    white-space: nowrap !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}
[class*="st-key-section_tabs_bar"] button[kind="secondary"] { color: var(--muted) !important; }
[class*="st-key-section_tabs_bar"] button[kind="secondary"]:hover { color: var(--text) !important; }
[class*="st-key-section_tabs_bar"] button[kind="primary"] {
    color: var(--text) !important;
    font-weight: 600 !important;
    box-shadow: inset 0 -2px 0 var(--accent-2) !important;
}

.stApp .card {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 12px;
    box-shadow: none;
    padding: 20px;
    margin-bottom: 20px;
    color: var(--text);
    position: relative;
    overflow: hidden;
}

@media (min-width: 900px) {
    .stApp .card {
        padding: 24px 26px;
        margin-bottom: 24px;
    }
}

.stApp .card h4 {
    margin: 0 0 18px 0;
    padding: 0 0 12px 0;
    border-bottom: 1px solid var(--line-soft);
    font-size: 14.5px;
    font-weight: 600;
    letter-spacing: -0.01em;
    color: var(--text);
}

.stApp .dc-s {
    color: var(--muted);
    font-size: 13.5px;
    line-height: 1.6;
}

.stApp .mono {
    font-family: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.02em;
}

.stApp .tile {
    background: var(--surface-2);
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 15px 16px;
}
.stApp .tile .k { font-size: 12px; font-weight: 500; color: var(--muted); margin-bottom: 4px; }
.stApp .tile .v {
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    font-size: 25px;
    font-weight: 600;
    color: var(--text);
    line-height: 1.2;
}
.stApp .tile .v small { font-family: 'IBM Plex Sans', sans-serif; font-size: 12.5px; color: var(--muted); }

.stApp .pbar { height: 6px; margin-top: 10px; border-radius: 999px; background: var(--line); overflow: hidden; }
.stApp .pbar i { display: block; height: 100%; border-radius: 999px; background: var(--c, var(--accent-2)); }

.water-horizon { margin: 18px -26px -24px -26px; height: 22px; overflow: hidden; pointer-events: none; opacity: 0.75; }
.water-horizon svg { display: block; width: 200%; height: 22px; animation: waterDrift 14s linear infinite; }

.stApp .sens {
    margin-top: 16px;
    padding: 12px 16px;
    border-radius: 8px;
    border: 1px solid var(--line);
    border-left: 3px solid var(--ok);
    background: var(--surface-2);
    font-size: 13px;
    line-height: 1.55;
    color: var(--text);
}
.stApp .sens.bad { border-left-color: var(--warn); }

.stApp .fx { display: flex; gap: 12px; align-items: flex-start; margin-top: 8px; font-size: 13.5px; color: var(--text); line-height: 1.55; }
.stApp .fx-dot { width: 6px; height: 6px; margin-top: 8px; border-radius: 50%; background: var(--accent-2); flex-shrink: 0; }

.stApp .chip {
    display: inline-flex;
    align-items: center;
    margin: 8px 8px 0 0;
    padding: 4px 10px;
    border-radius: 6px;
    border: 1px solid var(--line);
    background: var(--surface-2);
    color: var(--text);
    font-size: 12px;
    font-weight: 500;
}
.stApp .chip.red { color: #FCA5A5; background: rgba(239, 68, 68, 0.12); border-color: rgba(239, 68, 68, 0.38); }
.stApp .chip.amb { color: #FDE047; background: rgba(234, 179, 8, 0.12); border-color: rgba(234, 179, 8, 0.38); }
.stApp .chip.blu { color: #7DD3FC; background: rgba(56, 189, 248, 0.12); border-color: rgba(56, 189, 248, 0.38); }
.stApp .chip.grn { color: #6EE7B7; background: rgba(16, 185, 129, 0.12); border-color: rgba(16, 185, 129, 0.38); }

.stApp .trow, .stApp .qrow {
    display: flex;
    flex-direction: column;
    gap: 10px;
    align-items: flex-start;
    padding: 16px 8px;
    border-bottom: 1px solid var(--line-soft);
    border-radius: 6px;
}

@media (min-width: 720px) {
    .stApp .trow, .stApp .qrow {
        flex-direction: row;
        gap: 18px;
        padding: 18px 10px;
    }
}

.stApp .trow:last-child, .stApp .qrow:last-child { border-bottom: none; padding-bottom: 4px; }

.stApp .eta { min-width: 126px; padding-left: 12px; border-left: 3px solid var(--c); }
.stApp .eta b { display: block; font-family: 'IBM Plex Mono', ui-monospace, monospace; font-size: 18px; font-weight: 600; color: var(--c); }
.stApp .eta small { display: block; font-size: 11.5px; color: var(--muted); margin-top: 2px; }
.stApp .tmain b { font-size: 14.5px; font-weight: 600; color: var(--text); }
.stApp .tmain .s { display: block; margin-top: 4px; font-size: 13px; line-height: 1.5; color: var(--muted); }

.stApp .qn {
    width: 32px;
    height: 32px;
    border-radius: 50%;
    border: 2px solid var(--c);
    background: transparent;
    color: var(--c);
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    font-weight: 600;
    font-size: 13.5px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

.rescue-card {
    background: var(--surface-2);
    border: 1px solid var(--line);
    border-left: 4px solid var(--rc, #F59E0B);
    border-radius: 10px;
    padding: 16px 18px;
    margin-bottom: 10px;
}
.rescue-card.done { opacity: 0.72; }

.kpi-strip {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 18px;
}
.kpi-box {
    background: var(--surface-2);
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 12px 16px;
}
.kpi-box .kl { font-size: 12px; color: var(--muted); }
.kpi-box .kv { font: 600 22px 'IBM Plex Mono', monospace; margin-top: 2px; }

.stApp .shelter-box {
    background: var(--surface-2);
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 16px 18px;
    margin-bottom: 12px;
}

.stApp .map-btn {
    display: inline-flex;
    align-items: center;
    margin-top: 16px;
    padding: 10px 18px;
    border-radius: 8px;
    background: var(--accent);
    border: 1px solid #3B82F6;
    color: #FFFFFF !important;
    font-size: 13.5px;
    font-weight: 600;
    text-decoration: none !important;
}

.stApp .banner {
    padding: 14px 18px;
    border-radius: 10px;
    border: 1px solid var(--line);
    border-left: 3px solid var(--c, var(--ok));
    background: var(--surface-2);
    color: var(--text);
    font-size: 13.5px;
    line-height: 1.55;
}

.stApp .log { max-height: 460px; overflow-y: auto; padding-right: 8px; }
.stApp .le { margin: 0 0 12px 0; padding: 10px 0 10px 16px; border-left: 3px solid var(--c); font-size: 13.5px; color: var(--text); line-height: 1.55; }
.stApp .le .t { font-family: 'IBM Plex Mono', ui-monospace, monospace; font-size: 12px; color: var(--muted); margin-bottom: 2px; }

.stApp button[kind="secondary"], .stApp button[kind="primary"] {
    border-radius: 8px;
    font-size: 13.5px;
    font-weight: 600;
    min-height: 42px;
}
[class*="st-key-dc_"] button[kind="secondary"] { background: var(--surface-2); border: 1px solid var(--line); color: var(--text); }
[class*="st-key-dc_"] button[kind="secondary"]:hover { background: var(--surface-hover); border-color: var(--accent-2); color: #FFFFFF; }
[class*="st-key-dc_"] button[kind="primary"] { background: var(--accent); border: 1px solid #3B82F6; color: #FFFFFF; }
[class*="st-key-dc_"] button[kind="primary"]:hover { background: #1D4ED8; }
.stApp button:disabled { opacity: 0.42; }

div[data-baseweb="select"] > div {
    background: var(--bar) !important;
    border: 1px solid var(--line) !important;
    border-radius: 8px !important;
    min-height: 42px !important;
    font-size: 13.5px !important;
}

.stApp .stTextInput input, .stApp .stTextArea textarea {
    background: var(--bar);
    border: 1px solid var(--line);
    border-radius: 8px;
    color: var(--text);
    padding: 10px 12px;
}
.stApp .stTextInput label, .stApp .stTextArea label, .stApp .stCheckbox label { color: var(--text); font-size: 13.5px; }

[class*="st-key-notif_banner_"] button {
    width: 100% !important;
    min-height: 54px !important;
    padding: 14px 20px !important;
    border-radius: 10px !important;
    text-align: left !important;
    justify-content: flex-start !important;
    font-size: 14px !important;
    font-weight: 500 !important;
    line-height: 1.5 !important;
    margin: 4px 0 22px 0 !important;
}
[class*="st-key-notif_banner_"] button p { width: 100% !important; margin: 0 !important; text-align: left !important; }
[class*="st-key-notif_banner_crit_"] button { background: rgba(239, 68, 68, 0.10) !important; border: 1px solid rgba(239, 68, 68, 0.42) !important; border-left: 4px solid var(--crit) !important; color: #FEE2E2 !important; }
[class*="st-key-notif_banner_warn_"] button { background: rgba(234, 179, 8, 0.10) !important; border: 1px solid rgba(234, 179, 8, 0.42) !important; border-left: 4px solid var(--warn) !important; color: #FEF9C3 !important; }
[class*="st-key-notif_banner_held_"] button { background: rgba(249, 115, 22, 0.10) !important; border: 1px solid rgba(249, 115, 22, 0.42) !important; border-left: 4px solid var(--alert) !important; color: #FFEDD5 !important; }
[class*="st-key-notif_banner_ok_"] button { background: rgba(16, 185, 129, 0.10) !important; border: 1px solid rgba(16, 185, 129, 0.42) !important; border-left: 4px solid var(--ok) !important; color: #D1FAE5 !important; }
[class*="st-key-notif_banner_norm_"] button { background: var(--surface) !important; border: 1px solid var(--line) !important; border-left: 4px solid var(--accent-2) !important; color: var(--text) !important; }

.review-header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding: 18px 22px;
    margin: 12px 0 20px 0;
    border-radius: 12px;
    background: var(--surface);
    border: 1px solid var(--line);
}
.review-header .rh-title { font-size: 17px; font-weight: 600; color: var(--text); }
.review-header .rh-sub { font-size: 13px; color: var(--muted); margin-top: 3px; }

.gov-pill {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 6px 13px;
    border-radius: 999px;
    font-size: 12.5px;
    font-weight: 500;
    background: var(--surface-2);
    border: 1px solid var(--line);
    color: var(--text);
}

[class*="st-key-msg_editor_box_"] {
    background: var(--surface);
    border: 1px solid var(--line);
    border-left: 3px solid var(--accent-2);
    border-radius: 12px;
    padding: 20px 22px;
    margin: 14px 0 20px 0;
}
.edited-badge {
    display: inline-flex;
    align-items: center;
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    background: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.38);
    color: #7DD3FC;
}

.gov-footer {
    width: 100%;
    margin-top: 36px;
    padding: 20px 1rem;
    background: var(--bar);
    border-top: 1px solid var(--line);
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: space-between;
    gap: 14px;
    font-size: 12px;
    color: var(--muted);
}

@media (min-width: 900px) {
    .gov-footer {
        flex-direction: row;
        align-items: center;
        padding: 22px 2.5rem;
    }
}

.gov-footer-left { display: flex; flex-direction: column; gap: 4px; }
.gov-footer-title { font-weight: 600; color: var(--text); font-size: 12.5px; }
.gov-footer-right { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; color: var(--muted); }
.gov-footer-badge { display: inline-flex; align-items: center; gap: 8px; padding: 5px 11px; border-radius: 6px; background: var(--surface-2); border: 1px solid var(--line); color: var(--text); font-weight: 500; }
</style>
"""

SECTION_META = {
    "monitoramento": (
        "Monitoramento hidrológico",
        "Nível dos rios, taxa de variação e previsão para as próximas 6 horas.",
    ),
    "aprovar": (
        "Aprovação de alertas",
        "Revise, edite e autorize as mensagens antes do envio à população (nenhum alerta é disparado automaticamente).",
    ),
    "impacto": (
        "Impacto territorial",
        "População exposta e tempo estimado de chegada da água por rua e bairro.",
    ),
    "abrigos": (
        "Abrigos e despacho de socorro",
        "Abrigos seguros, rota recomendada, atribuição de viaturas e controle de status dos resgates.",
    ),
    "auditoria": (
        "Auditoria e frequência",
        "Registro das decisões do plantão, despachos realizados e controle do volume de alertas enviados.",
    ),
}

FIELD_LABELS = {
    "title": "Título do alerta",
    "titulo": "Título do alerta",
    "headline": "Título do alerta",
    "subtitle": "Subtítulo",
    "subtitulo": "Subtítulo",
    "body": "Corpo da mensagem",
    "text": "Texto da mensagem",
    "texto": "Texto da mensagem",
    "msg": "Mensagem ao cidadão",
    "message": "Mensagem ao cidadão",
    "mensagem": "Mensagem ao cidadão",
    "why": "Justificativa hidrológica",
    "action": "Orientação / Ação recomendada",
    "acao": "Orientação / Ação recomendada",
    "orientacao": "Orientação / Ação recomendada",
    "instruction": "Instrução ao cidadão",
    "footer": "Rodapé / Canal",
    "rodape": "Rodapé / Canal",
}


def eta_color(eta):
    return "#EF4444" if eta < 30 else ("#F97316" if eta < 90 else "#EAB308")


def fmt_eta(eta):
    return f"{eta} min" if eta < 120 else f"{eta // 60} h {eta % 60:02d}"


def select_river(rid):
    st.session_state["active_river_id"] = rid


def navigate_to(section_key):
    st.session_state["active_section"] = section_key


def get_effective_draft(rs, scn, base_draft):
    custom_map = rs.get("custom_drafts", {})
    saved = custom_map.get(scn)
    if not saved:
        return base_draft, False
    if isinstance(base_draft, dict) and isinstance(saved, dict):
        merged = dict(base_draft)
        merged.update(saved)
        return merged, True
    if isinstance(base_draft, str) and isinstance(saved, str):
        return saved, True
    return base_draft, False


def toggle_edit_msg(rid):
    key = f"edit_msg_open_{rid}"
    st.session_state[key] = not st.session_state.get(key, False)


def save_edited_draft(rid, scn, base_draft):
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    rs.setdefault("custom_drafts", {})

    if isinstance(base_draft, dict):
        edited = {}
        for k, v in base_draft.items():
            if isinstance(v, str):
                wkey = f"draft_field_{rid}_{scn}_{k}"
                if wkey in st.session_state:
                    edited[k] = st.session_state[wkey]
        rs["custom_drafts"][scn] = edited
    else:
        wkey = f"draft_text_{rid}_{scn}"
        if wkey in st.session_state:
            rs["custom_drafts"][scn] = st.session_state[wkey]

    st.session_state[f"rev_ok_{rid}"] = False
    st.session_state[f"edit_msg_open_{rid}"] = False
    log_river(
        state,
        rid,
        "Gerado",
        f"Operador da Defesa Civil editou o texto da minuta ({scn}) do {river['name']} antes do envio.",
    )
    save_state(state)
    st.toast("Texto da minuta salvo. Marque a revisão novamente.", icon="✏️")


def reset_edited_draft(rid, scn, base_draft):
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    custom_map = rs.get("custom_drafts", {})
    if scn in custom_map:
        del custom_map[scn]

    if isinstance(base_draft, dict):
        for k, v in base_draft.items():
            if isinstance(v, str):
                wkey = f"draft_field_{rid}_{scn}_{k}"
                if wkey in st.session_state:
                    del st.session_state[wkey]
    else:
        wkey = f"draft_text_{rid}_{scn}"
        if wkey in st.session_state:
            del st.session_state[wkey]

    st.session_state[f"rev_ok_{rid}"] = False
    log_river(
        state,
        rid,
        "Gerado",
        f"Operador restaurou o texto padrão da minuta ({scn}) do {river['name']}.",
    )
    save_state(state)
    st.toast("Texto original restaurado.", icon="↩️")


# ═══ AÇÕES DE DESPACHO NA FILA DE SOCORRO ════════════════════════════════════
def dispatch_rescue_unit(rid, rescue_id):
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    selected_vtr = st.session_state.get(f"vtr_sel_{rid}_{rescue_id}", VIATURAS_DISPONIVEIS[0])
    agora = datetime.now().strftime("%H:%M")

    for item in rs.get("queue", []):
        if item["id"] == rescue_id:
            item["status"] = "Viatura Despachada"
            item["viatura"] = selected_vtr
            item["despachado_em"] = agora
            log_river(
                state,
                rid,
                "Despachado",
                f"Chamado {rescue_id} ({item['local']}) atribuído a {selected_vtr} às {agora} ({river['name']}).",
            )
            st.toast(f"{rescue_id}: viatura despachada", icon="🚒")
            break
    save_state(state)


def complete_rescue_call(rid, rescue_id):
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    agora = datetime.now().strftime("%H:%M")

    for item in rs.get("queue", []):
        if item["id"] == rescue_id:
            item["status"] = "Resgate Concluído"
            item["concluido_em"] = agora
            vtr_txt = item.get("viatura") or "Equipe em campo"
            log_river(
                state,
                rid,
                "Concluído",
                f"Resgate {rescue_id} ({item['local']}) concluído por {vtr_txt} às {agora} ({river['name']}).",
            )
            st.toast(f"{rescue_id}: resgate concluído", icon="✅")
            break
    save_state(state)


def reopen_rescue_call(rid, rescue_id):
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]

    for item in rs.get("queue", []):
        if item["id"] == rescue_id:
            item["status"] = "Pendente"
            item["viatura"] = None
            item["despachado_em"] = None
            item["concluido_em"] = None
            log_river(
                state,
                rid,
                "Retido",
                f"Chamado {rescue_id} ({item['local']}) reaberto na fila de prioridade ({river['name']}).",
            )
            st.toast(f"{rescue_id}: chamado reaberto", icon="↩️")
            break
    save_state(state)


def render_top_navbar(state):
    active_rid = st.session_state.get("active_river_id", RIVERS[0]["id"])

    with st.container(key="top_nav_bar"):
        cols = st.columns([1.3, 1.5, 1.45, 1.4], gap="small")
        with cols[0]:
            md(
                "<div class='nav-brand'>"
                "<div class='nav-title'>Defesa Civil</div>"
                "<div class='nav-sub'>Centro de Operações e Alerta Hidrológico</div>"
                "</div>"
            )
        for idx, river in enumerate(RIVERS, start=1):
            with cols[idx]:
                st.button(
                    river_tab_label(river, state),
                    key=f"nav_river_btn_{river['id']}",
                    type="primary" if active_rid == river["id"] else "secondary",
                    use_container_width=True,
                    on_click=select_river,
                    args=(river["id"],),
                )


def render_page_header():
    active = st.session_state.get("active_section", "monitoramento")
    title, subtitle = SECTION_META.get(active, SECTION_META["monitoramento"])
    now_str = datetime.now().strftime("%d/%m/%Y, %H:%M")

    rain_svg = (
        "<svg width='16' height='16' viewBox='0 0 16 16' fill='none' aria-hidden='true'>"
        "<line class='rain-drop-1' x1='4' y1='3' x2='3' y2='9' stroke='#38BDF8' stroke-width='1.5' stroke-linecap='round'/>"
        "<line class='rain-drop-2' x1='8.5' y1='4' x2='7.5' y2='10' stroke='#38BDF8' stroke-width='1.5' stroke-linecap='round'/>"
        "<line class='rain-drop-3' x1='13' y1='3' x2='12' y2='9' stroke='#38BDF8' stroke-width='1.5' stroke-linecap='round'/>"
        "</svg>"
    )

    md(
        "<div class='page-head'>"
        f"<div><h1>{title}</h1><p>{subtitle}</p></div>"
        "<div class='page-meta'>"
        f"<span class='live-pill'><span class='nav-dot'></span>{rain_svg}Envio automático bloqueado • Telemetria ativa</span>"
        f"<span>Atualizado em {now_str}</span>"
        "</div></div>"
    )


def render_section_tabs(river, rs):
    active_section = st.session_state.get("active_section", "monitoramento")
    has_pending = rs["scn"] != "Normal" and not rs["authorized"]
    approve_label = "Aprovar mensagem (1)" if has_pending else "Aprovar mensagem"

    pendentes_socorro = sum(
        1
        for r in rs.get("queue", [])
        if (not r.get("seed") or rs["scn"] in SEED_VISIBLE) and r.get("status", "Pendente") == "Pendente"
    )
    socorro_label = f"Abrigos e socorro ({pendentes_socorro})" if pendentes_socorro > 0 else "Abrigos e socorro"

    nav_items = [
        ("monitoramento", "Monitoramento"),
        ("aprovar", approve_label),
        ("impacto", "Impacto territorial"),
        ("abrigos", socorro_label),
        ("auditoria", "Auditoria e frequência"),
    ]

    with st.container(key="section_tabs_bar"):
        cols = st.columns([1.05, 1.25, 1.25, 1.35, 1.35, 1.3], gap="small")
        for idx, (sec_key, sec_label) in enumerate(nav_items):
            with cols[idx]:
                st.button(
                    sec_label,
                    key=f"sec_tab_{river['id']}_{sec_key}",
                    type="primary" if active_section == sec_key else "secondary",
                    use_container_width=True,
                    on_click=navigate_to,
                    args=(sec_key,),
                )


def render_official_footer():
    now_str = datetime.now().strftime("%d/%m/%Y • %H:%M")
    md(
        "<footer class='gov-footer'>"
        "<div class='gov-footer-left'>"
        "<div class='gov-footer-title'>Coordenadoria Municipal de Proteção e Defesa Civil • Centro de Operações e Alerta Hidrológico (COAH)</div>"
        "<div>Sistema Integrado de Monitoramento Telemétrico, Previsão Hidrológica e Gestão de Riscos • Protocolo S2iD</div>"
        "</div>"
        "<div class='gov-footer-right'>"
        "<span class='gov-footer-badge'>Emergência Defesa Civil: 199</span>"
        "<span class='gov-footer-badge'><span class='nav-dot'></span>Human-in-the-Loop ativo</span>"
        f"<span>Atualizado em {now_str}</span>"
        "</div>"
        "</footer>"
    )


def do_authorize(rid):
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    scn = rs["scn"]
    rs["authorized"] = True
    rs["held"] = False
    st.session_state[f"rev_ok_{rid}"] = False
    st.session_state[f"edit_msg_open_{rid}"] = False
    state["sent_count"] += 1
    canal = "Cell Broadcast (Defesa Civil Alerta)" if scn == "Emergência" else "Notificação Push Oficial"
    custom = rs.get("custom_drafts", {}).get(scn, {})
    was_edited = bool(custom)
    suffix = " (texto personalizado pelo operador)" if was_edited else ""
    log_river(
        state,
        rid,
        "Autorizado",
        f"Operador da Defesa Civil revisou e autorizou o alerta ({scn}) do {river['name']}{suffix}.",
    )
    log_river(
        state,
        rid,
        "Enviado",
        f"Alerta ({scn}) disparado via {canal} aos moradores da bacia do {river['name']}.",
    )

    # Disparo oficial no CommunicationAlertAgent SOMENTE após aprovação humana
    comm = get_comm_agent(state)
    c_input = build_consolidated_input(river, scn, state)
    if custom.get("why"):
        c_input.alert_justification = custom["why"]

    records = comm.process_event(c_input)
    for rec in records:
        if rec.status == "PENDING_HUMAN_REVIEW":
            edited_full = custom.get("why") if custom else None
            comm.approve_emergency_alert(rec.alert_id, reviewer_id="OPERADOR_COAH", edited_text=edited_full)

    salvar_comm_agent(comm, state["comm_agent"])
    save_state(state)


def do_hold(rid):
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    rs["held"] = True
    st.session_state[f"rev_ok_{rid}"] = False
    log_river(
        state,
        rid,
        "Retido",
        f"Operador optou por manter a minuta ({rs['scn']}) do {river['name']} retida (não enviada ao cidadão).",
    )
    save_state(state)
    st.toast("Minuta retida. Nada foi enviado à população.", icon="⏸️")


def do_revoke(rid):
    state = load_state()
    river = RIVERS_BY_ID[rid]
    rs = state["rivers"][rid]
    rs["authorized"] = False
    rs["show_routes"] = False
    rs["show_rescue"] = False
    st.session_state[f"rev_ok_{rid}"] = False
    log_river(
        state,
        rid,
        "Revogado",
        f"Operador suspendeu o alerta ativo ({rs['scn']}) do {river['name']} na tela do cidadão.",
    )
    save_state(state)


def render_notification_banner(river, rs, a3):
    rid = river["id"]
    scn = rs["scn"]
    aud = f"{a3['pop_total']:,}".replace(",", ".") if a3["pop_total"] else "0"
    edited_tag = " [Texto editado]" if rs.get("custom_drafts", {}).get(scn) else ""

    if scn == "Normal":
        tone = "norm"
        label = (
            f"**Monitoramento • {river['name']}**{edited_tag} — Situação normal, sem minuta pendente. "
            f"Abrir revisão"
        )
    elif rs["authorized"]:
        tone = "ok"
        label = (
            f"**Alerta de {scn} ativo • {river['name']}**{edited_tag} — Autorizado e enviado a ≈ {aud} pessoas. "
            f"Revisar ou revogar"
        )
    elif rs["held"]:
        tone = "held"
        label = (
            f"**Minuta de {scn} retida • {river['name']}**{edited_tag} — Retida pelo plantonista, não enviada. "
            f"Editar e liberar"
        )
    else:
        tone = "crit" if scn in ("Alerta", "Emergência") else "warn"
        label = (
            f"**Aviso de {scn} • {river['name']}**{edited_tag} — Minuta bloqueada aguardando autorização humana (≈ {aud} pessoas na área). "
            f"Revisar e autorizar"
        )

    st.button(
        label,
        key=f"notif_banner_{tone}_{rid}",
        on_click=navigate_to,
        args=("aprovar",),
    )


def render_review_page(river, state, a1, a2, a3, a4, a5):
    rid = river["id"]
    rs = state["rivers"][rid]
    scn = rs["scn"]
    base_draft = a5["draft"]
    pv, is_edited = get_effective_draft(rs, scn, base_draft)
    edit_open = st.session_state.get(f"edit_msg_open_{rid}", False)

    preview_pv = pv
    if edit_open:
        if isinstance(pv, dict):
            preview_pv = dict(pv)
            for k, v in pv.items():
                if isinstance(v, str):
                    wkey = f"draft_field_{rid}_{scn}_{k}"
                    if wkey in st.session_state:
                        preview_pv[k] = st.session_state[wkey]
        else:
            wkey = f"draft_text_{rid}_{scn}"
            if wkey in st.session_state:
                preview_pv = st.session_state[wkey]

    st.button(
        "Voltar ao monitoramento",
        key=f"btn_back_{rid}",
        on_click=navigate_to,
        args=("monitoramento",),
    )

    edited_pill = "<span class='edited-badge'>Texto editado pelo operador</span>" if is_edited else ""
    md(
        "<div class='review-header'>"
        f"<div><div class='rh-title'>Revisão, Edição e Aprovação Oficial — {river['name']}</div>"
        "<div class='rh-sub'>Disparo automático desativado: nenhum alerta sai sem validação explícita do plantonista</div></div>"
        f"<div style='display:flex;gap:10px;align-items:center;flex-wrap:wrap'>{edited_pill}"
        f"<span class='gov-pill'>Cenário: <b>{scn}</b></span></div>"
        "</div>"
    )

    if scn == "Normal":
        status, stc = "Sem alerta necessário", "#10B981"
    elif rs["authorized"]:
        status, stc = "Autorizado e Enviado", "#10B981"
    elif rs["held"]:
        status, stc = "Retido pelo operador", "#F97316"
    else:
        status, stc = "Bloqueado • Aguardando autorização", "#EAB308"

    aud = f"{a3['pop_total']:,}".replace(",", ".") if a3["pop_total"] else "0"
    md(msg_hero_html(preview_pv, status, stc, aud))

    col_ed1, col_ed2, _ = st.columns([1.15, 1.15, 2.2], gap="small")
    with col_ed1:
        st.button(
            "Fechar editor" if edit_open else "Editar mensagem",
            key=f"btn_toggle_edit_{rid}",
            use_container_width=True,
            disabled=rs["authorized"],
            on_click=toggle_edit_msg,
            args=(rid,),
        )
    with col_ed2:
        if is_edited and not rs["authorized"]:
            st.button(
                "Restaurar texto original",
                key=f"btn_reset_edit_{rid}",
                use_container_width=True,
                on_click=reset_edited_draft,
                args=(rid, scn, base_draft),
            )

    if rs["authorized"]:
        md(
            "<div class='dc-s' style='margin-bottom:14px'>Para editar o texto de um alerta já transmitido, revogue o disparo ativo primeiro.</div>"
        )

    if edit_open and not rs["authorized"]:
        with st.container(key=f"msg_editor_box_{rid}"):
            md(
                "<div style='font-weight:700;font-size:15px;color:#EDF2FA;margin-bottom:4px'>"
                "Edição da Minuta Oficial (pré-visualização atualizada acima)</div>"
                "<div class='dc-s' style='margin-bottom:14px'>"
                "Ajuste o texto conforme a situação operacional em campo. Após salvar, marque novamente a caixa de revisão.</div>"
            )

            if isinstance(pv, dict):
                for k, v in pv.items():
                    if not isinstance(v, str):
                        continue
                    label = FIELD_LABELS.get(k.lower(), k.replace("_", " ").capitalize())
                    wkey = f"draft_field_{rid}_{scn}_{k}"
                    if len(v) <= 95 and "\n" not in v:
                        st.text_input(label, value=v, key=wkey)
                    else:
                        st.text_area(label, value=v, height=115, key=wkey)
            else:
                st.text_area(
                    "Texto completo da notificação",
                    value=str(pv),
                    height=150,
                    key=f"draft_text_{rid}_{scn}",
                )

            c_save, c_cancel, _ = st.columns([1.1, 1, 2.4], gap="small")
            with c_save:
                st.button(
                    "Salvar alterações",
                    key=f"btn_save_edit_{rid}",
                    type="primary",
                    use_container_width=True,
                    on_click=save_edited_draft,
                    args=(rid, scn, base_draft),
                )
            with c_cancel:
                st.button(
                    "Cancelar",
                    key=f"btn_cancel_edit_{rid}",
                    use_container_width=True,
                    on_click=toggle_edit_msg,
                    args=(rid,),
                )

    md(
        f"<div class='card'><h4>Resumo técnico para validação</h4>"
        f"<div class='dc-s'><b>Nível atual:</b> {m(a1['level'])} m • "
        f"<b>Probabilidade de transbordo:</b> {a2['prob']}% • "
        f"<b>Tempo até cota crítica:</b> {a2['ttc']} • "
        f"<b>População exposta:</b> ≈ {aud} pessoas • "
        f"<b>Abrigo principal:</b> {a4['main']['nome']}</div></div>"
    )

    can_auth = scn != "Normal" and not rs["authorized"]
    md(
        "<div class='card'><h4>Autorização obrigatória da Defesa Civil</h4>"
        "<div class='dc-s'>Nenhum alerta (Atenção, Alerta, Emergência ou Encerramento) é disparado automaticamente. "
        "O envio aos dispositivos na área de risco depende da validação explícita do plantonista abaixo.</div></div>"
    )

    st.checkbox(
        "Revisei justificativa hidrológica, texto da mensagem, área afetada, abrigo e rota segura",
        key=f"rev_ok_{rid}",
        disabled=not can_auth,
    )

    # Autorização em duas etapas (confirmação + toast), vinda do ui_moderno
    render_authorize_controls(
        river, rs, scn, aud, can_auth, do_authorize, do_hold, do_revoke, ENCERRADO
    )

    if rs["authorized"] and scn != "Normal":
        md(
            f"<div class='banner' style='--c:#10B981;margin-top:14px'>Alerta de <b>{scn}</b> autorizado pela Defesa Civil "
            f"e transmitido à população da bacia do {river['name']}.</div>"
        )


def render_monitoring_section(river, state, a1, a2):
    rid = river["id"]
    scn = state["rivers"][rid]["scn"]
    col = SCN_COLOR[scn]

    col_tel, col_prev = st.columns([1, 1.15], gap="large")

    with col_tel:
        rate = a1["rate"]
        arrow = "▲" if rate > 0 else ("▼" if rate < 0 else "■")
        rate_txt = f"{'+' if rate > 0 else ('−' if rate < 0 else '')}{m(abs(rate), 1)}"
        pc = "#EF4444" if a2["prob"] >= 70 else ("#F97316" if a2["prob"] >= 40 else ("#EAB308" if a2["prob"] >= 10 else "#10B981"))
        sc, st_lbl = ("bad", "Atenção nos sensores") if a1["fail"] else ("ok", "Operação nominal")

        water_wave = (
            "<div class='water-horizon' aria-hidden='true'>"
            "<svg viewBox='0 0 1200 24' preserveAspectRatio='none'>"
            "<path d='M0 10 Q 75 4, 150 10 T 300 10 T 450 10 T 600 10 T 750 10 T 900 10 T 1050 10 T 1200 10 V 24 H 0 Z' "
            "fill='#0EA5E9' fill-opacity='0.11'/>"
            "<path d='M0 10 Q 75 4, 150 10 T 300 10 T 450 10 T 600 10 T 750 10 T 900 10 T 1050 10 T 1200 10' "
            "fill='none' stroke='#38BDF8' stroke-opacity='0.32' stroke-width='1.2'/>"
            "</svg></div>"
        )

        md(
            f"<div class='card' style='margin-bottom:0'><h4>Monitoramento Telemétrico — {river['name']}</h4>"
            f"<div class='gauge'>{ruler_html(river, a1['level'])}<div class='tiles'>"
            f"<div class='tile'><div class='k'>Nível atual</div><div class='v'>{m(a1['level'])} <small>m</small></div></div>"
            f"<div class='tile'><div class='k'>Taxa de variação</div><div class='v' style='color:{col}'>{arrow} {rate_txt} <small>cm/min</small></div></div>"
            f"<div class='tile'><div class='k'>Tempo até a cota crítica</div><div class='v' style='font-size:21px'>{a2['ttc']}</div></div>"
            f"<div class='tile'><div class='k'>Probabilidade de transbordo</div><div class='v' style='color:{pc}'>{a2['prob']}<small>%</small></div>"
            f"<div class='pbar' style='--c:{pc}'><i style='width:{a2['prob']}%'></i></div></div></div>"
            f"<div class='sens {sc}'><b>{st_lbl} ({a1['ok']}/{a1['total']}):</b> {a1['diag']}</div></div>"
            f"{water_wave}</div>"
        )

    with col_prev:
        md(f"<div class='card' style='margin-bottom:0'><h4>Curva Hidrológica Preditiva — {river['name']} (+1 h a +6 h)</h4>")
        show_plot(build_chart(river, state, height=320), key=f"chart_{rid}")
        fx = "".join(f"<div class='fx'><span class='fx-dot'></span><span>{tx}</span></div>" for tx in a2["factors"])
        md(
            f"<div style='margin-top:14px;font-weight:600;font-size:14.5px;color:#EDF2FA'>Fatores que influenciaram a previsão</div>{fx}"
            "<div class='dc-s' style='margin-top:12px'>Faixa sombreada: intervalo de confiança do modelo hidrológico (IC 95%). Atualização telemétrica contínua.</div></div>"
        )


def render_impact_section(river, scn, a3):
    if a3["pop_total"]:
        tot = f"{a3['pop_total']:,}".replace(",", ".")
        md(
            f"<div class='card'><h4>População exposta — {river['name']}</h4><div class='mono' style='font-size:30px;font-weight:600'>≈ {tot} "
            f"<small style='font-size:14px;color:#94A3B8;font-family:IBM Plex Sans,sans-serif'>pessoas</small></div><div class='dc-s' style='margin-top:6px'>{len(a3['critical'])} locais críticos • "
            f"{a3['vuln_total']} cadastros voluntários de vulneráveis. Números agregados por setor censitário, sem identificação individual.</div></div>"
        )
    else:
        md(
            f"<div class='card'><h4>População exposta — {river['name']}</h4>"
            "<div class='dc-s'>Nenhuma área com chegada de água prevista no horizonte operacional.</div></div>"
        )

    rows = ""
    for a in a3["areas"]:
        if a["eta"] is not None:
            c, eta_t, small = eta_color(a["eta"]), fmt_eta(a["eta"]), "chegada da água"
        else:
            c = "#38BDF8" if scn == ENCERRADO else ("#EAB308" if scn == "Atenção" else "#10B981")
            eta_t, small = {"Normal": "Sem risco", "Atenção": "Em observação", ENCERRADO: "Recuando"}.get(scn, "Em observação"), ""
        es = "font-size:13.5px;font-family:IBM Plex Sans,sans-serif" if a["eta"] is None else ""
        chips = "".join(f"<span class='chip red'>{x}</span>" for x in a["crit"]) if a["eta"] is not None else ""
        if a["vuln"] and a["eta"] is not None:
            chips += f"<span class='chip red'>{a['vuln']} cadastros de vulneráveis</span>"
        pop = f"≈ {a['pop']} pessoas expostas" if a["eta"] is not None else "—"
        rows += (
            f"<div class='trow'><div class='eta' style='--c:{c}'><b style='{es}'>{eta_t}</b><small>{small}</small></div>"
            f"<div class='tmain'><b>{a['rua']}</b><span class='s'>{a['bairro']} • {pop}</span>{chips}</div></div>"
        )
    md(f"<div class='card'><h4>Ruas e bairros por tempo de chegada da água</h4>{rows}</div>")


def render_shelters_section(river, rs, scn, a4):
    rid = river["id"]

    # 1. GESTÃO DE STATUS E DESPACHO NA FILA DE SOCORRO (prioridade no topo da aba)
    visible_queue = [r for r in rs.get("queue", []) if not r.get("seed") or scn in SEED_VISIBLE]
    ordered_queue = sorted(
        visible_queue,
        key=lambda r: (RESCUE_STATUS_ORDER.get(r.get("status", "Pendente"), 0), -q_score(r)),
    )

    n_pend = sum(1 for r in ordered_queue if r.get("status", "Pendente") == "Pendente")
    n_desp = sum(1 for r in ordered_queue if r.get("status") == "Viatura Despachada")
    n_conc = sum(1 for r in ordered_queue if r.get("status") == "Resgate Concluído")

    md(
        f"<div class='card' style='margin-bottom:14px'><h4>Gestão de Status e Despacho na Fila de Socorro — {river['name']}</h4>"
        "<div class='dc-s' style='margin-bottom:14px'>Atribua uma viatura ou equipe de campo a cada chamado priorizado e acompanhe a evolução até a conclusão do resgate.</div>"
        "<div class='kpi-strip'>"
        f"<div class='kpi-box'><div class='kl'>Aguardando despacho</div><div class='kv' style='color:#F97316'>{n_pend}</div></div>"
        f"<div class='kpi-box'><div class='kl'>Viaturas em atendimento</div><div class='kv' style='color:#38BDF8'>{n_desp}</div></div>"
        f"<div class='kpi-box'><div class='kl'>Resgates concluídos</div><div class='kv' style='color:#10B981'>{n_conc}</div></div>"
        "</div></div>"
    )

    if ordered_queue:
        for idx, r in enumerate(ordered_queue, start=1):
            sc = q_score(r)
            lab, prio_col = q_label(sc)
            st_atual = r.get("status", "Pendente")
            vtr_atual = r.get("viatura")

            if st_atual == "Resgate Concluído":
                card_col = "#10B981"
                status_chip = f"<span class='chip grn'>Resgate Concluído ({r.get('concluido_em') or '—'})</span>"
            elif st_atual == "Viatura Despachada":
                card_col = "#38BDF8"
                status_chip = f"<span class='chip blu'>Viatura Despachada • {vtr_atual} ({r.get('despachado_em') or '—'})</span>"
            else:
                card_col = prio_col
                status_chip = "<span class='chip amb'>Pendente de despacho</span>"

            vch = "".join(f"<span class='chip amb'>{v}</span>" for v in r["vuln"])
            orig = (
                "<span class='chip red'>Notificação do cidadão</span>"
                if r["origem"].startswith("Notif")
                else f"<span class='chip'>{r['origem']}</span>"
            )
            done_cls = " done" if st_atual == "Resgate Concluído" else ""

            md(
                f"<div class='rescue-card{done_cls}' style='--rc:{card_col}'>"
                f"<div style='display:flex;gap:14px;align-items:flex-start'>"
                f"<div class='qn' style='--c:{card_col}'>{idx}</div>"
                f"<div class='tmain' style='flex:1'><b>{r['id']} • {r['local']}</b>"
                f"<span class='s'>{r['hora']} • {r['pessoas']} pessoa(s) • {r['obs']}</span>"
                f"<div>{status_chip}<span class='chip' style='border-color:{prio_col}'>Prioridade {lab} • {sc} pts</span>{vch}{orig}</div>"
                f"</div></div></div>"
            )

            if st_atual == "Pendente":
                c_sel, c_btn, _ = st.columns([1.6, 1.1, 1.3], gap="small")
                with c_sel:
                    st.selectbox(
                        f"Viatura para {r['id']}",
                        options=VIATURAS_DISPONIVEIS,
                        key=f"vtr_sel_{rid}_{r['id']}",
                        label_visibility="collapsed",
                    )
                with c_btn:
                    st.button(
                        "Despachar viatura",
                        key=f"btn_disp_{rid}_{r['id']}",
                        type="primary",
                        use_container_width=True,
                        on_click=dispatch_rescue_unit,
                        args=(rid, r["id"]),
                    )
            elif st_atual == "Viatura Despachada":
                c_done, c_reopen, _ = st.columns([1.4, 1.1, 1.5], gap="small")
                with c_done:
                    st.button(
                        f"Concluir resgate ({vtr_atual.split('•')[0].strip()})",
                        key=f"btn_done_{rid}_{r['id']}",
                        type="primary",
                        use_container_width=True,
                        on_click=complete_rescue_call,
                        args=(rid, r["id"]),
                    )
                with c_reopen:
                    st.button(
                        "Cancelar despacho",
                        key=f"btn_reopen_{rid}_{r['id']}",
                        use_container_width=True,
                        on_click=reopen_rescue_call,
                        args=(rid, r["id"]),
                    )
            else:
                c_reopen, _ = st.columns([1.2, 2.8], gap="small")
                with c_reopen:
                    st.button(
                        "Reabrir chamado",
                        key=f"btn_reopen_{rid}_{r['id']}",
                        use_container_width=True,
                        on_click=reopen_rescue_call,
                        args=(rid, r["id"]),
                    )
    else:
        render_empty_state(
            "Nenhum chamado ativo neste cenário",
            "Quando um cidadão pedir socorro pelo celular, ou o rio passar para Alerta ou Emergência, os chamados aparecem aqui.",
        )

    # 2. ABRIGOS SEGUROS E ROTA RECOMENDADA
    sh = ""
    for tag, d in (("Principal", a4["main"]), ("Alternativo", a4["alt"])):
        sh += (
            f"<div class='shelter-box'><div class='dc-row'><b>{d['nome']}</b><span class='chip'>{tag}</span></div>"
            f"<div class='dc-s' style='margin-top:4px'>{d['end']}</div><div class='mono' style='font-size:13px;margin-top:10px;color:#CBD5E1'>Altitude {m(d['alt'], 1)} m • margem +{m(d['margin'], 1)} m acima da cota prevista</div></div>"
        )
    md(f"<div class='card' style='margin-top:18px'><h4>Abrigos seguros — {river['name']}</h4>{sh}</div>")

    md(
        f"<div class='card'><h4>Rota recomendada</h4><div style='font-size:14.5px;font-weight:500;margin-bottom:6px'>Trajeto: {' → '.join(a4['route'])}</div>"
        f"<span class='dc-s'>Tempo estimado: {a4['t_walk']} min a pé • {a4['t_car']} min de carro</span><br>"
        f"<span class='dc-s'>Evita: {a4['avoid']}</span><br>"
        f"<a class='map-btn' href='{maps_route_url(a4)}' target='_blank' rel='noopener noreferrer'>Ver traçado no Google Maps</a></div>"
    )


def render_audit_section(river, rs, state):
    sent = state["sent_count"]
    pct = min(100, sent / FREQ_LIMIT * 100)
    fcol = "#10B981" if sent < FREQ_LIMIT else "#EAB308"
    fstat = "Dentro do limite operacional" if sent < FREQ_LIMIT else "Limite atingido: recomenda-se consolidar avisos de baixa criticidade"
    md(
        f"<div class='card'><h4>Controle de frequência (anti-fadiga municipal)</h4>"
        f"<div class='mono' style='font-size:16px;font-weight:600'>{sent}/{FREQ_LIMIT} alertas autorizados na última hora</div>"
        f"<div class='pbar' style='--c:{fcol}'><i style='width:{pct}%'></i></div>"
        f"<div class='dc-s' style='margin-top:10px'>{fstat}.</div></div>"
    )

    stage_c = {
        "Monitorado": "#10B981",
        "Gerado": "#38BDF8",
        "Autorizado": "#EAB308",
        "Enviado": "#10B981",
        "Despachado": "#38BDF8",
        "Concluído": "#10B981",
        "Retido": "#F97316",
        "Revogado": "#EF4444",
        "Encerrado": "#38BDF8",
    }
    lg = "".join(
        f"<div class='le' style='--c:{stage_c.get(e['stage'], '#38BDF8')}'><div class='t'>{e['ts']} • {e['alert']}</div><b>{e['stage']}</b> — {e['detail']}</div>"
        for e in rs["audit"][:25]
    )
    md(
        f"<div class='card'><h4>Trilha de auditoria operacional — {river['name']}</h4>"
        f"<div class='log'>{lg or '<div class=dc-s>Sem registros.</div>'}</div></div>"
    )

    comm = get_comm_agent(state)
    event_id = rs.get("alert_id") or f"EVT-{river['id'].upper()}"
    report = comm.generate_civil_defense_report(event_id)
    hashes_html = "".join(
        f"<div class='mono' style='font-size:11.5px;color:#94A3B8;word-break:break-all;margin-top:4px'>{h}</div>"
        for h in report["audit_hashes"][-5:]
    )
    md(
        f"<div class='card'><h4>Relatório Oficial e Selo Criptográfico (SHA-256) — {event_id}</h4>"
        f"<div class='dc-s'>Processados: <b>{report['total_processed']}</b> • "
        f"Enviados: <b>{report['sent_count']}</b> • "
        f"Retidos p/ revisão: <b>{report['pending_human_review']}</b> • "
        f"Suprimidos (anti-fadiga): <b>{report['suppressed_by_anti_fatigue']}</b></div>"
        f"<div style='margin-top:10px'>{hashes_html or '<span class=dc-s>Nenhum hash emitido para este evento ainda.</span>'}</div></div>"
    )


def render_command(river, state):
    rid = river["id"]
    rs = state["rivers"][rid]
    scn = rs["scn"]
    a1, a2, a3, a4 = agent1(river, state), agent2(river, state), agent3(river, state), agent4(river, state)
    a5 = agent5(river, scn, rs["authorized"], state)
    active_section = st.session_state.get("active_section", "monitoramento")

    with st.container(key=f"dc_{rid}"):
        if active_section == "aprovar":
            render_review_page(river, state, a1, a2, a3, a4, a5)
        else:
            # Faixa de status global: estado do rio e próxima ação, sempre visível
            render_status_strip(river, rs, a2, SCN_COLOR[scn], state["sent_count"], FREQ_LIMIT)
            render_notification_banner(river, rs, a3)
            if active_section == "impacto":
                render_impact_section(river, scn, a3)
            elif active_section == "abrigos":
                render_shelters_section(river, rs, scn, a4)
            elif active_section == "auditoria":
                render_audit_section(river, rs, state)
            else:
                render_monitoring_section(river, state, a1, a2)


def main():
    st.set_page_config(
        page_title="Defesa Civil • Centro de Operações e Alerta Hidrológico",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.session_state.setdefault("active_river_id", RIVERS[0]["id"])
    st.session_state.setdefault("active_section", "monitoramento")
    state = load_state()
    sync_session_widgets(state)
    md(CSS)
    md(OFFICIAL_CSS)
    md(MODERN_CSS)

    render_top_navbar(state)

    with st.container(key="main_workspace"):
        render_page_header()
        active_rid = st.session_state.get("active_river_id", RIVERS[0]["id"])
        active_river = RIVERS_BY_ID.get(active_rid, RIVERS[0])
        render_section_tabs(active_river, state["rivers"][active_river["id"]])
        render_command(active_river, state)

    render_official_footer()


if __name__ == "__main__":
    main()