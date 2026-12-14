# -*- coding: utf-8 -*-
"""
ui_moderno.py — camada visual e de UX para defesa_civil.py (sem alterar a lógica).

Uso (3 edições em defesa_civil.py, veja o fim deste arquivo):
    from ui_moderno import MODERN_CSS, render_status_strip, render_authorize_controls
"""
import streamlit as st

# ═══ CSS adicional (carregar DEPOIS de OFFICIAL_CSS) ═════════════════════════
MODERN_CSS = """
<style>
.stApp {
    --r-sm: 8px; --r-md: 12px; --r-lg: 16px;
    --shadow: 0 1px 2px rgba(0,0,0,.35), 0 8px 24px -12px rgba(0,0,0,.55);
    --ease: cubic-bezier(.2,.7,.2,1);
    --sev: var(--accent-2);               /* cor de severidade do cenário */
    background:
        radial-gradient(1200px 500px at 85% -10%, rgba(56,189,248,.07), transparent 60%),
        var(--bg) !important;
}

/* ── Acessibilidade: foco visível e movimento reduzido ───────────────────── */
.stApp :is(button, a, input, textarea, [role="tab"], [data-baseweb="select"]):focus-visible {
    outline: 2px solid var(--accent-2) !important;
    outline-offset: 2px !important;
    border-radius: var(--r-sm);
}
@media (prefers-reduced-motion: reduce) {
    .stApp *, .stApp *::before, .stApp *::after {
        animation: none !important;
        transition: none !important;
    }
}

/* ── Cartões: hierarquia por elevação, não só por borda ─────────────────── */
.stApp .card {
    border-radius: var(--r-lg);
    box-shadow: var(--shadow);
    background: linear-gradient(180deg, var(--surface) 0%, #0E1522 100%);
}
.stApp .card h4 { font-size: 15px; letter-spacing: -.015em; }
.stApp .tile { border-radius: var(--r-md); transition: border-color .18s var(--ease), transform .18s var(--ease); }
.stApp .tile:hover { border-color: var(--sev); transform: translateY(-1px); }
.stApp .tile .v { font-size: clamp(22px, 2.2vw, 28px); }

/* ── Faixa de status global (sempre visível sob a navegação) ────────────── */
.status-strip {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 14px 20px;
    align-items: center;
    margin: 4px 0 18px 0;
    padding: 14px 18px;
    border-radius: var(--r-lg);
    background: var(--surface);
    border: 1px solid var(--line);
    border-left: 5px solid var(--sev);
    box-shadow: var(--shadow);
}
.status-strip .ss-badge {
    display: inline-flex; align-items: center; gap: 8px;
    padding: 7px 14px; border-radius: 999px;
    font-weight: 700; font-size: 13.5px; color: var(--sev);
    background: color-mix(in srgb, var(--sev) 14%, transparent);
    border: 1px solid color-mix(in srgb, var(--sev) 45%, transparent);
    white-space: nowrap;
}
.status-strip .ss-badge::before {
    content: ""; width: 8px; height: 8px; border-radius: 50%; background: var(--sev);
}
.status-strip .ss-metrics { display: flex; flex-wrap: wrap; gap: 8px 28px; }
.status-strip .ss-m { display: flex; flex-direction: column; min-width: 96px; }
.status-strip .ss-m span { font-size: 11.5px; color: var(--muted); }
.status-strip .ss-m b { font: 600 17px 'IBM Plex Mono', monospace; color: var(--text); }
.status-strip .ss-state { grid-column: 1 / -1; font-size: 13px; color: var(--muted); }
@media (max-width: 720px) {
    .status-strip { grid-template-columns: 1fr; }
}

/* ── Navegação: abas roláveis no celular, alvos de toque ≥ 44px ─────────── */
[class*="st-key-section_tabs_bar"] [data-testid="stHorizontalBlock"] {
    overflow-x: auto; flex-wrap: nowrap !important; scrollbar-width: none;
}
[class*="st-key-section_tabs_bar"] [data-testid="stHorizontalBlock"] > div { min-width: max-content !important; }
[class*="st-key-section_tabs_bar"] button { min-height: 44px !important; transition: color .15s, box-shadow .15s; }
[class*="st-key-top_nav_bar"] button { min-height: 44px !important; transition: background .15s, border-color .15s; }

/* ── Botões: primário claro, destrutivo distinto, estado de carregamento ── */
[class*="st-key-dc_"] button[kind="primary"] {
    background: linear-gradient(180deg, #2F6BF0, #2158D6);
    box-shadow: 0 1px 0 rgba(255,255,255,.12) inset, 0 6px 16px -8px rgba(37,99,235,.8);
    transition: transform .12s var(--ease), filter .15s;
}
[class*="st-key-dc_"] button[kind="primary"]:hover:not(:disabled) { filter: brightness(1.08); }
[class*="st-key-dc_"] button:active:not(:disabled) { transform: scale(.985); }
[class*="st-key-dc_"] button:disabled { cursor: not-allowed; }
[class*="st-key-confirm_box_"] button[kind="primary"] {
    background: linear-gradient(180deg, #F25555, #D93636); border-color: #F87171;
}
[class*="st-key-revoke_wrap_"] button { border-color: rgba(239,68,68,.5) !important; color: #FCA5A5 !important; }

/* ── Painel de confirmação (prevenção de erro) ──────────────────────────── */
[class*="st-key-confirm_box_"] {
    background: rgba(239,68,68,.07);
    border: 1px solid rgba(239,68,68,.45);
    border-radius: var(--r-lg);
    padding: 18px 20px;
    margin: 12px 0;
    animation: confirmIn .22s var(--ease);
}
@keyframes confirmIn { from { opacity: 0; transform: translateY(-6px); } to { opacity: 1; transform: none; } }
.confirm-title { font-weight: 700; font-size: 15px; color: #FEE2E2; }
.confirm-text  { font-size: 13.5px; color: #FECACA; margin: 6px 0 12px 0; line-height: 1.55; }

/* ── Fila de socorro: cartões mais escaneáveis ──────────────────────────── */
.rescue-card { border-radius: var(--r-md); transition: border-color .18s, background .18s; }
.rescue-card:hover { background: var(--surface-hover); }
.kpi-box { border-radius: var(--r-md); }
@media (max-width: 640px) { .kpi-strip { grid-template-columns: 1fr; } }

/* ── Tabelas/linhas de impacto: separação e hover discretos ─────────────── */
.stApp .trow:hover, .stApp .qrow:hover { background: rgba(255,255,255,.025); }

/* ── Texto: tamanho mínimo legível e contraste AA ───────────────────────── */
.stApp .dc-s { color: #A9B6CA; }
.stApp .chip { font-size: 12.5px; }

/* ── Estado vazio como convite à ação ───────────────────────────────────── */
.empty-state {
    text-align: center; padding: 34px 20px; border: 1px dashed var(--line);
    border-radius: var(--r-lg); color: var(--muted); font-size: 14px; line-height: 1.6;
}
.empty-state b { display: block; color: var(--text); font-size: 15px; margin-bottom: 4px; }

/* ── Rodapé não-fixo, sem competir com o conteúdo ───────────────────────── */
.gov-footer { margin-top: 48px; }
</style>
"""


# ═══ Componentes ═════════════════════════════════════════════════════════════
def severity_css(color: str) -> str:
    """Injeta a cor de severidade do cenário (herdada por faixa, tiles e bordas)."""
    return f"<style>.stApp {{ --sev: {color}; }}</style>"


def render_status_strip(river, rs, a2, scn_color, sent, limit):
    """Faixa de status: responde 'o que está acontecendo agora?' em 1 segundo."""
    scn = rs["scn"]
    if scn == "Normal":
        estado = "Nenhuma ação necessária. A telemetria segue monitorando."
    elif rs["authorized"]:
        estado = "Alerta transmitido à população. Revogue na aba de aprovação se necessário."
    elif rs["held"]:
        estado = "Minuta retida. Edite ou libere quando houver decisão do plantão."
    else:
        estado = "Ação pendente: há uma minuta aguardando sua autorização."

    st.markdown(
        severity_css(scn_color)
        + "<div class='status-strip' role='status' aria-live='polite'>"
        f"<span class='ss-badge'>{scn}</span>"
        "<div class='ss-metrics'>"
        f"<div class='ss-m'><span>Rio</span><b>{river['name']}</b></div>"
        f"<div class='ss-m'><span>Risco de transbordo</span><b>{a2['prob']}%</b></div>"
        f"<div class='ss-m'><span>Até a cota crítica</span><b>{a2['ttc']}</b></div>"
        f"<div class='ss-m'><span>Alertas na última hora</span><b>{sent}/{limit}</b></div>"
        "</div>"
        f"<div class='ss-state'>{estado}</div></div>",
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, hint: str):
    st.markdown(f"<div class='empty-state'><b>{title}</b>{hint}</div>", unsafe_allow_html=True)


# ── Fluxo de autorização em duas etapas (evita disparos acidentais) ─────────
def _ask(rid):
    st.session_state[f"confirm_auth_{rid}"] = True


def _cancel(rid):
    st.session_state[f"confirm_auth_{rid}"] = False


def _confirm(rid, do_authorize, river_name, scn):
    do_authorize(rid)
    st.session_state[f"confirm_auth_{rid}"] = False
    st.toast(f"Alerta de {scn} enviado — {river_name}", icon="✅")


def _revoke(rid, do_revoke, river_name):
    do_revoke(rid)
    st.toast(f"Alerta suspenso — {river_name}", icon="⚠️")


def render_authorize_controls(river, rs, scn, aud, can_auth, do_authorize, do_hold, do_revoke, encerrado):
    """Substitui o bloco 'c_auth / c_sec' da página de revisão."""
    rid = river["id"]
    reviewed = st.session_state.get(f"rev_ok_{rid}", False)
    confirming = st.session_state.get(f"confirm_auth_{rid}", False) and can_auth and reviewed

    label = "Emitir encerramento e guia de saúde" if scn == encerrado else f"Autorizar alerta de {scn}"

    if confirming:
        with st.container(key=f"confirm_box_{rid}"):
            st.markdown(
                "<div class='confirm-title'>Confirmar envio à população?</div>"
                f"<div class='confirm-text'>O alerta de <b>{scn}</b> será transmitido a "
                f"<b>≈ {aud} pessoas</b> na bacia do {river['name']}. Esta ação fica registrada na auditoria.</div>",
                unsafe_allow_html=True,
            )
            c1, c2, _ = st.columns([1.3, 1, 1.4], gap="small")
            with c1:
                st.button("Sim, enviar agora", key=f"btn_yes_{rid}", type="primary",
                          use_container_width=True, on_click=_confirm,
                          args=(rid, do_authorize, river["name"], scn))
            with c2:
                st.button("Voltar", key=f"btn_no_{rid}", use_container_width=True,
                          on_click=_cancel, args=(rid,))
        return

    c_auth, c_sec = st.columns([1.4, 1], gap="medium")
    with c_auth:
        st.button(label, key=f"btn_auth_{rid}", type="primary", use_container_width=True,
                  disabled=not (can_auth and reviewed), on_click=_ask, args=(rid,),
                  help=None if reviewed else "Marque a caixa de revisão para liberar o envio.")
    with c_sec:
        if rs["authorized"]:
            with st.container(key=f"revoke_wrap_{rid}"):
                st.button("Suspender alerta ativo", key=f"btn_revoke_{rid}", use_container_width=True,
                          on_click=_revoke, args=(rid, do_revoke, river["name"]))
        else:
            st.button("Reter minuta", key=f"btn_hold_{rid}", use_container_width=True,
                      disabled=not can_auth or rs["held"], on_click=do_hold, args=(rid,))
