#!/usr/bin/env python3
"""
Genera y actualiza automáticamente el escritorio Windows XP en arte ASCII
dentro de README.md usando los repositorios públicos de GitHub.
Sin dependencias externas (solo biblioteca estándar de Python).
"""

from __future__ import annotations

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
README_PATH = ROOT / "README.md"

# Hora de El Salvador (UTC-6, sin horario de verano)
SV_TZ = timezone(timedelta(hours=-6))

# Repositorios de respaldo si la API no responde o aún no hay suficientes repos públicos
FALLBACK_REPOS = [
    {
        "name": "InventarioAR",
        "language": "Java / AR",
        "description": "Inventario Realidad Aum.",
        "html_url": f"https://github.com/{USERNAME}/InventarioAR",
    },
    {
        "name": "PracticaTPI",
        "language": "Web / Java",
        "description": "Prácticas Técnicas Prog.",
        "html_url": f"https://github.com/{USERNAME}/PracticaTPI",
    },
    {
        "name": USERNAME,
        "language": "ASCII / XP",
        "description": "Perfil GitHub Windows XP",
        "html_url": f"https://github.com/{USERNAME}/{USERNAME}",
    },
]


def clean_monospace(text: str | None, fallback: str = "") -> str:
    """Elimina emojis, caracteres de doble ancho y saltos de línea para mantener alineación exacta."""
    if not text:
        return fallback
    normalized = unicodedata.normalize("NFC", text)
    chars: list[str] = []
    for ch in normalized:
        # Solo caracteres imprimibles del plano básico (BMP) con ancho de 1 celda
        if ord(ch) > 0xFFFF:
            continue
        cat = unicodedata.category(ch)
        if cat.startswith(("C", "M")):
            continue
        if unicodedata.east_asian_width(ch) in ("W", "F"):
            continue
        chars.append(ch)
    cleaned = re.sub(r"\s+", " ", "".join(chars)).strip()
    return cleaned or fallback


def fit(text: str, width: int) -> str:
    """Ajusta un texto exactamente a `width` caracteres, truncando con '..' si excede."""
    if len(text) <= width:
        return text.ljust(width)
    if width <= 2:
        return text[:width]
    return text[: width - 2].rstrip() + ".."


def center_fit(text: str, width: int) -> str:
    """Centra un texto dentro de exactamente `width` caracteres."""
    if len(text) > width:
        text = text[: width - 2].rstrip() + ".."
    return text.center(width)


def fetch_repos(username: str) -> tuple[list[dict], int]:
    """Obtiene los repositorios públicos más recientes desde la API de GitHub."""
    url = (
        f"https://api.github.com/users/{username}/repos"
        "?type=owner&sort=pushed&direction=desc&per_page=100"
    )
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{username}-xp-desktop-updater",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"[aviso] No se pudo consultar la API de GitHub ({exc}); usando respaldo.")
        return FALLBACK_REPOS, len(FALLBACK_REPOS)

    public_own = [r for r in data if not r.get("private") and not r.get("fork")]
    total_public = len(public_own)

    # Priorizar repos de proyectos (excluyendo el repo especial de perfil al inicio)
    project_repos = [
        r for r in public_own if r.get("name", "").lower() != username.lower()
    ]
    profile_repo = [
        r for r in public_own if r.get("name", "").lower() == username.lower()
    ]

    ordered = project_repos + profile_repo
    if not ordered:
        return FALLBACK_REPOS, len(FALLBACK_REPOS)

    parsed: list[dict] = []
    for r in ordered:
        parsed.append(
            {
                "name": clean_monospace(r.get("name"), "Repo"),
                "language": clean_monospace(r.get("language"), "GitHub"),
                "description": clean_monospace(
                    r.get("description"), "Proyecto en GitHub"
                ),
                "html_url": r.get("html_url")
                or f"https://github.com/{username}/{r.get('name', '')}",
            }
        )
    return parsed, total_public


def build_readme(repos: list[dict], total_public: int) -> str:
    """Construye el README.md completo con escritorio Windows XP ASCII (92 cols exactas)."""
    # Tomar hasta 3 repos principales + fila "Mis Repos" (o 4 repos si hay 4 o más)
    top_repos = repos[:4]
    while len(top_repos) < 4:
        if len(top_repos) == 3:
            top_repos.append(
                {
                    "name": "Mis Repos",
                    "language": "GitHub",
                    "description": f"github.com/{USERNAME}",
                    "html_url": f"https://github.com/{USERNAME}?tab=repositories",
                }
            )
        else:
            top_repos.append(
                {
                    "name": "Nuevo Repo",
                    "language": "Próximo",
                    "description": "Espacio para proyecto",
                    "html_url": f"https://github.com/{USERNAME}?tab=repositories",
                }
            )

    # Etiquetas de los 2 accesos directos del escritorio izquierdo (19 chars centrados)
    shortcut_1 = center_fit(top_repos[0]["name"], 19)
    shortcut_2 = center_fit(top_repos[1]["name"], 19)

    # Filas del Explorador de Windows (60 chars internos: 20 + │ + 12 + │ + 26)
    explorer_rows: list[str] = []
    for idx, repo in enumerate(top_repos):
        prefix = " > [D] " if idx == 0 else "   [D] "
        col_name = prefix + fit(repo["name"], 12) + " "
        col_tech = " " + fit(repo["language"], 10) + " "
        col_desc = " " + fit(repo["description"], 24) + " "
        explorer_rows.append(f"│{col_name}│{col_tech}│{col_desc}│")

    # Barra de estado del Explorador (60 chars internos)
    footer_left = f" {len(top_repos)} objetos ({total_public} repos públicos)"
    footer_right = "Mi PC/GitHub  "
    spacer = max(1, 60 - len(footer_left) - len(footer_right))
    explorer_footer = f"│{fit(footer_left, 60 - len(footer_right) - spacer)}{' ' * spacer}{footer_right}│"
    if len(explorer_footer) != 62:
        explorer_footer = f"│{fit(footer_left, 45)} Mi PC/GitHub │"

    # Reloj actual en hora de El Salvador (HH:MM)
    clock_str = datetime.now(SV_TZ).strftime("%H:%M")

    ascii_lines = [
        "╔══════════════════════════════════════════════════════════════════════════════════════════╗",
        "║       .--.            ┌────────────────────────────────────────────────────────────────┐ ║",
        "║    .-(    ).          │ [■] Sobre mí - Josué Iván Molina Romero            [_] [□] [X] │ ║",
        "║   (___.__)__)         ├────────────────────────────────────────────────────────────────┤ ║",
        "║                       │ Archivo  Edición  Ver  Favoritos  Herramientas  Ayuda    [WIN] │ ║",
        "║      ______           ├────────────────────────────────────────────────────────────────┤ ║",
        f"║     |      |_____     │ Dirección: [ {fit(f'C:\\GitHub\\{USERNAME}\\Sobre_Mi', 38)} ]  [-> Ir] │ ║",
        "║     |____________|    ├────────────────────────────────────────────────────────────────┤ ║",
        "║    Mis Repositorios   │  ┌─────────┐  Josué Iván Molina Romero (@ToteMolina)           │ ║",
        "║                       │  │   ___   │  Desarrollador Java y Web  |  El Salvador [SV]    │ ║",
        "║      ______           │  │  (o o)  │  -----------------------------------------------  │ ║",
        "║     |      |_____     │  │  [</>]  │  Apasionado por crear aplicaciones en Java y      │ ║",
        "║     |[^]_________|    │  └─────────┘  soluciones web modernas con código limpio.       │ ║",
        f"║  {shortcut_1}  │  Stack: [Java] [HTML/CSS/JS] [Web] [SQL] [Git & GitHub]        │ ║",
        "║                       │                                                                │ ║",
        "║      ______           │ ┌─ Explorador de Windows - Mis Repositorios ──────[_][□][X]──┐ │ ║",
        "║     |      |_____     │ │ Repositorio        │ Tech       │ Descripción              │ │ ║",
        "║     |[^]_________|    │ ├────────────────────┼────────────┼──────────────────────────┤ │ ║",
        f"║  {shortcut_2}  │ {explorer_rows[0]} │ ║",
        f"║                       │ {explorer_rows[1]} │ ║",
        f"║    ___...-------...   │ {explorer_rows[2]} │ ║",
        f"║  .'    .-.         '. │ {explorer_rows[3]} │ ║",
        "║ /     |///|           │ ├────────────────────┴────────────┴──────────────────────────┤ │ ║",
        f"║       |___|           │ {explorer_footer} │ ║",
        "║      Papelera         │ └────────────────────────────────────────────────────────────┘ │ ║",
        "║  ~~~~~~~~~~~~~~~~~~~  ├────────────────────────────────────────────────────────────────┤ ║",
        "║  :::::::::::::::::::  │ Listo | Desarrollador Java y Web - El Salvador      [Internet] │ ║",
        "║  :::::::::::::::::::  └────────────────────────────────────────────────────────────────┘ ║",
        "╠════════════╦═══════════════════════════╦════════════════════╦════════════════════════════╣",
        f"║ [+] Inicio ║ [■] Sobre mí - Josué I... ║ [D] Mis Repos...   ║ < [NET] [VOL] [OK]  {clock_str}  ║",
        "╚════════════╩═══════════════════════════╩════════════════════╩════════════════════════════╝",
    ]

    # Autoverificación estricta de ancho exacto (92 columnas)
    for idx, line in enumerate(ascii_lines, 1):
        if len(line) != 92:
            raise ValueError(f"Línea {idx} mide {len(line)} chars (esperado 92): {line}")

    # Enlaces clicables debajo del escritorio ASCII
    quick_links = [f'  <a href="https://github.com"><code>[ Inicio (GitHub) ]</code></a> •']
    seen_urls: set[str] = set()
    for repo in top_repos:
        url = repo["html_url"]
        if url in seen_urls or url.endswith("?tab=repositories"):
            continue
        seen_urls.add(url)
        quick_links.append(
            f'  <a href="{url}"><code>[ {repo["name"]} ]</code></a> •'
        )
    quick_links.append(
        f'  <a href="https://github.com/{USERNAME}?tab=repositories"><code>[ Mis Repositorios ]</code></a>'
    )

    body = "\n".join(ascii_lines)
    links_html = "\n".join(quick_links)
    return f"```text\n{body}\n```\n\n<p align=\"center\">\n{links_html}\n</p>\n"


def strip_clock(content: str) -> str:
    """Ignora solo la hora del reloj al comparar para evitar commits vacíos cada 6h."""
    return re.sub(r"\[OK\]\s+\d{2}:\d{2}\s+║", "[OK]  --:--  ║", content)


def main() -> None:
    repos, total_public = fetch_repos(USERNAME)
    content = build_readme(repos, total_public)
    if README_PATH.exists():
        current = README_PATH.read_text(encoding="utf-8")
        if strip_clock(current) == strip_clock(content):
            print("Sin cambios en los repositorios; README.md se mantiene igual.")
            return
    README_PATH.write_text(content, encoding="utf-8", newline="\n")
    print(f"README.md actualizado con éxito ({total_public} repos públicos encontrados).")


if __name__ == "__main__":
    main()
