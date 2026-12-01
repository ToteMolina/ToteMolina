#!/usr/bin/env python3
"""
Genera y actualiza automáticamente el escritorio clásico de Windows XP en arte
100% ASCII / texto (118 columnas exactas, sin imágenes ni SVG) dentro de README.md,
combinando los 5 Top Repositorios, el repositorio público más reciente y estadísticas
en vivo desde la API de GitHub.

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

# Top 5 Repositorios principales (organización/colaborativos y propios)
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
        "visibility": "Pub",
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

CUSTOM_DESCRIPTIONS = {
    "InventarioAR": "Sistema de inventario con Realidad Aumentada",
    "PracticaTPI": "Prácticas web para Técnicas de Programación",
    "PracticaGrupo": "Práctica grupal web de TPI (HTML)",
    "ToteMolina": "Perfil de GitHub estilo Windows XP en ASCII",
    "mr22085_semana_sistemas_2025_tpi": "Semana de Sistemas 2025 (TPI)",
}

CUSTOM_SHORT_DESC = {
    "InventarioAR": "Inventario en AR",
    "PracticaTPI": "Prácticas Web TPI",
    "PracticaGrupo": "Práctica Grupal TPI",
    "ToteMolina": "Perfil XP ASCII",
    "mr22085_semana_sistemas_2025_tpi": "Semana Sistemas 2025",
}


def clean_monospace(text: str | None, fallback: str = "") -> str:
    """Limpia emojis y caracteres de doble ancho para garantizar alineación perfecta."""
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
    """Ajusta un texto exactamente a `width` caracteres."""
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
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-xp-ascii-updater",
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
    """Obtiene los 5 Top Repositorios, el repo público más reciente y estadísticas."""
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
            rname = clean_monospace(r.get("name"), "")
            if not rname or rname.lower() in top_names_lower or rname.lower() == username.lower():
                continue
            lang = clean_monospace(r.get("language"), "HTML" if "tpi" in rname.lower() else "GitHub")
            desc = clean_monospace(
                r.get("description"),
                CUSTOM_DESCRIPTIONS.get(rname, "Proyecto reciente en GitHub"),
            )
            short_desc = CUSTOM_SHORT_DESC.get(rname, desc)
            latest_extra = {
                "full_name": r.get("full_name") or f"{username}/{rname}",
                "name": rname,
                "language": lang,
                "short_desc": short_desc,
                "description": desc,
                "html_url": r.get("html_url") or f"https://github.com/{username}/{rname}",
                "visibility": "Nuevo",
            }
            break

    if latest_extra is None:
        latest_extra = {
            "full_name": f"{username}/PracticaTPI",
            "name": "PracticaTPI",
            "language": "HTML",
            "short_desc": "Prácticas Web TPI",
            "description": "Prácticas web para Técnicas de Programación",
            "html_url": f"https://github.com/{username}/PracticaTPI",
            "visibility": "Pub",
        }

    profile_raw = api_get(f"https://api.github.com/users/{username}")
    stats = {"public_repos": total_public, "followers": 1}
    if isinstance(profile_raw, dict):
        if isinstance(profile_raw.get("public_repos"), int):
            stats["public_repos"] = profile_raw["public_repos"]
        if isinstance(profile_raw.get("followers"), int):
            stats["followers"] = profile_raw["followers"]

    return top_repos, latest_extra, stats


def build_readme(top_repos: list[dict], latest_extra: dict, stats: dict) -> str:
    """
    Escritorio Windows XP 100% ASCII de 118 columnas exactas (ancho completo en GitHub).
    Estructura horizontal (118 chars):
      Col 0:        '║' (1)
      Cols 1..20:   Escritorio izquierdo Bliss + iconos XP (20 chars)
      Cols 21..115: Ventana abierta Windows XP (95 chars: '┌' + 93 internos + '┐')
      Col 116:      ' ' (1)
      Col 117:      '║' (1)
      Total = 1 + 20 + 95 + 1 + 1 = 118
    Interior de ventana (93 chars):
      Panel lateral de tareas XP (23 chars) + '│' (1) + Panel derecho (69 chars) = 93
    Subventana Explorador dentro del panel derecho (67 chars: '┌' + 65 internos + '┐'):
      Col 1 Nombre (24) + '│' (1) + Col 2 Tech (8) + '│' (1) + Col 3 Desc (23) + '│' (1) + Col 4 Tipo (7) = 65
    """
    explorer_items = top_repos[:5] + [latest_extra]

    # Filas del Explorador (67 chars totales: '│' + 65 + '│')
    explorer_rows: list[str] = []
    for idx, repo in enumerate(explorer_items):
        marker = "> " if idx == 0 else "  "
        c_name = marker + fit(repo["name"], 21) + " "
        c_tech = " " + fit(repo["language"], 6) + " "
        c_desc = " " + fit(repo.get("short_desc") or repo["description"], 21) + " "
        c_type = " " + fit(repo["visibility"], 5) + " "
        row = f"│{c_name}│{c_tech}│{c_desc}│{c_type}│"
        assert len(row) == 67, f"Fila explorador mide {len(row)}: {row}"
        explorer_rows.append(row)

    # Accesos directos del escritorio izquierdo (18 chars centrados + 1 espacio por lado = 20)
    sc_1 = " " + center_fit("Mis Repositorios", 18) + " "
    sc_2 = " " + center_fit("InventarioAR", 18) + " "
    sc_3 = " " + center_fit("sebt-fmo", 18) + " "
    sc_4 = " " + center_fit(latest_extra["name"], 18) + " "

    # Estadísticas en el panel lateral izquierdo (19 chars internos dentro de caja de 21)
    stat_repos = fit(f"Repos pub.: {stats['public_repos']}", 17)
    stat_top = fit(f"Top Proy.:  {len(top_repos)}", 17)
    stat_foll = fit(f"Seguidores: {stats['followers']}", 17)

    # Dirección (93 chars internos de la ventana)
    addr = fit(f"C:\\GitHub\\{USERNAME}\\Sobre_Mi", 61)

    # Barra de estado de la subventana Explorador (65 chars internos)
    exp_l = f" {len(explorer_items)} objetos (Top Repositorios + Reciente • {stats['public_repos']} pub.)"
    exp_r = "Mi PC / GitHub "
    exp_sp = max(1, 65 - len(exp_l) - len(exp_r))
    exp_footer = f"│{fit(exp_l, 65 - len(exp_r) - exp_sp)}{' ' * exp_sp}{exp_r}│"

    # Reloj actual en El Salvador (UTC-6)
    clock_str = datetime.now(SV_TZ).strftime("%H:%M")

    ascii_lines = [
        "╔════════════════════════════════════════════════════════════════════════════════════════════════════════════════════╗",
        "║      .-~~~-.       ┌═════════════════════════════════════════════════════════════════════════════════════════════┐ ║",
        "║   .-(       ).     ║ [XP] Sobre mí - Josué Iván Molina Romero                                       [_] [□] [X]  ║ ║",
        "║  (___.___.___)     ╞═════════════════════════════════════════════════════════════════════════════════════════════╡ ║",
        "║                    │ Archivo   Edición   Ver   Favoritos   Herramientas   Ayuda                          [+|+]   │ ║",
        "║     .----.         ├─────────────────────────────────────────────────────────────────────────────────────────────┤ ║",
        "║     |    |______   │ (<-) Atrás v  (->)  [^] Subir  |  (Q) Búsqueda   [=] Carpetas   [::] Vistas   | Windows XP  │ ║",
        "║     |           |  ├─────────────────────────────────────────────────────────────────────────────────────────────┤ ║",
        f"║     '-----------'  │ Dirección | [D] {addr} [v] | [-> Ir] │ ║",
        f"║{sc_1}├───────────────────────┬─────────────────────────────────────────────────────────────────────┤ ║",
        "║     .----.         │ ┌─ Perfil ────────(^)┐│    __        ___           _                         __  ______     │ ║",
        "║     |    |______   │ │ Josué Iván Molina  ││    \\ \\      / (_)_ __   __| | _____      _____       \\ \\/ /  _ \\    │ ║",
        "║     |[/>]       |  │ │ @ToteMolina        ││     \\ \\ /\\ / /| | '_ \\ / _` |/ _ \\ \\ /\\ / / __|       \\  /| |_) |   │ ║",
        "║     '-----------'  │ │ Java & Web Dev     ││      \\ V  V / | | | | | (_| | (_) \\ V  V /\\__ \\       /  \\|  __/    │ ║",
        f"║{sc_2}│ │ [SV] El Salvador   ││       \\_/\\_/  |_|_| |_|\\__,_|\\___/ \\_/\\_/ |___/      /_/\\_\\_|       │ ║",
        "║     .----.         │ │ (o) En línea       ││  ─────────────────────────────────────────────────────────────────  │ ║",
        "║     |    |______   │ └────────────────────┘│  Josué Iván Molina Romero (@ToteMolina) • El Salvador [SV]          │ ║",
        "║     |[/>]       |  │ ┌─ Tecnologías ───(^)┐│  Desarrollador Java y Web • Aplicaciones Java, Web, AR, VR e IoT    │ ║",
        "║     '-----------'  │ │ > Java / Backend   ││  Stack: [Java] [HTML/CSS/JS] [PHP] [C# / Unity] [SQL] [Git/Actions] │ ║",
        f"║{sc_3}│ │ > HTML5 / CSS3 / JS││                                                                     │ ║",
        "║     .----.         │ │ > PHP / MySQL / IoT││ ┌══ [D] Explorador de Windows - Top Repositorios ═════ [_][□][X] ═┐ │ ║",
        "║     |    |______   │ │ > C# / Unity VR/AR ││ │ Nombre del Repositorio │ Tech   │ Descripción           │ Tipo  │ │ ║",
        "║     |[/>]       |  │ │ > Git & GitHub     ││ ├────────────────────────┼────────┼───────────────────────┼───────┤ │ ║",
        f"║     '-----------'  │ └────────────────────┘│ {explorer_rows[0]} │ ║",
        f"║{sc_4}│ ┌─ GitHub Live ───(^)┐│ {explorer_rows[1]} │ ║",
        f"║                    │ │ {stat_repos}  ││ {explorer_rows[2]} │ ║",
        f"║   .---'''''''---.  │ │ {stat_top}  ││ {explorer_rows[3]} │ ║",
        f"║ .'   .-------.   '.│ │ {stat_foll}  ││ {explorer_rows[4]} │ ║",
        f"║/    | \\  |  / |   \\│ │ Sync: Actions 6h   ││ {explorer_rows[5]} │ ║",
        "║     |  \\ | /  |    │ └────────────────────┘│ ├────────────────────────┴────────┴───────────────────────┴───────┤ │ ║",
        f"║     '---------'    │  Windows XP Luna Blue │ {exp_footer} │ ║",
        "║      Papelera      │  Escritorio v2.0      │ └─────────────────────────────────────────────────────────────────┘ │ ║",
        "║  ~ ~ \\|/ ~ ~ ~ ~   ├───────────────────────┴─────────────────────────────────────────────────────────────────────┤ ║",
        "║   ,,,   ~ ~ \\|/ ,, │ Listo  •  Josué Iván Molina Romero (Desarrollador Java y Web)      [SV] El Salvador  | 100% │ ║",
        "║ ~ ~ ~ ,,, ~ ~ ~ ~  └─────────────────────────────────────────────────────────────────────────────────────────────┘ ║",
        "╠═══════════════╦═══════════╦══════════════════════════════════════════╦══════════════════════╦══════════════════════╣",
        f"║ ( [#] Inicio )║ [D]  (@)  ║ [XP] Sobre mí - Josué Iván Molina...     ║ [D] Top Repositorios ║ (<) [NET][VOL] {clock_str} ║",
        "╚═══════════════╩═══════════╩══════════════════════════════════════════╩══════════════════════╩══════════════════════╝",
    ]

    # Autoverificación estricta de 118 columnas exactas en cada línea
    for idx, line in enumerate(ascii_lines, 1):
        if len(line) != 118:
            raise ValueError(f"Línea {idx} mide {len(line)} chars (esperado 118): {line}")

    # Tabla clicable 100% texto debajo del escritorio ASCII
    table_rows = [
        "| Tipo | Repositorio | Tecnología | Descripción |",
        "| :---: | :--- | :---: | :--- |",
    ]
    for repo in explorer_items:
        table_rows.append(
            f"| `[DIR]` | [**{repo['full_name']}**]({repo['html_url']}) | `{repo['language']}` | {repo['description']} |"
        )

    table_md = "\n".join(table_rows)
    body = "\n".join(ascii_lines)

    return (
        f"```text\n{body}\n```\n\n"
        '<p align="center">\n'
        '  <a href="https://github.com"><code>[ Inicio (GitHub) ]</code></a> •\n'
        f'  <a href="https://github.com/{USERNAME}?tab=repositories"><code>[ Mis Repositorios ({stats["public_repos"]}) ]</code></a> •\n'
        '  <a href="https://github.com/sistemaegresadosues-sebt/sebt-fmo"><code>[ sebt-fmo ]</code></a> •\n'
        '  <a href="https://github.com/ToteMolina/InventarioAR"><code>[ InventarioAR ]</code></a>\n'
        "</p>\n\n"
        "### [D] Explorador Rápido — Top Repositorios\n\n"
        f"{table_md}\n"
    )


def strip_clock(content: str) -> str:
    return re.sub(r"\[VOL\]\s+\d{2}:\d{2}\s+║", "[VOL] --:-- ║", content)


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
        f"README.md ASCII actualizado con éxito "
        f"(Top {len(top_repos)} + reciente '{latest_extra['name']}', {stats['public_repos']} repos públicos)."
    )


if __name__ == "__main__":
    main()
