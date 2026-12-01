#!/usr/bin/env python3
"""
Genera y actualiza automáticamente el escritorio clásico de Windows XP (Luna Blue)
en xp-desktop.svg (1200x680, 100% autocontenido y compatible con GitHub) y actualiza
README.md a ancho completo con los 5 Top Repositorios, el repositorio público más
reciente y estadísticas reales desde la API de GitHub.

Sin dependencias externas (solo biblioteca estándar de Python).
"""

from __future__ import annotations

import html
import json
import os
import re
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "ToteMolina")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT = Path(__file__).resolve().parent.parent
SVG_PATH = ROOT / "xp-desktop.svg"
README_PATH = ROOT / "README.md"

# Hora oficial de El Salvador (UTC-6)
SV_TZ = timezone(timedelta(hours=-6))

# Top 5 Repositorios principales (colaborativos/organización y propios)
TOP_REPOS_CONFIG = [
    {
        "full_name": "sistemaegresadosues-sebt/sebt-fmo",
        "name": "sebt-fmo",
        "language": "Web",
        "description": "Sistema de Egresados UES-FMO",
        "visibility": "Org",
    },
    {
        "full_name": "ToteMolina/InventarioAR",
        "name": "InventarioAR",
        "language": "Java",
        "description": "Sistema de inventario con realidad aumentada",
        "visibility": "Público",
    },
    {
        "full_name": "fatimarqz9/VirooUnityProject",
        "name": "VirooUnityProject",
        "language": "C#",
        "description": "Proyecto de realidad virtual en Unity (VIROO)",
        "visibility": "Colab",
    },
    {
        "full_name": "NathanaelPerez02/Finca-Inteligente-IoT",
        "name": "Finca-Inteligente-IoT",
        "language": "PHP",
        "description": "Monitoreo agrícola y acceso vehicular IoT",
        "visibility": "Colab",
    },
    {
        "full_name": "SrCroy/appTrace",
        "name": "appTrace",
        "language": "Java",
        "description": "Aplicación de trazabilidad desarrollada en Java",
        "visibility": "Colab",
    },
]

CUSTOM_DESCRIPTIONS = {
    "InventarioAR": "Sistema de inventario con realidad aumentada",
    "PracticaTPI": "Prácticas web para Técnicas de Programación",
    "PracticaGrupo": "Práctica grupal web de TPI (HTML)",
    "ToteMolina": "Perfil de GitHub temático Windows XP Luna Blue",
    "mr22085_semana_sistemas_2025_tpi": "Proyecto Semana de Sistemas 2025 (TPI)",
}

# Colores XP por lenguaje para las insignias de tecnología: (fill, stroke, text)
LANG_STYLES = {
    "Java": ("#FFF3E0", "#E5A24C", "#A6530A"),
    "C#": ("#F3E8FF", "#A78BFA", "#5B21B6"),
    "PHP": ("#E8EEFF", "#818CF8", "#312E81"),
    "Web": ("#E6F2FF", "#60A5FA", "#1D4ED8"),
    "HTML": ("#FFEFE8", "#FB923C", "#B43E09"),
    "JavaScript": ("#FEF9C3", "#EAB308", "#854D0E"),
    "TypeScript": ("#DBEAFE", "#3B82F6", "#1E40AF"),
    "Python": ("#ECFDF5", "#34D399", "#065F46"),
    "Hack": ("#E6FAF8", "#2DD4BF", "#0F766E"),
    "GitHub": ("#F2EFFB", "#A690DE", "#5635A8"),
}

STATUS_DOTS = {
    "Org": "#2A75E6",
    "Público": "#2E9E3C",
    "Colab": "#8B5CF6",
    "Reciente": "#E39D1E",
}


def clean_text(text: str | None, fallback: str = "") -> str:
    """Elimina emojis complejos y saltos de línea para renderizado limpio en SVG."""
    if not text:
        return fallback
    normalized = unicodedata.normalize("NFC", text)
    chars: list[str] = []
    for ch in normalized:
        if ord(ch) > 0xFFFF:
            continue
        if unicodedata.category(ch).startswith("C"):
            continue
        chars.append(ch)
    cleaned = re.sub(r"\s+", " ", "".join(chars)).strip()
    return cleaned or fallback


def truncate(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def api_get(url: str) -> dict | list | None:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-xp-desktop-updater",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None


def fetch_github_data(username: str) -> tuple[list[dict], dict, dict]:
    """Obtiene los 5 Top Repositorios, el repo público más reciente y estadísticas del perfil."""
    top_repos: list[dict] = []
    top_names_lower: set[str] = set()

    for cfg in TOP_REPOS_CONFIG:
        full_name = cfg["full_name"]
        top_names_lower.add(cfg["name"].lower())
        data = api_get(f"https://api.github.com/repos/{full_name}")
        if isinstance(data, dict) and data.get("name"):
            name = clean_text(data.get("name"), cfg["name"])
            lang = clean_text(data.get("language"), cfg["language"])
            raw_desc = clean_text(data.get("description"), "")
            desc = raw_desc or cfg["description"]
            url = data.get("html_url") or f"https://github.com/{full_name}"
        else:
            name = cfg["name"]
            lang = cfg["language"]
            desc = cfg["description"]
            url = f"https://github.com/{full_name}"

        top_repos.append(
            {
                "full_name": full_name,
                "name": name,
                "language": lang,
                "description": desc,
                "html_url": url,
                "visibility": cfg["visibility"],
            }
        )

    user_repos_raw = api_get(
        f"https://api.github.com/users/{username}/repos"
        "?type=owner&sort=pushed&direction=desc&per_page=100"
    )
    latest_extra: dict | None = None
    total_public = 5

    if isinstance(user_repos_raw, list):
        public_repos = [r for r in user_repos_raw if not r.get("private")]
        total_public = len(public_repos)
        for r in public_repos:
            rname = clean_text(r.get("name"), "")
            if not rname or rname.lower() in top_names_lower or rname.lower() == username.lower():
                continue
            lang = clean_text(r.get("language"), "HTML" if "tpi" in rname.lower() else "GitHub")
            desc = clean_text(
                r.get("description"),
                CUSTOM_DESCRIPTIONS.get(rname, "Proyecto reciente en GitHub"),
            )
            latest_extra = {
                "full_name": r.get("full_name") or f"{username}/{rname}",
                "name": rname,
                "language": lang,
                "description": desc,
                "html_url": r.get("html_url") or f"https://github.com/{username}/{rname}",
                "visibility": "Reciente",
            }
            break

    if latest_extra is None:
        latest_extra = {
            "full_name": f"{username}/PracticaTPI",
            "name": "PracticaTPI",
            "language": "HTML",
            "description": "Prácticas web para Técnicas de Programación",
            "html_url": f"https://github.com/{username}/PracticaTPI",
            "visibility": "Público",
        }

    profile_raw = api_get(f"https://api.github.com/users/{username}")
    stats = {"public_repos": total_public, "followers": 1}
    if isinstance(profile_raw, dict):
        if isinstance(profile_raw.get("public_repos"), int):
            stats["public_repos"] = profile_raw["public_repos"]
        if isinstance(profile_raw.get("followers"), int):
            stats["followers"] = profile_raw["followers"]

    return top_repos, latest_extra, stats


def render_explorer_rows(items: list[dict]) -> str:
    """Genera las 6 filas del Explorador de Windows dentro de la subventana."""
    rows_svg: list[str] = []
    start_y = 324
    step_y = 38

    for idx, repo in enumerate(items[:6]):
        y = start_y + idx * step_y
        is_selected = idx == 0
        row_fill = "#E6F0FD" if is_selected else ("#FAFBFD" if idx % 2 == 1 else "#FFFFFF")
        row_stroke = "#99C1F1" if is_selected else "#EDF1F7"
        name_color = "#0B3D91" if is_selected else "#133D82"
        sub_color = "#4E6A94" if is_selected else "#6B7A90"

        name_txt = esc(truncate(repo["name"], 21))
        sub_txt = esc(truncate(repo["full_name"], 28))
        lang_label = truncate(repo["language"], 10)
        lang_fill, lang_stroke, lang_color = LANG_STYLES.get(
            repo["language"], ("#E8F2FF", "#7AAEE8", "#1952A8")
        )
        desc_txt = esc(truncate(repo["description"], 46))
        vis = repo["visibility"]
        dot_color = STATUS_DOTS.get(vis, "#2E9E3C")

        rows_svg.append(
            f"""          <g transform="translate(437, {y})">
            <rect x="6" y="0" width="699" height="35" rx="3" fill="{row_fill}" stroke="{row_stroke}" stroke-width="0.9"/>
            <use href="#xpFolderMini" x="14" y="8"/>
            <text x="43" y="15.5" font-family="Tahoma, sans-serif" font-size="11.5" font-weight="700" fill="{name_color}">{name_txt}</text>
            <text x="43" y="28.5" font-family="Tahoma, sans-serif" font-size="9.3" fill="{sub_color}">{sub_txt}</text>
            <rect x="218" y="8" width="82" height="19" rx="3" fill="{lang_fill}" stroke="{lang_stroke}" stroke-width="0.9"/>
            <text x="259" y="21" font-family="Tahoma, sans-serif" font-size="10" font-weight="700" fill="{lang_color}" text-anchor="middle">{esc(lang_label)}</text>
            <text x="318" y="21" font-family="Tahoma, sans-serif" font-size="10.8" fill="#1F2937">{desc_txt}</text>
            <circle cx="628" cy="17.5" r="3.4" fill="{dot_color}"/>
            <text x="637" y="21" font-family="Tahoma, sans-serif" font-size="10.3" fill="#3B4B66">{esc(vis)}</text>
          </g>"""
        )

    return "\n".join(rows_svg)


def build_svg(top_repos: list[dict], latest_extra: dict, stats: dict) -> str:
    """Construye el SVG completo 1200x680 del escritorio Windows XP Luna Blue."""
    explorer_items = top_repos[:5] + [latest_extra]
    rows_markup = render_explorer_rows(explorer_items)
    clock_str = datetime.now(SV_TZ).strftime("%H:%M")

    # Etiquetas para los accesos directos del escritorio izquierdo
    shortcut_4_label = esc(truncate(latest_extra["name"], 15))
    repos_count = stats["public_repos"]
    followers_count = stats["followers"]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 680" width="1200" height="680" role="img" aria-label="Escritorio clásico de Windows XP - Perfil de GitHub de Josué Iván Molina Romero (ToteMolina)">
  <title>Windows XP Luna Blue Desktop - Josué Iván Molina Romero</title>
  <defs>
    <!-- ======================== BLISS WALLPAPER GRADIENTS ======================== -->
    <linearGradient id="skyGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#1960BD"/>
      <stop offset="32%" stop-color="#3680D8"/>
      <stop offset="68%" stop-color="#69AAEC"/>
      <stop offset="92%" stop-color="#A6D1F7"/>
      <stop offset="100%" stop-color="#CBE4FA"/>
    </linearGradient>

    <linearGradient id="farHillGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#6FB53A"/>
      <stop offset="55%" stop-color="#4F9621"/>
      <stop offset="100%" stop-color="#387715"/>
    </linearGradient>

    <linearGradient id="midHillGrad" x1="0.1" y1="0" x2="0.85" y2="1">
      <stop offset="0%" stop-color="#8FD938"/>
      <stop offset="30%" stop-color="#72C125"/>
      <stop offset="70%" stop-color="#4B9A16"/>
      <stop offset="100%" stop-color="#32730D"/>
    </linearGradient>

    <linearGradient id="frontHillGrad" x1="0.2" y1="0" x2="0.5" y2="1">
      <stop offset="0%" stop-color="#85D22E"/>
      <stop offset="35%" stop-color="#62B21E"/>
      <stop offset="75%" stop-color="#418A13"/>
      <stop offset="100%" stop-color="#28640B"/>
    </linearGradient>

    <linearGradient id="sunGlow" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="#A4F04A" stop-opacity="0"/>
    </linearGradient>

    <radialGradient id="cloudGrad" cx="45%" cy="30%" r="65%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.98"/>
      <stop offset="65%" stop-color="#F1F7FD" stop-opacity="0.92"/>
      <stop offset="100%" stop-color="#C8DDF2" stop-opacity="0.72"/>
    </radialGradient>

    <!-- ======================== WINDOWS XP LUNA BLUE UI GRADIENTS ======================== -->
    <linearGradient id="titleBarGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#489BFF"/>
      <stop offset="10%" stop-color="#236CE2"/>
      <stop offset="42%" stop-color="#0D5CE0"/>
      <stop offset="82%" stop-color="#0845C8"/>
      <stop offset="94%" stop-color="#0433A9"/>
      <stop offset="100%" stop-color="#032682"/>
    </linearGradient>

    <linearGradient id="subTitleBarGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#5AA5FF"/>
      <stop offset="15%" stop-color="#2B75E8"/>
      <stop offset="80%" stop-color="#1453CE"/>
      <stop offset="100%" stop-color="#0A3AA8"/>
    </linearGradient>

    <linearGradient id="capBtnBlue" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#7AB8FF"/>
      <stop offset="30%" stop-color="#357DF0"/>
      <stop offset="78%" stop-color="#1955CF"/>
      <stop offset="100%" stop-color="#103FA8"/>
    </linearGradient>

    <linearGradient id="capBtnRed" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#F79B86"/>
      <stop offset="28%" stop-color="#E55336"/>
      <stop offset="78%" stop-color="#C52914"/>
      <stop offset="100%" stop-color="#9A1407"/>
    </linearGradient>

    <linearGradient id="toolbarGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#F8F7F0"/>
      <stop offset="50%" stop-color="#EFECE0"/>
      <stop offset="100%" stop-color="#E2DEC9"/>
    </linearGradient>

    <linearGradient id="xpSidebarGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#7BA2E7"/>
      <stop offset="55%" stop-color="#6B8CE0"/>
      <stop offset="100%" stop-color="#6375D6"/>
    </linearGradient>

    <linearGradient id="cardHeaderGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#215DC6"/>
      <stop offset="55%" stop-color="#2969D8"/>
      <stop offset="100%" stop-color="#3E82EC"/>
    </linearGradient>

    <linearGradient id="cardHeaderLight" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="65%" stop-color="#E2ECFC"/>
      <stop offset="100%" stop-color="#C6D8F7"/>
    </linearGradient>

    <linearGradient id="bioBannerGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#F4F8FF"/>
      <stop offset="60%" stop-color="#EAF2FE"/>
      <stop offset="100%" stop-color="#DCE9FC"/>
    </linearGradient>

    <linearGradient id="colHeaderGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FCFCF9"/>
      <stop offset="65%" stop-color="#F0EDE1"/>
      <stop offset="100%" stop-color="#DFDBC8"/>
    </linearGradient>

    <!-- ======================== TASKBAR & START BUTTON GRADIENTS ======================== -->
    <linearGradient id="taskbarGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#4A94F8"/>
      <stop offset="9%" stop-color="#2664E0"/>
      <stop offset="30%" stop-color="#2059D7"/>
      <stop offset="84%" stop-color="#1942A7"/>
      <stop offset="100%" stop-color="#123185"/>
    </linearGradient>

    <linearGradient id="startBtnGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#A7E88B"/>
      <stop offset="10%" stop-color="#57BE4A"/>
      <stop offset="44%" stop-color="#3EA337"/>
      <stop offset="82%" stop-color="#2A8426"/>
      <stop offset="100%" stop-color="#1E661C"/>
    </linearGradient>

    <linearGradient id="trayGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#28A9F2"/>
      <stop offset="14%" stop-color="#158EE1"/>
      <stop offset="82%" stop-color="#0D75CD"/>
      <stop offset="100%" stop-color="#095EAD"/>
    </linearGradient>

    <linearGradient id="taskActiveGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#1540A8"/>
      <stop offset="25%" stop-color="#1B4EC7"/>
      <stop offset="85%" stop-color="#1E55D3"/>
      <stop offset="100%" stop-color="#2A65E3"/>
    </linearGradient>

    <linearGradient id="taskIdleGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#5CA0FF"/>
      <stop offset="18%" stop-color="#3A7DF0"/>
      <stop offset="85%" stop-color="#2B6ADF"/>
      <stop offset="100%" stop-color="#2058C9"/>
    </linearGradient>

    <!-- ======================== XP FOLDER ICON GRADIENTS ======================== -->
    <linearGradient id="folderBackGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFE68A"/>
      <stop offset="100%" stop-color="#D99B20"/>
    </linearGradient>

    <linearGradient id="folderFrontGrad" x1="0" y1="0" x2="0.2" y2="1">
      <stop offset="0%" stop-color="#FFF2A6"/>
      <stop offset="30%" stop-color="#FFD964"/>
      <stop offset="78%" stop-color="#F0B52E"/>
      <stop offset="100%" stop-color="#CF8B14"/>
    </linearGradient>

    <linearGradient id="xpGreenBtn" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#9BE47B"/>
      <stop offset="45%" stop-color="#48B23B"/>
      <stop offset="100%" stop-color="#257B1E"/>
    </linearGradient>

    <linearGradient id="avatarBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#3E8DF2"/>
      <stop offset="100%" stop-color="#1247A8"/>
    </linearGradient>

    <!-- ======================== FILTERS ======================== -->
    <filter id="windowShadow" x="-4%" y="-4%" width="108%" height="110%">
      <feDropShadow dx="4" dy="7" stdDeviation="7" flood-color="#051738" flood-opacity="0.45"/>
    </filter>

    <filter id="subWindowShadow" x="-3%" y="-3%" width="106%" height="108%">
      <feDropShadow dx="1" dy="2" stdDeviation="2.5" flood-color="#0F2D6B" flood-opacity="0.22"/>
    </filter>

    <filter id="iconTextShadow" x="-15%" y="-15%" width="130%" height="140%">
      <feDropShadow dx="1" dy="1.2" stdDeviation="1.1" flood-color="#000000" flood-opacity="0.92"/>
    </filter>

    <filter id="titleTextShadow" x="-5%" y="-10%" width="110%" height="130%">
      <feDropShadow dx="1" dy="1" stdDeviation="0.6" flood-color="#001654" flood-opacity="0.9"/>
    </filter>

    <filter id="startTextShadow" x="-10%" y="-15%" width="120%" height="135%">
      <feDropShadow dx="1" dy="1.2" stdDeviation="0.8" flood-color="#0E3B0C" flood-opacity="0.85"/>
    </filter>

    <filter id="cloudBlur" x="-10%" y="-10%" width="120%" height="120%">
      <feGaussianBlur stdDeviation="2.2"/>
    </filter>

    <!-- ======================== REUSABLE ICON SYMBOLS ======================== -->
    <g id="xpFolderLarge">
      <ellipse cx="28" cy="45" rx="22" ry="3.5" fill="#0B2408" opacity="0.34"/>
      <path d="M4,11 C4,8.5 5.8,7 8.5,7 L19.5,7 C21.2,7 22.4,8 23.4,9.6 L25,11.5 L45,11.5 C47.5,11.5 49,13 49,15.5 L49,40 C49,42 47.5,43.5 45.5,43.5 L7.5,43.5 C5.5,43.5 4,42 4,40 Z"
            fill="url(#folderBackGrad)" stroke="#9C680D" stroke-width="1.2"/>
      <rect x="9" y="13.5" width="34" height="24" rx="1" fill="#FFFFFF" stroke="#C7D2DF" stroke-width="0.7"/>
      <line x1="13" y1="17.5" x2="36" y2="17.5" stroke="#B7C8DC" stroke-width="1"/>
      <line x1="13" y1="21" x2="31" y2="21" stroke="#CAD6E6" stroke-width="1"/>
      <path d="M2.5,18.5 C2.2,16.5 3.6,15 5.8,15 L48.5,15 C50.8,15 52.2,16.6 51.8,18.8 L48.8,41.2 C48.5,42.8 47,44 45.2,44 L7.5,44 C5.7,44 4.3,42.8 4,41.2 Z"
            fill="url(#folderFrontGrad)" stroke="#9C680D" stroke-width="1.25"/>
      <path d="M5,16.5 L49.5,16.5" stroke="#FFFBE0" stroke-width="1.3" opacity="0.85"/>
    </g>

    <g id="xpShortcutBadge">
      <rect x="0" y="0" width="16" height="16" rx="1.5" fill="#FFFFFF" stroke="#4D4D4D" stroke-width="1.1"/>
      <rect x="1.2" y="1.2" width="13.6" height="13.6" rx="0.8" fill="none" stroke="#E0E0E0" stroke-width="0.8"/>
      <path d="M3.5,12.5 C3.5,8.5 6.2,6.2 10,6.2 L10,3.6 L13.8,7.4 L10,11.2 L10,8.7 C7.6,8.7 5.8,9.8 5.2,12.5 Z" fill="#111111"/>
    </g>

    <g id="xpFolderMini">
      <path d="M1.5,4.5 C1.5,3.2 2.4,2.5 3.6,2.5 L8.4,2.5 L10.2,4.5 L19,4.5 C20,4.5 20.8,5.2 20.8,6.2 L20.8,16.8 C20.8,17.7 20,18.4 19,18.4 L3.2,18.4 C2.2,18.4 1.5,17.7 1.5,16.8 Z"
            fill="url(#folderBackGrad)" stroke="#9A660D" stroke-width="0.9"/>
      <path d="M1,7.5 C0.9,6.6 1.6,6 2.5,6 L20.4,6 C21.3,6 21.9,6.7 21.7,7.6 L20.4,17.2 C20.2,17.9 19.6,18.5 18.8,18.5 L3.1,18.5 C2.3,18.5 1.7,17.9 1.6,17.2 Z"
            fill="url(#folderFrontGrad)" stroke="#9A660D" stroke-width="0.9"/>
      <line x1="2.3" y1="6.9" x2="20.4" y2="6.9" stroke="#FFFAD6" stroke-width="0.8"/>
    </g>

    <g id="svFlag">
      <rect x="0" y="0" width="18" height="12" rx="1.2" fill="#FFFFFF" stroke="#5A7AA8" stroke-width="0.6"/>
      <rect x="0.3" y="0.3" width="17.4" height="3.8" fill="#0F47AF"/>
      <rect x="0.3" y="7.9" width="17.4" height="3.8" fill="#0F47AF"/>
      <circle cx="9" cy="6" r="1.45" fill="#D4A017"/>
      <polygon points="9,4.9 10,6.6 8,6.6" fill="#2B8A3E"/>
    </g>

    <clipPath id="mainWinClip">
      <path d="M222,22 L1162,22 Q1170,22 1170,30 L1170,614 L214,614 L214,30 Q214,22 222,22 Z"/>
    </clipPath>
    <clipPath id="subWinClip">
      <path d="M440,276 L1145,276 Q1151,276 1151,282 L1151,576 L434,576 L434,282 Q434,276 440,276 Z"/>
    </clipPath>
  </defs>

  <!-- ========================================================================= -->
  <!-- 1. BLISS WALLPAPER (SKY, CLOUDS, ROLLING GREEN HILLS)                     -->
  <!-- ========================================================================= -->
  <rect x="0" y="0" width="1200" height="640" fill="url(#skyGrad)"/>

  <g filter="url(#cloudBlur)" opacity="0.92">
    <g fill="url(#cloudGrad)">
      <ellipse cx="182" cy="108" rx="72" ry="23"/>
      <ellipse cx="150" cy="92" rx="44" ry="22"/>
      <ellipse cx="198" cy="88" rx="50" ry="26"/>
      <ellipse cx="240" cy="104" rx="40" ry="18"/>
    </g>
    <g fill="url(#cloudGrad)" opacity="0.86">
      <ellipse cx="470" cy="74" rx="88" ry="20"/>
      <ellipse cx="430" cy="60" rx="48" ry="20"/>
      <ellipse cx="500" cy="58" rx="55" ry="22"/>
      <ellipse cx="556" cy="72" rx="45" ry="16"/>
    </g>
    <g fill="url(#cloudGrad)" opacity="0.9">
      <ellipse cx="970" cy="100" rx="95" ry="24"/>
      <ellipse cx="930" cy="82" rx="52" ry="24"/>
      <ellipse cx="1010" cy="84" rx="58" ry="25"/>
      <ellipse cx="1075" cy="98" rx="48" ry="18"/>
    </g>
    <g fill="#EBF4FC" opacity="0.72">
      <ellipse cx="275" cy="235" rx="95" ry="14"/>
      <ellipse cx="1125" cy="255" rx="90" ry="15"/>
      <ellipse cx="62" cy="272" rx="78" ry="12"/>
    </g>
  </g>

  <path d="M0,388 Q165,350 345,378 T750,368 T1200,382 L1200,500 L0,500 Z" fill="#6F9F9C" opacity="0.45"/>
  <path d="M0,402 C210,352 420,348 660,386 C880,418 1060,384 1200,362 L1200,640 L0,640 Z" fill="url(#farHillGrad)"/>
  <path d="M0,440 C165,374 375,346 600,376 C825,406 1020,440 1200,412 L1200,640 L0,640 Z" fill="url(#midHillGrad)"/>
  <path d="M0,454 C175,392 390,368 615,402 C835,436 1030,468 1200,445 L1200,492 C1000,514 780,470 560,448 C350,426 150,442 0,488 Z"
        fill="url(#sunGlow)" opacity="0.65"/>
  <path d="M0,518 C230,485 490,490 765,528 C965,556 1105,546 1200,530 L1200,640 L0,640 Z" fill="url(#frontHillGrad)"/>
  <path d="M0,578 Q310,550 640,584 T1200,574 L1200,640 L0,640 Z" fill="#2A6A0C" opacity="0.32"/>
  <path d="M0,610 Q240,592 520,614 T1200,606 L1200,640 L0,640 Z" fill="#1F5408" opacity="0.28"/>

  <!-- ========================================================================= -->
  <!-- 2. LEFT DESKTOP ICONS (CLASSIC WINDOWS XP FOLDERS & SHORTCUTS)            -->
  <!-- ========================================================================= -->
  <g font-family="Tahoma, 'Segoe UI', Verdana, sans-serif" font-size="11.5" text-anchor="middle">
    <!-- ICON 1: Mis Repositorios -->
    <g transform="translate(50, 26)">
      <use href="#xpFolderLarge"/>
      <g transform="translate(20, 23)" opacity="0.72" stroke="#8F5C0A" fill="none" stroke-width="1.5" stroke-linecap="round">
        <circle cx="4" cy="3" r="2" fill="#FFF7C8"/>
        <circle cx="4" cy="13" r="2" fill="#FFF7C8"/>
        <circle cx="13" cy="6" r="2" fill="#FFF7C8"/>
        <line x1="4" y1="5" x2="4" y2="11"/>
        <path d="M4,10 C4,7.5 13,9 13,8"/>
      </g>
      <text x="27" y="61" fill="#FFFFFF" filter="url(#iconTextShadow)">Mis Repositorios</text>
    </g>

    <!-- ICON 2: InventarioAR (Shortcut) -->
    <g transform="translate(50, 124)">
      <use href="#xpFolderLarge"/>
      <g transform="translate(22, 22)" stroke="#7F5109" stroke-width="1.2" stroke-linejoin="round">
        <polygon points="8,1 15,5 8,9 1,5" fill="#FFF9D6" opacity="0.88"/>
        <polygon points="1,5 8,9 8,16 1,12" fill="#F2C24B" opacity="0.9"/>
        <polygon points="15,5 8,9 8,16 15,12" fill="#D4951F" opacity="0.9"/>
      </g>
      <use href="#xpShortcutBadge" x="3" y="29"/>
      <text x="27" y="61" fill="#FFFFFF" filter="url(#iconTextShadow)">InventarioAR</text>
    </g>

    <!-- ICON 3: sebt-fmo (Top Project Shortcut) -->
    <g transform="translate(50, 222)">
      <use href="#xpFolderLarge"/>
      <g transform="translate(18, 25)" fill="none" stroke="#855409" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" opacity="0.82">
        <polyline points="5,2 1,6 5,10"/>
        <line x1="10.5" y1="1" x2="8.5" y2="11"/>
        <polyline points="14,2 18,6 14,10"/>
      </g>
      <use href="#xpShortcutBadge" x="3" y="29"/>
      <text x="27" y="61" fill="#FFFFFF" filter="url(#iconTextShadow)">sebt-fmo</text>
    </g>

    <!-- ICON 4: Dynamic Recent Project Shortcut -->
    <g transform="translate(50, 320)">
      <use href="#xpFolderLarge"/>
      <g transform="translate(20, 23)" fill="none" stroke="#855409" stroke-width="1.5" stroke-linecap="round" opacity="0.82">
        <rect x="1" y="2" width="14" height="10" rx="1.5" fill="#FFF9D6" opacity="0.7"/>
        <line x1="4" y1="6" x2="12" y2="6"/>
        <line x1="4" y1="9" x2="9" y2="9"/>
      </g>
      <use href="#xpShortcutBadge" x="3" y="29"/>
      <text x="27" y="61" fill="#FFFFFF" filter="url(#iconTextShadow)">{shortcut_4_label}</text>
    </g>

    <!-- ICON 5: Papelera de reciclaje -->
    <g transform="translate(54, 526)">
      <ellipse cx="23" cy="43" rx="16" ry="3.2" fill="#0A2107" opacity="0.34"/>
      <polygon points="8,10 38,10 34,41 12,41" fill="#D9ECFA" stroke="#4D78A3" stroke-width="1.2" opacity="0.92"/>
      <ellipse cx="23" cy="10" rx="15" ry="4" fill="#EEF7FE" stroke="#4D78A3" stroke-width="1.2"/>
      <ellipse cx="23" cy="10" rx="11.5" ry="2.4" fill="#A9CCE8"/>
      <line x1="14" y1="14" x2="16" y2="39" stroke="#7FA9CE" stroke-width="1"/>
      <line x1="23" y1="14" x2="23" y2="39" stroke="#7FA9CE" stroke-width="1"/>
      <line x1="32" y1="14" x2="30" y2="39" stroke="#7FA9CE" stroke-width="1"/>
      <polygon points="23,20 28.5,29.5 17.5,29.5" fill="none" stroke="#2D9B38" stroke-width="2" stroke-linejoin="round"/>
      <text x="23" y="58" fill="#FFFFFF" filter="url(#iconTextShadow)">Papelera de</text>
      <text x="23" y="71" fill="#FFFFFF" filter="url(#iconTextShadow)">reciclaje</text>
    </g>
  </g>

  <!-- ========================================================================= -->
  <!-- 3. CENTER-RIGHT OPEN WINDOWS XP WINDOW ("Sobre mí - Josué Iván Molina")  -->
  <!-- ========================================================================= -->
  <g filter="url(#windowShadow)">
    <path d="M222,22 L1162,22 Q1170,22 1170,30 L1170,614 L214,614 L214,30 Q214,22 222,22 Z"
          fill="#0846C4" stroke="#00257A" stroke-width="1.2"/>

    <g clip-path="url(#mainWinClip)">
      <!-- Title Bar -->
      <rect x="214" y="22" width="956" height="32" fill="url(#titleBarGrad)"/>
      <rect x="214" y="23" width="956" height="3" fill="#8CC5FF" opacity="0.55"/>

      <g transform="translate(224, 29)">
        <rect x="0" y="0" width="18" height="18" rx="2.5" fill="#EBF4FF" stroke="#0C3B9E" stroke-width="1"/>
        <rect x="1" y="1" width="16" height="4.5" rx="1.5" fill="#1D67DF"/>
        <circle cx="9" cy="9.5" r="2.6" fill="#2A6EDB"/>
        <path d="M4.2,16.2 C4.6,13.2 13.4,13.2 13.8,16.2 Z" fill="#2A6EDB"/>
      </g>

      <text x="249" y="43" font-family="'Trebuchet MS', Tahoma, sans-serif" font-size="13.5" font-weight="700"
            fill="#FFFFFF" filter="url(#titleTextShadow)">Sobre mí - Josué Iván Molina Romero</text>

      <!-- Caption Buttons: Minimize, Maximize, Red X -->
      <g transform="translate(1090, 27)">
        <rect x="0" y="0" width="22" height="22" rx="3" fill="url(#capBtnBlue)" stroke="#FFFFFF" stroke-width="1.1"/>
        <rect x="5" y="14.5" width="9" height="3" rx="0.5" fill="#FFFFFF"/>
      </g>
      <g transform="translate(1115, 27)">
        <rect x="0" y="0" width="22" height="22" rx="3" fill="url(#capBtnBlue)" stroke="#FFFFFF" stroke-width="1.1"/>
        <rect x="5" y="5" width="12" height="12" fill="none" stroke="#FFFFFF" stroke-width="1.6"/>
        <rect x="5" y="5" width="12" height="3.2" fill="#FFFFFF"/>
      </g>
      <g transform="translate(1140, 27)">
        <rect x="0" y="0" width="22" height="22" rx="3" fill="url(#capBtnRed)" stroke="#FFFFFF" stroke-width="1.1"/>
        <path d="M6.5,6.5 L15.5,15.5 M15.5,6.5 L6.5,15.5" stroke="#FFFFFF" stroke-width="2.4" stroke-linecap="round"/>
      </g>

      <!-- Inner Client Area -->
      <rect x="217" y="54" width="950" height="557" fill="#ECE9D8"/>

      <!-- ==================== MENU BAR ==================== -->
      <rect x="217" y="54" width="950" height="22" fill="#ECE9D8"/>
      <line x1="217" y1="76" x2="1167" y2="76" stroke="#D2CEB8" stroke-width="1"/>
      <g font-family="Tahoma, Verdana, sans-serif" font-size="11" fill="#111111">
        <text x="228" y="69">Archivo</text>
        <text x="276" y="69">Edición</text>
        <text x="324" y="69">Ver</text>
        <text x="356" y="69">Favoritos</text>
        <text x="414" y="69">Herramientas</text>
        <text x="494" y="69">Ayuda</text>
      </g>
      <rect x="1130" y="54" width="37" height="22" fill="#FFFFFF" stroke="#D2CEB8" stroke-width="0.8"/>
      <g transform="translate(1141, 58) skewX(-8)">
        <rect x="0" y="0" width="6" height="6" fill="#F25022"/>
        <rect x="7.5" y="0" width="6" height="6" fill="#7FBA00"/>
        <rect x="0" y="7.5" width="6" height="6" fill="#00A4EF"/>
        <rect x="7.5" y="7.5" width="6" height="6" fill="#FFB900"/>
      </g>

      <!-- ==================== STANDARD TOOLBAR ==================== -->
      <rect x="217" y="76" width="950" height="34" fill="url(#toolbarGrad)"/>
      <line x1="217" y1="77" x2="1167" y2="77" stroke="#FFFFFF" stroke-width="0.8"/>
      <line x1="217" y1="110" x2="1167" y2="110" stroke="#CCC7B2" stroke-width="1"/>

      <g transform="translate(226, 82)">
        <circle cx="11" cy="11" r="10.5" fill="url(#xpGreenBtn)" stroke="#1E6B1A" stroke-width="0.9"/>
        <path d="M15.5,11 L7,11 M10.8,7.2 L7,11 L10.8,14.8" fill="none" stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
        <text x="27" y="15" font-family="Tahoma, sans-serif" font-size="11" fill="#111111">Atrás</text>
        <polygon points="59,10 64,10 61.5,13.5" fill="#333333"/>
      </g>

      <g transform="translate(300, 82)" opacity="0.55">
        <circle cx="11" cy="11" r="10" fill="#CFCBB8" stroke="#9B9784" stroke-width="0.9"/>
        <path d="M7,11 L15,11 M11.5,7.5 L15,11 L11.5,14.5" fill="none" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      </g>

      <g transform="translate(332, 84)">
        <g transform="scale(0.88)"><use href="#xpFolderMini"/></g>
        <path d="M10.5,14 L10.5,7.5 M7.8,10 L10.5,7.3 L13.2,10" fill="none" stroke="#1E7B19" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
      </g>

      <line x1="362" y1="81" x2="362" y2="105" stroke="#C5C0AC" stroke-width="1"/>
      <line x1="363" y1="81" x2="363" y2="105" stroke="#FFFFFF" stroke-width="1"/>

      <g transform="translate(373, 83)">
        <circle cx="9" cy="9" r="5.5" fill="#D5EDFF" stroke="#245EC7" stroke-width="1.8"/>
        <line x1="13.2" y1="13.2" x2="18" y2="18" stroke="#8C5619" stroke-width="2.5" stroke-linecap="round"/>
        <text x="24" y="14" font-family="Tahoma, sans-serif" font-size="11" fill="#111111">Búsqueda</text>
      </g>

      <g transform="translate(458, 80)">
        <rect x="0" y="0" width="84" height="26" rx="3" fill="#E3DEC8" stroke="#B6B098" stroke-width="0.9"/>
        <g transform="translate(6, 4.5) scale(0.88)"><use href="#xpFolderMini"/></g>
        <text x="30" y="17" font-family="Tahoma, sans-serif" font-size="11" fill="#111111">Carpetas</text>
      </g>

      <!-- ==================== ADDRESS BAR ==================== -->
      <rect x="217" y="110" width="950" height="26" fill="#ECE9D8"/>
      <line x1="217" y1="136" x2="1167" y2="136" stroke="#ACA899" stroke-width="1"/>
      <text x="226" y="127" font-family="Tahoma, sans-serif" font-size="11" fill="#555555">Dirección</text>
      <rect x="278" y="113" width="832" height="20" fill="#FFFFFF" stroke="#7F9DB9" stroke-width="1"/>
      <g transform="translate(282, 116) scale(0.72)"><use href="#xpFolderMini"/></g>
      <text x="302" y="127" font-family="Tahoma, sans-serif" font-size="11" fill="#111111">C:\\GitHub\\{esc(USERNAME)}\\Sobre_Mi</text>
      <rect x="1093" y="114" width="16" height="18" fill="#D9E6FA" stroke="#7F9DB9" stroke-width="0.7"/>
      <polygon points="1098,121 1104,121 1101,125" fill="#1E4B9E"/>
      <g transform="translate(1116, 113)">
        <rect x="0" y="0" width="44" height="20" rx="2.5" fill="url(#xpGreenBtn)" stroke="#1D6919" stroke-width="0.9"/>
        <path d="M6,10 L14,10 M10.5,6.8 L14,10 L10.5,13.2" fill="none" stroke="#FFFFFF" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        <text x="22" y="14" font-family="Tahoma, sans-serif" font-size="11" font-weight="700" fill="#FFFFFF">Ir</text>
      </g>

      <!-- ===================================================================== -->
      <!-- MAIN CONTENT SPLIT: LEFT XP TASK PANE + RIGHT PROFILE & EXPLORER      -->
      <!-- ===================================================================== -->
      <rect x="217" y="136" width="201" height="452" fill="url(#xpSidebarGrad)"/>
      <line x1="418" y1="136" x2="418" y2="588" stroke="#5368B8" stroke-width="1"/>

      <!-- Task Card 1: Perfil de Desarrollador -->
      <g transform="translate(228, 148)">
        <path d="M0,4 Q0,0 4,0 L175,0 Q179,0 179,4 L179,23 L0,23 Z" fill="url(#cardHeaderGrad)"/>
        <text x="10" y="15.5" font-family="Tahoma, sans-serif" font-size="11" font-weight="700" fill="#FFFFFF">Perfil de Desarrollador</text>
        <circle cx="166" cy="11.5" r="7" fill="#3D82EC" stroke="#A7C9FA" stroke-width="0.8"/>
        <polyline points="163,13 166,9.5 169,13" fill="none" stroke="#FFFFFF" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
        <rect x="0" y="23" width="179" height="122" fill="#D6DFF7" stroke="#FFFFFF" stroke-width="1"/>
        <g font-family="Tahoma, sans-serif" font-size="10.8" fill="#1C3F8C">
          <text x="10" y="42" font-weight="700" fill="#0F2D6B">Josué Iván Molina</text>
          <text x="10" y="56" font-weight="700" fill="#0F2D6B">Romero</text>
          <text x="10" y="74" fill="#215DC6">@{esc(USERNAME)}</text>
          <line x1="10" y1="84" x2="168" y2="84" stroke="#B6C6EC" stroke-width="1"/>
          <text x="10" y="101" font-weight="700" fill="#153B82">Desarrollador Java y Web</text>
          <use href="#svFlag" x="10" y="112"/>
          <text x="34" y="122" fill="#153B82">El Salvador</text>
          <circle cx="15" cy="135" r="3.5" fill="#36A93B"/>
          <text x="24" y="138.5" font-size="10" fill="#2C519C">Disponible en GitHub</text>
        </g>
      </g>

      <!-- Task Card 2: Tecnologías -->
      <g transform="translate(228, 305)">
        <path d="M0,4 Q0,0 4,0 L175,0 Q179,0 179,4 L179,23 L0,23 Z" fill="url(#cardHeaderLight)"/>
        <text x="10" y="15.5" font-family="Tahoma, sans-serif" font-size="11" font-weight="700" fill="#1E4B9E">Tecnologías</text>
        <circle cx="166" cy="11.5" r="7" fill="#FFFFFF" stroke="#A0B9E8" stroke-width="0.8"/>
        <polyline points="163,13 166,9.5 169,13" fill="none" stroke="#215DC6" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
        <rect x="0" y="23" width="179" height="122" fill="#D6DFF7" stroke="#FFFFFF" stroke-width="1"/>
        <g font-family="Tahoma, sans-serif" font-size="10.8" fill="#1C4699">
          <rect x="11" y="34" width="10" height="10" rx="2" fill="#E66424"/>
          <text x="16" y="42" font-size="8" font-weight="700" fill="#FFFFFF" text-anchor="middle">J</text>
          <text x="27" y="43">Java &amp; POO / Backend</text>

          <rect x="11" y="55" width="10" height="10" rx="2" fill="#2B7DE9"/>
          <text x="16" y="63" font-size="7.5" font-weight="700" fill="#FFFFFF" text-anchor="middle">W</text>
          <text x="27" y="64">HTML5, CSS3 &amp; JS</text>

          <rect x="11" y="76" width="10" height="10" rx="2" fill="#5A67D8"/>
          <text x="16" y="84" font-size="7.5" font-weight="700" fill="#FFFFFF" text-anchor="middle">P</text>
          <text x="27" y="85">PHP, SQL &amp; IoT</text>

          <rect x="11" y="97" width="10" height="10" rx="2" fill="#8B4CE2"/>
          <text x="16" y="105" font-size="7.5" font-weight="700" fill="#FFFFFF" text-anchor="middle">U</text>
          <text x="27" y="106">C#, Unity VR &amp; AR</text>

          <rect x="11" y="118" width="10" height="10" rx="2" fill="#333333"/>
          <text x="16" y="126" font-size="8" font-weight="700" fill="#FFFFFF" text-anchor="middle">G</text>
          <text x="27" y="127">Git &amp; GitHub Actions</text>
        </g>
      </g>

      <!-- Task Card 3: GitHub Live (Dynamic Stats) -->
      <g transform="translate(228, 462)">
        <path d="M0,4 Q0,0 4,0 L175,0 Q179,0 179,4 L179,23 L0,23 Z" fill="url(#cardHeaderLight)"/>
        <text x="10" y="15.5" font-family="Tahoma, sans-serif" font-size="11" font-weight="700" fill="#1E4B9E">GitHub Live</text>
        <circle cx="166" cy="11.5" r="7" fill="#FFFFFF" stroke="#A0B9E8" stroke-width="0.8"/>
        <polyline points="163,13 166,9.5 169,13" fill="none" stroke="#215DC6" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
        <rect x="0" y="23" width="179" height="91" fill="#D6DFF7" stroke="#FFFFFF" stroke-width="1"/>
        <g font-family="Tahoma, sans-serif" font-size="10.5" fill="#1C3F8C">
          <text x="10" y="42" font-weight="700">Repos públicos: <tspan fill="#0F2D6B">{repos_count}</tspan></text>
          <text x="10" y="59" font-weight="700">Top proyectos: <tspan fill="#0F2D6B">{len(top_repos)}</tspan></text>
          <text x="10" y="76" font-weight="700">Seguidores: <tspan fill="#0F2D6B">{followers_count}</tspan></text>
          <line x1="10" y1="86" x2="168" y2="86" stroke="#B6C6EC" stroke-width="1"/>
          <text x="10" y="102" font-size="9.6" fill="#2D55A3">Sincronizado vía Actions</text>
        </g>
      </g>

      <!-- RIGHT MAIN WORKSPACE -->
      <rect x="418" y="136" width="749" height="452" fill="#FFFFFF"/>

      <!-- ==================== TOP SECTION: "SOBRE MÍ" BIO BANNER ==================== -->
      <g transform="translate(434, 148)">
        <rect x="0" y="0" width="717" height="116" rx="5" fill="url(#bioBannerGrad)" stroke="#B8CEEE" stroke-width="1.2"/>
        <rect x="1" y="1" width="715" height="4" rx="2" fill="#3B82E6" opacity="0.85"/>

        <g transform="translate(18, 19)">
          <rect x="0" y="0" width="76" height="76" rx="6" fill="#FFFFFF" stroke="#7FA4D9" stroke-width="1.5"/>
          <rect x="4" y="4" width="68" height="68" rx="4" fill="url(#avatarBg)"/>
          <path d="M4,8 Q4,4 8,4 L68,4 Q72,4 72,8 L72,33 Q38,45 4,33 Z" fill="#FFFFFF" opacity="0.16"/>
          <circle cx="38" cy="26" r="10.5" fill="#F2F7FF"/>
          <path d="M19,59 C20,45 56,45 57,59 Z" fill="#F2F7FF"/>
          <rect x="26" y="51" width="24" height="13" rx="2" fill="#0B3380" stroke="#9AC2FA" stroke-width="0.9"/>
          <text x="38" y="60.5" font-family="'Courier New', monospace" font-size="9" font-weight="700" fill="#7CE868" text-anchor="middle">&lt;/&gt;</text>
        </g>

        <text x="112" y="32" font-family="'Trebuchet MS', Tahoma, sans-serif" font-size="18.5" font-weight="700" fill="#0A3B8F">
          Josué Iván Molina Romero
        </text>
        <text x="112" y="52" font-family="Tahoma, sans-serif" font-size="12.5" font-weight="700" fill="#215DC6">
          Desarrollador Java y Web  •  El Salvador
        </text>
        <use href="#svFlag" x="364" y="41.5"/>

        <text x="112" y="72" font-family="Tahoma, sans-serif" font-size="11.3" fill="#2D3A4F">
          ¡Bienvenido a mi escritorio de GitHub! Desarrollo aplicaciones en Java, sistemas web, AR/VR e IoT.
        </text>
        <text x="112" y="88" font-family="Tahoma, sans-serif" font-size="11.3" fill="#2D3A4F">
          Enfocado en código limpio, proyectos colaborativos y aprendizaje continuo desde El Salvador.
        </text>

        <g transform="translate(112, 95)" font-family="Tahoma, sans-serif" font-size="9.8" font-weight="700">
          <rect x="0" y="0" width="52" height="16" rx="3" fill="#FFFFFF" stroke="#8EB1E2" stroke-width="0.9"/>
          <text x="26" y="11.3" fill="#184B9E" text-anchor="middle">Java</text>

          <rect x="60" y="0" width="90" height="16" rx="3" fill="#FFFFFF" stroke="#8EB1E2" stroke-width="0.9"/>
          <text x="105" y="11.3" fill="#184B9E" text-anchor="middle">Desarrollo Web</text>

          <rect x="158" y="0" width="84" height="16" rx="3" fill="#FFFFFF" stroke="#8EB1E2" stroke-width="0.9"/>
          <text x="200" y="11.3" fill="#184B9E" text-anchor="middle">AR / Unity VR</text>

          <rect x="250" y="0" width="66" height="16" rx="3" fill="#FFFFFF" stroke="#8EB1E2" stroke-width="0.9"/>
          <text x="283" y="11.3" fill="#184B9E" text-anchor="middle">PHP &amp; IoT</text>

          <rect x="324" y="0" width="84" height="16" rx="3" fill="#E3F5DF" stroke="#62B55A" stroke-width="0.9"/>
          <text x="366" y="11.3" fill="#1E6B1A" text-anchor="middle">El Salvador</text>
        </g>
      </g>

      <!-- ==================== NESTED WINDOWS EXPLORER SUBWINDOW ==================== -->
      <g filter="url(#subWindowShadow)">
        <path d="M440,276 L1145,276 Q1151,276 1151,282 L1151,576 L434,576 L434,282 Q434,276 440,276 Z"
              fill="#1453CE" stroke="#0B3696" stroke-width="1"/>

        <g clip-path="url(#subWinClip)">
          <rect x="434" y="276" width="717" height="24" fill="url(#subTitleBarGrad)"/>
          <rect x="434" y="277" width="717" height="2" fill="#9AC9FF" opacity="0.5"/>
          <g transform="translate(441, 281) scale(0.75)"><use href="#xpFolderMini"/></g>
          <text x="462" y="292" font-family="'Trebuchet MS', Tahoma, sans-serif" font-size="11.5" font-weight="700" fill="#FFFFFF">
            Explorador de Windows — Top Repositorios (C:\\GitHub\\{esc(USERNAME)})
          </text>

          <g transform="translate(1090, 280)">
            <rect x="0" y="0" width="16" height="16" rx="2" fill="url(#capBtnBlue)" stroke="#FFFFFF" stroke-width="0.8"/>
            <rect x="3.5" y="10.5" width="7" height="2" fill="#FFFFFF"/>
          </g>
          <g transform="translate(1109, 280)">
            <rect x="0" y="0" width="16" height="16" rx="2" fill="url(#capBtnBlue)" stroke="#FFFFFF" stroke-width="0.8"/>
            <rect x="3.5" y="3.5" width="9" height="9" fill="none" stroke="#FFFFFF" stroke-width="1.3"/>
            <rect x="3.5" y="3.5" width="9" height="2.2" fill="#FFFFFF"/>
          </g>
          <g transform="translate(1128, 280)">
            <rect x="0" y="0" width="16" height="16" rx="2" fill="url(#capBtnRed)" stroke="#FFFFFF" stroke-width="0.8"/>
            <path d="M4.5,4.5 L11.5,11.5 M11.5,4.5 L4.5,11.5" stroke="#FFFFFF" stroke-width="1.8" stroke-linecap="round"/>
          </g>

          <rect x="437" y="300" width="711" height="273" fill="#FFFFFF"/>

          <!-- Column Headers -->
          <rect x="437" y="300" width="711" height="21" fill="url(#colHeaderGrad)"/>
          <line x1="437" y1="321" x2="1148" y2="321" stroke="#C8C3B0" stroke-width="1"/>
          <g font-family="Tahoma, sans-serif" font-size="10.6" font-weight="700" fill="#3B3A35">
            <text x="451" y="314">Nombre del Repositorio</text>
            <line x1="648" y1="303" x2="648" y2="318" stroke="#C6C1AE" stroke-width="1"/>
            <text x="658" y="314">Tecnología</text>
            <line x1="746" y1="303" x2="746" y2="318" stroke="#C6C1AE" stroke-width="1"/>
            <text x="756" y="314">Descripción</text>
            <line x1="1055" y1="303" x2="1055" y2="318" stroke="#C6C1AE" stroke-width="1"/>
            <text x="1065" y="314">Tipo</text>
          </g>

          <!-- Dynamic Top 5 + Latest Repository Rows -->
{rows_markup}

          <!-- Subwindow Status Bar -->
          <rect x="437" y="553" width="711" height="20" fill="#ECE9D8"/>
          <line x1="437" y1="553" x2="1148" y2="553" stroke="#D2CEB8" stroke-width="1"/>
          <text x="448" y="566.5" font-family="Tahoma, sans-serif" font-size="10.2" fill="#333333">{len(explorer_items)} objetos (Top Repositorios + Reciente • {repos_count} públicos)</text>
          <line x1="1002" y1="555" x2="1002" y2="571" stroke="#C7C2AC" stroke-width="1"/>
          <rect x="1012" y="558" width="12" height="9" rx="1" fill="#6BA4EC" stroke="#2D5A9E" stroke-width="0.9"/>
          <rect x="1015" y="567" width="6" height="2" fill="#6B7280"/>
          <text x="1030" y="566.5" font-family="Tahoma, sans-serif" font-size="10.2" fill="#333333">Mi PC • GitHub</text>
        </g>
      </g>

      <!-- ==================== MAIN WINDOW STATUS BAR ==================== -->
      <rect x="217" y="588" width="950" height="23" fill="#ECE9D8"/>
      <line x1="217" y1="588" x2="1167" y2="588" stroke="#CFCAB4" stroke-width="1"/>
      <text x="228" y="603" font-family="Tahoma, sans-serif" font-size="10.8" fill="#333333">Listo  •  Josué Iván Molina Romero (Desarrollador Java y Web)</text>
      <line x1="980" y1="591" x2="980" y2="608" stroke="#C5C0AA" stroke-width="1"/>
      <use href="#svFlag" x="990" y="593"/>
      <text x="1014" y="603" font-family="Tahoma, sans-serif" font-size="10.8" fill="#333333">El Salvador • Internet</text>
      <g fill="#9E9A87">
        <circle cx="1160" cy="606" r="1.1"/>
        <circle cx="1156" cy="606" r="1.1"/>
        <circle cx="1160" cy="602" r="1.1"/>
        <circle cx="1152" cy="606" r="1.1"/>
        <circle cx="1156" cy="602" r="1.1"/>
        <circle cx="1160" cy="598" r="1.1"/>
      </g>
    </g>
  </g>

  <!-- ========================================================================= -->
  <!-- 4. WINDOWS XP LUNA BLUE TASKBAR (y=640..680)                              -->
  <!-- ========================================================================= -->
  <g>
    <rect x="0" y="640" width="1200" height="40" fill="url(#taskbarGrad)"/>
    <line x1="0" y1="640.5" x2="1200" y2="640.5" stroke="#5EA6FF" stroke-width="1"/>

    <!-- Green "Inicio" Button -->
    <g>
      <path d="M0,640 L108,640 C122,640 128,651 128,660 C128,669 122,680 108,680 L0,680 Z"
            fill="url(#startBtnGrad)" stroke="#175215" stroke-width="0.9"/>
      <path d="M0,641.5 L106,641.5 C117,641.5 123,647.5 123,653 C100,656 30,656 0,654 Z"
            fill="#C7F7AE" opacity="0.32"/>

      <g transform="translate(13, 649) skewX(-9)">
        <path d="M0,1 Q4.5,-1 9,1 L9,9 Q4.5,7 0,9 Z" fill="#F25022" stroke="#9C2607" stroke-width="0.3"/>
        <path d="M10.5,2 Q15,4 19.5,2 L19.5,10 Q15,12 10.5,10 Z" fill="#7FBA00" stroke="#456B00" stroke-width="0.3"/>
        <path d="M0,10.5 Q4.5,8.5 9,10.5 L9,18.5 Q4.5,16.5 0,18.5 Z" fill="#00A4EF" stroke="#005D8F" stroke-width="0.3"/>
        <path d="M10.5,11.5 Q15,13.5 19.5,11.5 L19.5,19.5 Q15,21.5 10.5,19.5 Z" fill="#FFB900" stroke="#9E6F00" stroke-width="0.3"/>
      </g>

      <text x="44" y="666" font-family="'Trebuchet MS', Tahoma, sans-serif" font-size="18.5" font-weight="700"
            font-style="italic" fill="#FFFFFF" filter="url(#startTextShadow)">Inicio</text>
    </g>

    <!-- Quick Launch -->
    <g transform="translate(138, 648)">
      <line x1="0" y1="2" x2="0" y2="22" stroke="#14378D" stroke-width="1"/>
      <line x1="1.2" y1="2" x2="1.2" y2="22" stroke="#4F8DF5" stroke-width="1"/>
      <g transform="translate(10, 4)">
        <rect x="0" y="2" width="16" height="13" rx="1" fill="#F3F7FC" stroke="#1E4B9E" stroke-width="1"/>
        <rect x="1" y="3" width="14" height="3.5" fill="#2A75E6"/>
        <line x1="11" y1="12" x2="17" y2="6" stroke="#E0A122" stroke-width="2" stroke-linecap="round"/>
      </g>
      <g transform="translate(35, 3)">
        <circle cx="9" cy="9" r="8" fill="#2894E8" stroke="#FFFFFF" stroke-width="1"/>
        <ellipse cx="9" cy="9" rx="3.8" ry="8" fill="none" stroke="#B6E1FF" stroke-width="0.9"/>
        <line x1="1" y1="9" x2="17" y2="9" stroke="#B6E1FF" stroke-width="0.9"/>
      </g>
      <line x1="62" y1="2" x2="62" y2="22" stroke="#14378D" stroke-width="1"/>
      <line x1="63.2" y1="2" x2="63.2" y2="22" stroke="#4F8DF5" stroke-width="1"/>
    </g>

    <!-- Open Taskbar Window Buttons -->
    <g transform="translate(210, 646)">
      <rect x="0" y="0" width="246" height="28" rx="3" fill="url(#taskActiveGrad)" stroke="#0E2E80" stroke-width="1"/>
      <line x1="2" y1="1.2" x2="244" y2="1.2" stroke="#12348F" stroke-width="1"/>
      <rect x="9" y="7" width="14" height="14" rx="2" fill="#EBF4FF" stroke="#0C3B9E" stroke-width="0.8"/>
      <rect x="10" y="8" width="12" height="3.5" fill="#1D67DF"/>
      <text x="30" y="18.5" font-family="Tahoma, sans-serif" font-size="11.5" font-weight="700" fill="#FFFFFF">
        Sobre mí - Josué Iván Molina...
      </text>
    </g>

    <g transform="translate(462, 646)">
      <rect x="0" y="0" width="176" height="28" rx="3" fill="url(#taskIdleGrad)" stroke="#1744A6" stroke-width="1"/>
      <line x1="2" y1="1.2" x2="174" y2="1.2" stroke="#7EB8FF" stroke-width="0.9" opacity="0.7"/>
      <g transform="translate(9, 7.5) scale(0.72)"><use href="#xpFolderMini"/></g>
      <text x="30" y="18.5" font-family="Tahoma, sans-serif" font-size="11.5" fill="#FFFFFF">
        Top Repositorios
      </text>
    </g>

    <!-- System Tray & Clock -->
    <g>
      <rect x="1044" y="640" width="156" height="40" fill="url(#trayGrad)"/>
      <line x1="1044" y1="640" x2="1044" y2="680" stroke="#0A3B8F" stroke-width="1.2"/>
      <line x1="1045.5" y1="640" x2="1045.5" y2="680" stroke="#53C1FA" stroke-width="1"/>
      <line x1="1044" y1="640.5" x2="1200" y2="640.5" stroke="#58C4FA" stroke-width="1"/>

      <circle cx="1058" cy="660" r="8" fill="#1E97E8" stroke="#68CAFC" stroke-width="0.9"/>
      <polyline points="1060,656.5 1056,660 1060,663.5" fill="none" stroke="#FFFFFF" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>

      <g transform="translate(1076, 652)">
        <rect x="0" y="4" width="10" height="8" rx="1" fill="#8CE2FF" stroke="#0C458A" stroke-width="0.9"/>
        <rect x="6" y="0" width="10" height="8" rx="1" fill="#B6F0FF" stroke="#0C458A" stroke-width="0.9"/>
      </g>

      <g transform="translate(1100, 653)">
        <polygon points="0,4.5 4,4.5 8.5,1 8.5,13 4,9.5 0,9.5" fill="#E8F4FD" stroke="#0C458A" stroke-width="0.8"/>
        <path d="M11,4 C12.8,5.8 12.8,8.2 11,10" fill="none" stroke="#FFFFFF" stroke-width="1.3" stroke-linecap="round"/>
      </g>

      <g transform="translate(1120, 652)">
        <path d="M7,0 L14,2.8 L14,8 C14,11.8 10.6,14.5 7,16 C3.4,14.5 0,11.8 0,8 L0,2.8 Z" fill="#44C441" stroke="#FFFFFF" stroke-width="0.9"/>
        <polyline points="4,8 6.2,10.2 10.4,5.8" fill="none" stroke="#FFFFFF" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      </g>

      <text x="1167" y="664.5" font-family="Tahoma, sans-serif" font-size="12.5" font-weight="400"
            fill="#FFFFFF" text-anchor="middle">{clock_str}</text>
    </g>
  </g>
</svg>
"""


def build_readme(top_repos: list[dict], latest_extra: dict, stats: dict) -> str:
    """Genera README.md con xp-desktop.svg a ancho completo y tabla clicable de Top Repositorios."""
    items = top_repos[:5] + [latest_extra]
    rows = [
        "| Carpeta | Repositorio | Tecnología | Descripción |",
        "| :--- | :--- | :---: | :--- |",
    ]
    for repo in items:
        rows.append(
            f"| `📁` | [**{repo['full_name']}**]({repo['html_url']}) | `{repo['language']}` | {repo['description']} |"
        )

    table_md = "\n".join(rows)
    return (
        '<div align="center">\n'
        '  <a href="https://github.com">\n'
        '    <img src="./xp-desktop.svg" alt="Escritorio clásico de Windows XP - Perfil de GitHub de Josué Iván Molina Romero (ToteMolina)" width="100%" />\n'
        "  </a>\n"
        "</div>\n\n"
        "### 📁 Explorador Rápido — Top Repositorios\n\n"
        f"{table_md}\n\n"
        '<p align="center">\n'
        '  <a href="https://github.com"><code>[ Inicio (GitHub) ]</code></a> •\n'
        f'  <a href="https://github.com/{USERNAME}?tab=repositories"><code>[ Ver todos mis repositorios ({stats["public_repos"]}) ]</code></a>\n'
        "</p>\n"
    )


def strip_clock(svg_text: str) -> str:
    return re.sub(r">\d{2}:\d{2}</text>", ">--:--</text>", svg_text)


def main() -> None:
    top_repos, latest_extra, stats = fetch_github_data(USERNAME)
    new_svg = build_svg(top_repos, latest_extra, stats)
    new_readme = build_readme(top_repos, latest_extra, stats)

    svg_changed = True
    if SVG_PATH.exists():
        if strip_clock(SVG_PATH.read_text(encoding="utf-8")) == strip_clock(new_svg):
            svg_changed = False

    readme_changed = True
    if README_PATH.exists():
        if README_PATH.read_text(encoding="utf-8") == new_readme:
            readme_changed = False

    if not svg_changed and not readme_changed:
        print("Sin cambios en los repositorios; xp-desktop.svg y README.md se mantienen igual.")
        return

    if svg_changed:
        SVG_PATH.write_text(new_svg, encoding="utf-8", newline="\n")
    if readme_changed:
        README_PATH.write_text(new_readme, encoding="utf-8", newline="\n")

    print(
        f"Actualizado con éxito: xp-desktop.svg y README.md "
        f"(Top {len(top_repos)} + reciente '{latest_extra['name']}', {stats['public_repos']} repos públicos)."
    )


if __name__ == "__main__":
    main()
