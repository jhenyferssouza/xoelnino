# -*- coding: utf-8 -*-
"""
Xô El Niño — Visão do Usuário (Cidadão Mobile)
Executar: streamlit run enchentes_mvp/usuario.py --server.port 8503
"""
from datetime import datetime
import streamlit as st

from simulacao import (
    CLOSURE_CARE,
    RIVERS,
    SEED_VISIBLE,
    URG,
    VUL_PTS,
    CSS,
    agent4,
    agent5,
    load_state,
    m,
    make_wav,
    maps_route_url,
    md,
    q_score,
    render_topbar,
    river_tab_label,
    save_state,
    steps_html,
    sync_session_widgets,
)

DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
MESES = [
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
]

PHONE_CSS = """
<style>
[class*="st-key-phone_"] {
    max-width: 400px;
    min-height: 760px;
    margin: 22px auto 34px auto;
    padding: 18px 18px 14px 18px;
    border-radius: 46px;
    border: 4px solid #1e293b;
    background:
        radial-gradient(circle at 50% 0%, rgba(14, 165, 233, 0.22), transparent 58%),
        linear-gradient(180deg, #06101c 0%, #0b192c 52%, #07111e 100%);
    box-shadow:
        0 0 0 2px rgba(148, 163, 184, 0.16),
        0 28px 65px rgba(0, 0, 0, 0.65),
        inset 0 1px 0 rgba(255, 255, 255, 0.12);
    position: relative;
}

.sb {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 12px;
    font-weight: 600;
    color: #e2e8f0;
    padding: 2px 6px 12px 6px;
    letter-spacing: 0.02em;
}

.island {
    display: inline-block;
    width: 104px;
    height: 24px;
    background: #020617;
    border-radius: 999px;
    border: 1px solid rgba(148, 163, 184, 0.18);
    box-shadow: inset 0 1px 2px rgba(255, 255, 255, 0.08);
}

.bars {
    display: inline-flex;
    align-items: flex-end;
    gap: 2px;
    margin-left: 3px;
}
.bars b {
    display: inline-block;
    width: 2.5px;
    background: #e2e8f0;
    border-radius: 1px;
}
.bars b:nth-child(1) { height: 4px; }
.bars b:nth-child(2) { height: 6px; }
.bars b:nth-child(3) { height: 8px; }
.bars b:nth-child(4) { height: 10px; }

.batt {
    display: inline-block;
    width: 20px;
    height: 10px;
    border: 1.5px solid #e2e8f0;
    border-radius: 3px;
    padding: 1px;
    vertical-align: middle;
    margin-left: 3px;
}
.batt b {
    display: block;
    width: 82%;
    height: 100%;
    background: #22c55e;
    border-radius: 1px;
}

.lock {
    text-align: center;
    padding: 14px 0 22px 0;
}
.ldate {
    font-size: 14px;
    font-weight: 500;
    color: #cbd5e1;
    margin-bottom: 2px;
}
.ltime {
    font-size: 56px;
    font-weight: 700;
    line-height: 1.05;
    letter-spacing: -0.03em;
    color: #f8fafc;
}

.lock-spacer {
    height: 460px;
}

.notif {
    background: rgba(15, 23, 42, 0.88);
    backdrop-filter: blur(14px);
    border: 1px solid rgba(148, 163, 184, 0.24);
    border-left: 4px solid var(--c, #f59e0b);
    border-radius: 20px;
    padding: 14px 15px;
    margin-bottom: 12px;
    box-shadow: 0 10px 25px rgba(0, 0, 0, 0.35);
    color: #f1f5f9;
}
.notif.crit {
    border-color: rgba(239, 68, 68, 0.65);
    background: rgba(69, 10, 10, 0.72);
}
.n-head {
    display: flex;
    justify-content: space-between;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #94a3b8;
    margin-bottom: 6px;
}
.n-title {
    font-size: 15.5px;
    font-weight: 700;
    color: #ffffff;
    margin-bottom: 6px;
    line-height: 1.3;
}
.n-why {
    font-size: 13.5px;
    color: #e2e8f0;
    line-height: 1.45;
    margin-bottom: 8px;
}
.n-dest {
    font-size: 13px;
    font-weight: 600;
    color: #38bdf8;
    background: rgba(56, 189, 248, 0.12);
    padding: 6px 10px;
    border-radius: 10px;
    margin-bottom: 8px;
}
.n-hint {
    font-size: 12px;
    color: #94a3b8;
}

.dcard {
    background: rgba(15, 23, 42, 0.82);
    border: 1px solid rgba(148, 163, 184, 0.2);
    border-radius: 18px;
    padding: 13px 14px;
    margin-top: 10px;
    font-size: 13.5px;
    color: #e2e8f0;
    line-height: 1.45;
}
.dh {
    font-size: 13.5px;
    font-weight: 700;
    color: #f8fafc;
    margin-bottom: 8px;
    padding-bottom: 6px;
    border-bottom: 1px solid rgba(148, 163, 184, 0.16);
}
.sh-item {
    padding: 6px 0;
}
.sh-item + .sh-item {
    border-top: 1px dashed rgba(148, 163, 184, 0.18);
    margin-top: 6px;
    padding-top: 8px;
}

.map-btn {
    display: block;
    text-align: center;
    margin-top: 10px;
    padding: 9px 12px;
    border-radius: 12px;
    background: #0284c7;
    color: #ffffff !important;
    font-weight: 600;
    font-size: 13px;
    text-decoration: none;
}
.map-btn:hover {
    background: #0369a1;
}

.lbottom {
    display: flex;
    justify-content: center;
    padding-top: 18px;
}
.homebar {
    display: inline-block;
    width: 124px;
    height: 4px;
    border-radius: 999px;
    background: rgba(248, 250, 252, 0.55);
}

@keyframes pulse {
    0%, 100% { box-shadow: 0 0 0 2px rgba(239, 68, 68, 0.4), 0 28px 65px rgba(0, 0, 0, 0.65); }
    50% { box-shadow: 0 0 0 6px rgba(239, 68, 68, 0.75), 0 28px 65px rgba(239, 68, 68, 0.25); }
}
</style>
"""


def toggle_routes(rid):
    state = load_state()
    state["rivers"][rid]["show_routes"] = not state["rivers"][rid]["show_routes"]
    save_state(state)


def toggle_rescue(rid):
    state = load_state()
    state["rivers"][rid]["show_rescue"] = not state["rivers"][rid]["show_rescue"]
    save_state(state)


def render_citizen(river, state):
    rid = river["id"]
    rs = state["rivers"][rid]
    scn = rs["scn"]
    a5 = agent5(river, scn, rs["authorized"], state)
    n = a5["citizen"]
    a4 = agent4(river, state)
    now = datetime.now()
    wk = f"{DIAS[now.weekday()]}, {now.day} de {MESES[now.month - 1]}"
    hora_atual = now.strftime("%H:%M")

    if n and n["kind"] == "emergencia":
        md(f"<style>.st-key-phone_{rid}{{animation:pulse 1.6s infinite;}}</style>")

    with st.container(key=f"phone_{rid}"):
        md(
            "<div class='sb'><span>5G <i class='bars'><b></b><b></b><b></b><b></b></i></span><span class='island'></span>"
            "<span>82% <i class='batt'><b></b></i></span></div>"
        )
        md(f"<div class='lock'><div class='ldate'>{wk}</div><div class='ltime'>{hora_atual}</div></div>")

        if n is None:
            md("<div class='lock-spacer'></div>")
        else:
            crit = " crit" if n["kind"] == "emergencia" else ""
            md(
                f"<div class='notif{crit}' style='--c:{n['color']}'><div class='n-head'><span>{n['header']}</span><span>agora</span></div>"
                f"<div class='n-title'>{n['title']}</div><div class='n-why'>{n['why']}</div>"
                f"<div class='n-dest'>Abrigo de referência: {n['dest']}</div>"
                "<div class='n-hint'>Toque nas opções abaixo para consultar rotas seguras ou solicitar resgate.</div></div>"
            )

            b1, b2 = st.columns(2, gap="small")
            with b1:
                st.button(
                    "Fechar rotas" if rs["show_routes"] else "Rotas seguras",
                    key=f"btn_routes_{rid}",
                    on_click=toggle_routes,
                    args=(rid,),
                    use_container_width=True,
                )
            with b2:
                st.button(
                    "Fechar ajuda" if rs["show_rescue"] else "Pedir ajuda",
                    key=f"btn_rescue_{rid}",
                    on_click=toggle_rescue,
                    args=(rid,),
                    use_container_width=True,
                )

            if rs["rescue_ok"]:
                req_id, rank = rs["rescue_ok"]
                md(
                    f"<div class='dcard' style='border-color:#10B981'><b>Pedido {req_id} enviado.</b> Você está na posição <b>{rank}</b> "
                    f"da fila de prioridade da Defesa Civil ({river['name']}). Fique em local seguro e mantenha o celular por perto.</div>"
                )

            if rs["show_routes"]:
                md(f"<div class='dcard'><div class='dh'>O que fazer agora</div>{steps_html(n['steps'])}</div>")
                st.audio(make_wav(n["tone"]), format="audio/wav")
                mn, al = a4["main"], a4["alt"]
                md(
                    f"<div class='dcard'><div class='dh'>Locais seguros disponíveis ({river['name']})</div>"
                    f"<div class='sh-item'><b>Principal:</b> {mn['nome']}<br><span style='opacity:.85'>{mn['end']} • {m(mn['margin'], 1)} m acima da cota prevista</span></div>"
                    f"<div class='sh-item'><b>Alternativo:</b> {al['nome']}<br><span style='opacity:.85'>{al['end']} • {m(al['margin'], 1)} m acima da cota prevista</span></div></div>"
                )
                rota_txt = " → ".join(a4["route"]) if isinstance(a4["route"], (list, tuple)) else str(a4["route"])
                md(
                    f"<div class='dcard'><div class='dh'>Rota segura recomendada</div><div style='margin-bottom:6px'>Trajeto: {rota_txt}</div>"
                    f"<div style='margin-bottom:6px'>Tempo estimado: {a4['t_walk']} min a pé • {a4['t_car']} min de carro</div>"
                    f"<div><b>Trechos alagáveis evitados:</b> {a4['avoid']}</div>"
                    f"<a class='map-btn' href='{maps_route_url(a4)}' target='_blank' rel='noopener noreferrer'>Abrir mapa da rota no Google Maps</a></div>"
                )
                if n["kind"] == "encerrado":
                    care = "".join(
                        f"<div class='step'><div class='snum'>{idx}</div><div class='stx' style='font-size:14.5px'>{tx}</div></div>"
                        for idx, tx in enumerate(CLOSURE_CARE, 1)
                    )
                    md(f"<div class='dcard'><div class='dh'>Cuidados de saúde pós-inundação</div>{care}</div>")

            if rs["show_rescue"]:
                with st.form(f"rescue_form_{rid}", clear_on_submit=True):
                    st.markdown(f"**Solicitar ajuda da Defesa Civil ({river['name']})**")
                    locais = [f"{a['rua']} — {a['bairro']}" for a in river["areas"]] + ["Outro local (informo na ligação)"]
                    local = st.selectbox("Onde você está?", locais, key=f"rf_local_{rid}")
                    urg = st.radio("Qual é a situação?", list(URG.keys()), key=f"rf_urg_{rid}")
                    qtd = st.number_input("Quantas pessoas precisam de ajuda?", 1, 20, 1, key=f"rf_n_{rid}")
                    vul = st.multiselect("Alguém precisa de cuidado especial?", list(VUL_PTS.keys()), key=f"rf_vul_{rid}")
                    st.caption("Seu pedido entra na fila priorizada da Defesa Civil.")
                    sub = st.form_submit_button("Enviar pedido de socorro", type="primary")
                if sub:
                    latest = load_state()
                    lrs = latest["rivers"][rid]
                    req_id = f"R-{latest['rescue_seq']:04d}"
                    latest["rescue_seq"] += 1
                    lrs["queue"].append(
                        dict(
                            id=req_id,
                            hora=datetime.now().strftime("%H:%M"),
                            local=local,
                            pessoas=int(qtd),
                            urg=URG[urg],
                            vuln=list(vul),
                            obs=urg,
                            origem="Notificação do cidadão",
                        )
                    )
                    visible = [r for r in lrs["queue"] if not r.get("seed") or lrs["scn"] in SEED_VISIBLE]
                    ordered = sorted(visible, key=lambda r: -q_score(r))
                    lrs["rescue_ok"] = [req_id, [r["id"] for r in ordered].index(req_id) + 1]
                    lrs["show_rescue"] = False
                    save_state(latest)
                    st.rerun()

        md("<div class='lbottom'><span class='homebar'></span></div>")


def main():
    st.set_page_config(
        page_title="Xô El Niño • Usuário",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    state = load_state()
    sync_session_widgets(state)
    md(CSS)
    md(PHONE_CSS)
    render_topbar("Visão do Cidadão • Alertas oficiais exibidos após autorização da Defesa Civil", state)

    river_tabs = st.tabs([river_tab_label(r, state) for r in RIVERS])
    for river, rtab in zip(RIVERS, river_tabs):
        with rtab:
            render_citizen(river, state)


if __name__ == "__main__":
    main()