# -*- coding: utf-8 -*-
"""
Notificador oficial via Telegram Bot API (Agente de Comunicação — Xô El Niño).
Disparado exclusivamente após validação humana (human-in-the-loop) pela Defesa Civil.
"""
import html
import os
from typing import Any, Dict, Optional

import requests


def _escape(val: Any) -> str:
    return html.escape(str(val or ""), quote=False)


def _severity_badge(scn: str) -> str:
    badges = {
        "Atenção": "🟡 ATENÇÃO HIDROLÓGICA",
        "Alerta": "🟠 ALERTA DE TRANSBORDAMENTO",
        "Emergência": "🔴 EMERGÊNCIA — EVACUAÇÃO IMEDIATA",
        "Encerrado (Pós-Inundação)": "🔵 ALERTA ENCERRADO • PÓS-INUNDAÇÃO",
    }
    return badges.get(scn, f"⚪ {_escape(scn).upper()}")


def format_telegram_message(
    river_name: str,
    scn: str,
    draft: Dict[str, Any],
    a4: Dict[str, Any],
    a3: Optional[Dict[str, Any]] = None,
) -> str:
    badge = _severity_badge(scn)
    title = _escape(draft.get("title") or f"Comunicado Defesa Civil — {river_name}")
    why = _escape(draft.get("why") or "")
    steps = draft.get("steps") or []

    main_shelter = (a4 or {}).get("main") or {}
    alt_shelter = (a4 or {}).get("alt") or {}
    route_list = (a4 or {}).get("route") or []
    avoid_txt = _escape((a4 or {}).get("avoid") or "")
    maps_url = (a4 or {}).get("maps_url") or ""

    lat = main_shelter.get("lat")
    lon = main_shelter.get("lon")
    gps_pin_url = (
        f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"
        if lat is not None and lon is not None
        else maps_url
    )

    lines = [
        f"<b>{_escape(badge)}</b>",
        f"<b>Bacia:</b> {_escape(river_name)}",
        "",
        f"<b>{title}</b>",
    ]
    if why:
        lines.append(why)

    if steps:
        lines.append("")
        lines.append("<b>📋 O que fazer agora:</b>")
        for idx, step in enumerate(steps, start=1):
            lines.append(f"{idx}. {_escape(step)}")

    if main_shelter.get("nome"):
        lines.append("")
        lines.append("<b>🏠 Abrigo Seguro Principal:</b>")
        lines.append(
            f"• <b>{_escape(main_shelter.get('nome'))}</b>\n"
            f"  {_escape(main_shelter.get('end'))}"
        )
        if alt_shelter.get("nome"):
            lines.append(
                f"• <i>Alternativo:</i> {_escape(alt_shelter.get('nome'))} "
                f"({_escape(alt_shelter.get('end'))})"
            )

    if route_list:
        route_str = " → ".join(_escape(r) for r in route_list)
        lines.append("")
        lines.append(f"<b>🧭 Rota Segura Recomendada:</b>\n{route_str}")

    if avoid_txt:
        lines.append(f"<b>⚠️ Evitar:</b> {avoid_txt}")

    if a3 and a3.get("pop_total"):
        pop_fmt = f"{int(a3['pop_total']):,}".replace(",", ".")
        lines.append(f"\n<i>Área monitorada: ≈ {pop_fmt} moradores • Selo COAH/Defesa Civil</i>")

    if maps_url or gps_pin_url:
        lines.append("")
        if maps_url:
            lines.append(f"🗺️ <a href=\"{html.escape(maps_url, quote=True)}\">Traçar rota segura no Google Maps</a>")
        if gps_pin_url and gps_pin_url != maps_url:
            lines.append(f"📍 <a href=\"{html.escape(gps_pin_url, quote=True)}\">Abrir localização GPS do abrigo</a>")

    return "\n".join(lines)


def send_telegram_alert(
    river_name: str,
    scn: str,
    draft: Dict[str, Any],
    a4: Dict[str, Any],
    a3: Optional[Dict[str, Any]] = None,
    bot_token: Optional[str] = None,
    chat_id: Optional[str] = None,
    timeout: float = 10.0,
) -> Dict[str, Any]:
    token = (bot_token or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    target_chat = (chat_id or os.getenv("TELEGRAM_CHAT_ID") or "").strip()

    if not token or not target_chat:
        return {
            "ok": False,
            "skipped": True,
            "reason": "TELEGRAM_BOT_TOKEN ou TELEGRAM_CHAT_ID não configurado no .env",
        }

    text = format_telegram_message(river_name=river_name, scn=scn, draft=draft, a4=a4, a3=a3)
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": target_chat,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }

    try:
        resp = requests.post(url, json=payload, timeout=timeout)
        data = resp.json() if resp.content else {}
        if resp.ok and data.get("ok"):
            msg_id = (data.get("result") or {}).get("message_id")
            return {"ok": True, "message_id": msg_id, "chat_id": target_chat}
        return {
            "ok": False,
            "status_code": resp.status_code,
            "reason": data.get("description") or resp.text[:200],
        }
    except Exception as exc:
        return {"ok": False, "reason": str(exc)}