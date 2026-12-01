#!/usr/bin/env python3
"""
Genera y actualiza automáticamente el escritorio clásico de Windows XP en arte ASCII
detallado dentro de README.md, combinando los Top Repositorios fijados con los
repositorios públicos más recientes y estadísticas en vivo desde la API de GitHub.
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

# Hora oficial de El Salvador (UTC-6)
SV_TZ = timezone(timedelta(hours=-6))

# Top Repositorios principales (incluye proyectos colaborativos/organizaciones y propios)
TOP_REPOS_CONFIG = [
    {
        "full_name": "sistemaegresadosues-sebt/sebt-fmo",
        "name": "sebt-fmo",
        "language": "Web",
        "short_desc": "Egresados UES-FMO",
        "description": "Sistema de Egresados UES-FMO",
        "visibility": "Org",
    },
    {
        "full_name": "ToteMolina/InventarioAR",
        "name": "InventarioAR",
        "language": "Java",
        "short_desc": "Inventario en AR",
        "description": "Sistema de inventario con Realidad Aumentada",
        "visibility": "Público",
    },
    {
        "full_name": "fatimarqz9/VirooUnityProject",
        "name": "VirooUnityProject",
        "language": "C#",
        "short_desc": "Proyecto VR Unity",
        "description": "Proyecto de Realidad Virtual en Unity (VIROO)",
        "visibility": "Colab",
    },
    {
        "full_name": "NathanaelPerez02/Finca-Inteligente-IoT",
        "name": "Finca-Inteligente-IoT",
        "language": "PHP",
        "short_desc": "Monitoreo IoT",
        "description": "Sistema de monitoreo agrícola y control de acceso IoT",
        "visibility": "Colab",
    },
    {
        "full_name": "SrCroy/appTrace",
        "name": "appTrace",
        "language": "Java",
        "short_desc": "Trazabilidad Java",
        "description": "Aplicación de trazabilidad desarrollada en Java",
        "visibility": "Colab",
    },
]

# Descripciones amigables cuando un repo propio no tiene descripción en GitHub
CUSTOM_DESCRIPTIONS = {
    "InventarioAR": "Sistema de inventario con Realidad Aumentada",
    "PracticaTPI": "Prácticas web TPI (HTML)",
    "PracticaGrupo": "Práctica grupal TPI (HTML)",
    "ToteMolina": "Perfil GitHub estilo Windows XP",
    "mr22085_semana_sistemas_2025_tpi": "Semana de Sistemas 2025 (TPI)",
}


def clean_monospace(text: str | None, fallback: str = "") -> str:
    """Limpia emojis y caracteres de doble ancho para garantizar alineación exacta."""
    if not text:
        return fallback
    normalized = unicodedata.normalize("NFC", text)
    chars: list[str] = []
    for ch in normalized:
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


def api_get(url: str) -> dict | list | None:
    """Realiza una petición GET a la API de GitHub con manejo seguro de errores."""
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


def fetch_github_data(username: str) -> tuple[list[dict], dict | None, dict]:
    """
    Obtiene:
      1. Metadatos actualizados de los 5 Top Repositorios.
      2. El repositorio público más reciente de `username` que no esté ya en los Top 5.
      3. Estadísticas del perfil (repos públicos, seguidores).
    """
    # 1. Enriquecer Top Repositorios desde la API (manteniendo fallback si alguno es privado)
    top_repos: list[dict] = []
    top_names_lower: set[str] = set()
    for cfg in TOP_REPOS_CONFIG:
        full_name = cfg["full_name"]
        top_names_lower.add(cfg["name"].lower())
        data = api_get(f"https://api.github.com/repos/{full_name}")
        if isinstance(data, dict) and data.get("name"):
            name = clean_monospace(data.get("name"), cfg["name"])
            lang = clean_monospace(data.get("language"), cfg["language"])
            raw_desc = clean_monospace(data.get("description"), "")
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
                "short_desc": cfg["short_desc"],
                "description": desc,
                "html_url": url,
                "visibility": cfg["visibility"],
            }
        )

    # 2. Repositorios públicos del usuario (incluyendo forks como PracticaTPI)
    user_repos_raw = api_get(
        f"https://api.github.com/users/{username}/repos"
        "?type=owner&sort=pushed&direction=desc&per_page=100"
    )
    latest_extra: dict | None = None
    total_public = 5
    if isinstance(user_repos_raw, list):
        public_repos = [r for r in user_repos_raw if not r.get("private")]
        total_public = len(public_repos)
        # Preferir repos nuevos/recientes que no sean el perfil ni estén ya en Top 5
        for r in public_repos:
            rname = clean_monospace(r.get("name"), "")
            if not rname or rname.lower() in top_names_lower or rname.lower() == username.lower():
                continue
            lang = clean_monospace(r.get("language"), "Web" if "tpi" in rname.lower() else "GitHub")
            desc = clean_monospace(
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
            "description": "Prácticas web TPI (HTML)",
            "html_url": f"https://github.com/{username}/PracticaTPI",
            "visibility": "Público",
        }

    # 3. Perfil del usuario (seguidores / repos)
    profile_raw = api_get(f"https://api.github.com/users/{username}")
    stats = {
        "public_repos": total_public,
        "followers": 1,
    }
    if isinstance(profile_raw, dict):
        if isinstance(profile_raw.get("public_repos"), int):
            stats["public_repos"] = profile_raw["public_repos"]
        if isinstance(profile_raw.get("followers"), int):
            stats["followers"] = profile_raw["followers"]

    return top_repos, latest_extra, stats


def build_readme(top_repos: list[dict], latest_extra: dict, stats: dict) -> str:
    """
    Construye el escritorio Windows XP Luna Blue en arte ASCII/CP437 de 98 columnas exactas.
    Ancho total = 98:
      Col 0:       '║' (1)
      Cols 1..20:  Escritorio izquierdo (20 chars)
      Cols 21..95: Ventana principal Windows XP (75 chars: '┌' + 73 + '┐')
      Col 96:      ' ' (1)
      Col 97:      '║' (1)
      Total = 1 + 20 + 75 + 1 + 1 = 98
    Interior ventana (73 chars):
      Panel lateral azul XP (20 chars) + '│' (1) + Panel derecho (52 chars) = 73
    """
    explorer_items = top_repos[:5] + [latest_extra]

    # Filas del Explorador dentro del panel derecho (50 chars de ancho total: '┌' + 48 + '┐')
    # Columnas internas (48 chars): Nombre (18) + '│' (1) + Tech (7) + '│' (1) + Desc (21) = 48
    explorer_rows: list[str] = []
    for idx, repo in enumerate(explorer_items):
        marker = "► " if idx == 0 else "  "
        c_name = marker + fit(repo["name"], 15) + " "
        c_tech = " " + fit(repo["language"], 5) + " "
        c_desc = " " + fit(repo.get("short_desc") or repo["description"], 19) + " "
        row_str = f"│{c_name}│{c_tech}│{c_desc}│"
        assert len(row_str) == 50, f"Fila explorador inválida ({len(row_str)}): {row_str}"
        explorer_rows.append(row_str)

    # Accesos directos del escritorio izquierdo (18 chars centrados + 1 espacio por lado = 20)
    sc_1 = " " + center_fit("Mis Repositorios", 18) + " "
    sc_2 = " " + center_fit("InventarioAR", 18) + " "
    sc_3 = " " + center_fit("sebt-fmo", 18) + " "
    sc_4 = " " + center_fit(latest_extra["name"], 18) + " "

    # Estadísticas en el panel lateral izquierdo (20 chars internos: ' ░ ' + 16 + ' ')
    repos_stat = fit(f"Repos pub.: {stats['public_repos']}", 16)
    top_stat = fit(f"Top Proy.:  {len(top_repos)}", 16)
    foll_stat = fit(f"Seguidores: {stats['followers']}", 16)

    # Reloj actual en El Salvador (UTC-6)
    clock_str = datetime.now(SV_TZ).strftime("%H:%M")

    # Barra de estado del explorador (48 chars internos)
    exp_left = f" {len(explorer_items)} objetos (Top + Reciente)"
    exp_right = "Mi PC/GitHub "
    exp_sp = max(1, 48 - len(exp_left) - len(exp_right))
    exp_footer = f"│{fit(exp_left, 48 - len(exp_right) - exp_sp)}{' ' * exp_sp}{exp_right}│"

    # Dirección (73 chars internos de la ventana)
    addr_path = fit(f"C:\\GitHub\\{USERNAME}\\Sobre_Mi", 42)

    ascii_lines = [
        "╔════════════════════════════════════════════════════════════════════════════════════════════════╗",
        "║   ░░▒▒▓▒▒░░        ┌─────────────────────────────────────────────────────────────────────────┐ ║",
        "║ ░▒▓▓█████▓▓▒░      │▓▓ [■] Sobre mí - Josué Iván Molina Romero ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓ [_][□][X] ▓▓│ ║",
        "║  ░▒▒▓▓▓▓▓▒▒░       ├─────────────────────────────────────────────────────────────────────────┤ ║",
        "║      ▄▄▄▄          │ Archivo  Edición  Ver  Favoritos  Herramientas  Ayuda              [▀▄] │ ║",
        "║     █░░░░█▄▄▄▄     ├─────────────────────────────────────────────────────────────────────────┤ ║",
        "║     █░░░░░░░░░█    │ [◄ Atrás] [►] [▲] │ [?] Búsqueda  [█] Carpetas  [≡] Vistas   ░░ Windows │ ║",
        "║     ▀█████████▀    ├─────────────────────────────────────────────────────────────────────────┤ ║",
        f"║{sc_1}│ Dirección │ [█] {addr_path} [▼] │ [► Ir] │ ║",
        "║      ▄▄▄▄          ├────────────────────┬────────────────────────────────────────────────────┤ ║",
        "║     █░░░░█▄▄▄▄     │░▓▓ Perfil ▓▓▓▓▓ [▲]│     ▀█▀ █▀█ ▀█▀ █▀▀   █▄█ █▀█ █   ▀█▀ █▄ █ █▀█     │ ║",
        "║     █[^]░░░░░░█    │░ Josué Iván Molina │      █  █ █  █  █▀▀   █ █ █ █ █    █  █ ▀█ █▀█     │ ║",
        "║     ▀█████████▀    │░ @ToteMolina       │      ▀  ▀▀▀  ▀  ▀▀▀   ▀ ▀ ▀▀▀ ▀▀▀ ▀▀▀ ▀  ▀ ▀ ▀     │ ║",
        f"║{sc_2}│░ Java & Web Dev    │  ────────────────────────────────────────────────  │ ║",
        "║      ▄▄▄▄          │░ [SV] El Salvador  │  Josué Iván Molina Romero • Java & Web Developer   │ ║",
        "║     █░░░░█▄▄▄▄     │░ (o) En línea      │  El Salvador [SV] • Apps Java, Web, AR, VR e IoT   │ ║",
        "║     █[^]░░░░░░█    │░───────────────────│  [Java] [Web/PHP] [C#/Unity] [SQL] [Git & GitHub]  │ ║",
        "║     ▀█████████▀    │░▓▓ Stack Tech ▓ [▲]│                                                    │ ║",
        f"║{sc_3}│░ + Java / Backend  │ ┌▓▓ [█] Explorador - Top Repositorios ▓ [_][□][X]┐ │ ║",
        "║      ▄▄▄▄          │░ + HTML / CSS / JS │ │ Proyecto         │ Tech  │ Descripción         │ │ ║",
        "║     █░░░░█▄▄▄▄     │░ + PHP / MySQL     │ ├──────────────────┼───────┼─────────────────────┤ │ ║",
        f"║     █[^]░░░░░░█    │░ + C# / Unity / VR │ {explorer_rows[0]} │ ║",
        f"║     ▀█████████▀    │░ + AR / IoT / Git  │ {explorer_rows[1]} │ ║",
        f"║{sc_4}│░───────────────────│ {explorer_rows[2]} │ ║",
        f"║    ░░░░▒▒▒▓▓▓▄▄▄   │░▓▓ GitHub Live  [▲]│ {explorer_rows[3]} │ ║",
        f"║  ░▒▒▓▓██  ╔═══╗ ██ │░ {repos_stat}  │ {explorer_rows[4]} │ ║",
        f"║ ▒▓▓█████  ║///║ ██ │░ {top_stat}  │ {explorer_rows[5]} │ ║",
        f"║ ▓███████  ╚═══╝ ██ │░ {foll_stat}  │ ├──────────────────┴───────┴─────────────────────┤ │ ║",
        f"║ ▓███ Papelera ████ │░ Tema: XP Luna     │ {exp_footer} │ ║",
        "║ ▓█████████████████ │░ Vista: Detalles   │ └────────────────────────────────────────────────┘ │ ║",
        "║ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓ ├────────────────────┴────────────────────────────────────────────────────┤ ║",
        "║ ▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒ │ Listo • Josué Iván Molina Romero (@ToteMolina)    [SV] Internet • 100%  │ ║",
        "║ ░░░░░░░░░░░░░░░░░░ └─────────────────────────────────────────────────────────────────────────┘ ║",
        "╠════════════════╦═══════════════════════════════╦══════════════════════╦════════════════════════╣",
        f"║▓▓ [▀▄] Inicio ▓║ [■] Sobre mí - Josué Iván...  ║ [█] Top Repositorios ║ ◄ [NET][VOL][OK] {clock_str} ║",
        "╚════════════════╩═══════════════════════════════╩══════════════════════╩════════════════════════╝",
    ]

    # Autoverificación estricta de ancho exacto (98 columnas) y bordes verticales
    for idx, line in enumerate(ascii_lines, 1):
        if len(line) != 98:
            raise ValueError(f"Línea {idx} mide {len(line)} chars (esperado 98): {line}")

    # Sección clicable debajo del escritorio con enlaces directos a los Top Repositorios
    table_rows = [
        "| Carpeta | Repositorio | Tecnología | Descripción |",
        "| :--- | :--- | :---: | :--- |",
    ]
    for repo in explorer_items:
        table_rows.append(
            f"| `[DIR]` | [**{repo['full_name']}**]({repo['html_url']}) | `{repo['language']}` | {repo['description']} |"
        )

    quick_dock = (
        '<p align="center">\n'
        '  <a href="https://github.com"><code>[ Inicio (GitHub) ]</code></a> •\n'
        f'  <a href="https://github.com/{USERNAME}?tab=repositories"><code>[ Todos mis Repositorios ({stats["public_repos"]}) ]</code></a> •\n'
        '  <a href="https://github.com/ToteMolina/InventarioAR"><code>[ InventarioAR ]</code></a> •\n'
        '  <a href="https://github.com/sistemaegresadosues-sebt/sebt-fmo"><code>[ sebt-fmo ]</code></a>\n'
        "</p>"
    )

    body = "\n".join(ascii_lines)
    table_md = "\n".join(table_rows)

    return (
        f"```text\n{body}\n```\n\n"
        f"{quick_dock}\n\n"
        "### Explorador Rápido — Top Repositorios\n\n"
        f"{table_md}\n"
    )


def strip_clock(content: str) -> str:
    """Ignora solo la hora del reloj al comparar para evitar commits vacíos cada 6h."""
    return re.sub(r"\[OK\]\s+\d{2}:\d{2}\s+║", "[OK] --:-- ║", content)


def main() -> None:
    top_repos, latest_extra, stats = fetch_github_data(USERNAME)
    content = build_readme(top_repos, latest_extra, stats)
    if README_PATH.exists():
        current = README_PATH.read_text(encoding="utf-8")
        if strip_clock(current) == strip_clock(content):
            print("Sin cambios en los repositorios; README.md se mantiene igual.")
            return
    README_PATH.write_text(content, encoding="utf-8", newline="\n")
    print(
        f"README.md actualizado con éxito "
        f"(Top {len(top_repos)} + reciente '{latest_extra['name']}', {stats['public_repos']} repos públicos)."
    )


if __name__ == "__main__":
    main()
