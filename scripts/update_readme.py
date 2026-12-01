#!/usr/bin/env python3
"""
Genera y actualiza automáticamente el perfil de GitHub en formato 100% ASCII / texto
(sin imágenes ni SVG) con temática profesional de Windows XP:
  - Encabezado y paleta de colores reales usando MathJax nativo de GitHub
  - Escritorio Windows XP interactivo en <pre><code> (112 columnas exactas) con
    enlaces clicables directos dentro del arte ASCII para cada repositorio y acceso
  - Menú Inicio interactivo desplegable (<details>) en ASCII
  - Sincronización automática vía GitHub Actions con Top Repositorios y stats en vivo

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
    """Ajusta un texto plano exactamente a `width` caracteres."""
    if len(text) <= width:
        return text.ljust(width)
    if width <= 2:
        return text[:width]
    return text[: width - 2].rstrip() + ".."


def esc(text: str) -> str:
    """Escapa caracteres HTML manteniendo longitud visual exacta."""
    return html.escape(text, quote=True)


def hlink(label: str, url: str, bold: bool = False) -> str:
    """Crea un enlace HTML seguro para usar dentro de <pre><code>."""
    inner = f"<b>{esc(label)}</b>" if bold else esc(label)
    return f'<a href="{esc(url)}">{inner}</a>'


def fit_link(label: str, width: int, url: str, bold: bool = False) -> str:
    """Ajusta `label` a `width` caracteres visuales, enlazando solo el texto (sin espacios extra)."""
    shown = label if len(label) <= width else label[: width - 2].rstrip() + ".."
    pad = " " * (width - len(shown))
    return hlink(shown, url, bold=bold) + pad


def center_link(label: str, width: int, url: str, bold: bool = False) -> str:
    """Centra `label` en `width` caracteres visuales y lo hace clicable."""
    shown = label if len(label) <= width else label[: width - 2].rstrip() + ".."
    total_pad = width - len(shown)
    left_pad = total_pad // 2
    right_pad = total_pad - left_pad
    return (" " * left_pad) + hlink(shown, url, bold=bold) + (" " * right_pad)


def visible_len(html_line: str) -> int:
    """Calcula el ancho visual exacto de una línea HTML dentro de <pre><code>."""
    no_tags = re.sub(r"<[^>]+>", "", html_line)
    unescaped = html.unescape(no_tags)
    return len(unescaped)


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
    Construye el perfil profesional de Windows XP en 100% ASCII/texto:
      1. Cabecera a color (MathJax) con bandera Windows XP de 4 colores y título Luna Blue
      2. Escritorio interactivo Windows XP de 112 columnas exactas en <pre><code>
         con enlaces azules clicables en todos los repositorios, accesos directos y botones
      3. Paleta tecnológica a color (MathJax)
      4. Menú Inicio desplegable (<details>) en ASCII interactivo (64 columnas exactas)
    """
    repos_url = f"https://github.com/{USERNAME}?tab=repositories"
    profile_url = f"https://github.com/{USERNAME}"
    github_url = "https://github.com"

    explorer_items = top_repos[:5] + [latest_extra]

    # ---- Estructura del escritorio (112 columnas visuales exactas) ----
    # Col 0:       '╔'/'║' (1)
    # Cols 1..18:  Escritorio izquierdo Bliss + iconos XP (18 chars)
    # Cols 19..109: Ventana abierta Windows XP (91 chars: '┌' + 89 internos + '┐')
    # Col 110:     ' ' (1)
    # Col 111:     '╗'/'║' (1)
    # Total = 1 + 18 + 91 + 1 + 1 = 112
    #
    # Interior ventana (89 chars):
    #   Panel lateral de tareas XP (22 chars) + '│' (1) + Panel derecho (66 chars) = 89
    # Subventana Explorador (64 chars totales: '┌' + 62 internos + '┐'):
    #   Col 1 Nombre (24) + '│' (1) + Col 2 Tech (7) + '│' (1) + Col 3 Desc (21) + '│' (1) + Col 4 Tipo (7) = 62

    explorer_rows: list[str] = []
    for idx, repo in enumerate(explorer_items):
        marker = "&gt; " if idx == 0 else "  "
        c_name = marker + fit_link(repo["name"], 21, repo["html_url"], bold=(idx == 0)) + " "
        c_tech = " " + esc(fit(repo["language"], 5)) + " "
        c_desc = " " + esc(fit(repo.get("short_desc") or repo["description"], 19)) + " "
        c_type = " " + esc(fit(repo["visibility"], 5)) + " "
        row = f"│{c_name}│{c_tech}│{c_desc}│{c_type}│"
        assert visible_len(row) == 64, f"Fila explorador ({visible_len(row)}): {row}"
        explorer_rows.append(row)

    # Accesos directos clicables del escritorio izquierdo (18 chars visuales)
    sc_1 = " " + center_link("Mis Repositorios", 16, repos_url, bold=True) + " "
    sc_2 = " " + center_link("InventarioAR", 16, top_repos[1]["html_url"]) + " "
    sc_3 = " " + center_link("sebt-fmo", 16, top_repos[0]["html_url"]) + " "
    sc_4 = " " + center_link(latest_extra["name"], 16, latest_extra["html_url"]) + " "

    # Panel lateral izquierdo (22 chars totales: ' ┌' + 18 + '┐ ' -> 18 internos)
    handle_cell = fit_link(f"@{USERNAME}", 16, profile_url, bold=True)
    stat_repos = esc(fit(f"Repos pub.: {stats['public_repos']}", 16))
    stat_top = esc(fit(f"Top Proy.:  {len(top_repos)}", 16))
    stat_foll = esc(fit(f"Seguidores: {stats['followers']}", 16))

    # Barra de dirección (89 chars internos)
    addr_display = f"C:\\GitHub\\{USERNAME}\\Sobre_Mi"
    addr_cell = fit_link(addr_display, 57, profile_url)

    # Barra de estado del Explorador (62 chars internos)
    exp_l = f" {len(explorer_items)} objetos (Top + Reciente • {stats['public_repos']} pub.)"
    exp_r_plain = "Mi PC / GitHub"
    exp_sp = max(1, 62 - len(exp_l) - len(exp_r_plain) - 1)
    exp_footer = (
        f"│{esc(fit(exp_l, 62 - len(exp_r_plain) - 1 - exp_sp))}"
        f"{' ' * exp_sp}{hlink(exp_r_plain, repos_url)} │"
    )

    # Reloj actual en El Salvador (UTC-6)
    clock_str = datetime.now(SV_TZ).strftime("%H:%M")

    # Enlaces en barra de tareas y cabecera
    start_link = hlink("Inicio", github_url, bold=True)
    tab_main = fit_link("Sobre mí - Josué Iván Molina...", 34, profile_url, bold=True)
    tab_repos = fit_link("Top Repositorios", 16, repos_url)
    go_link = hlink("-&gt; Ir", repos_url, bold=True)
    # Fix double-escaping on '-> Ir'
    go_link = f'<a href="{esc(repos_url)}"><b>-&gt; Ir</b></a>'

    desktop_lines = [
        "╔══════════════════════════════════════════════════════════════════════════════════════════════════════════════╗",
        "║     .-~~~-.      ┌═════════════════════════════════════════════════════════════════════════════════════════┐ ║",
        "║  .-(       ).    ║ <b>[XP] Sobre mí - Josué Iván Molina Romero</b>                                   [_] [□] [X]  ║ ║",
        "║ (___.___.___)    ╞═════════════════════════════════════════════════════════════════════════════════════════╡ ║",
        "║                  │ Archivo   Edición   Ver   Favoritos   Herramientas   Ayuda                      [+|+]   │ ║",
        "║    .----.        ├─────────────────────────────────────────────────────────────────────────────────────────┤ ║",
        "║    |    |_____   │ (&lt;-) Atrás v  (-&gt;)  [^] Subir  |  (Q) Búsqueda  [=] Carpetas  [::] Vistas  | Windows XP │ ║",
        "║    |          |  ├─────────────────────────────────────────────────────────────────────────────────────────┤ ║",
        f"║    '----------'  │ Dirección | [D] {addr_cell} [v] | [{go_link}] │ ║",
        f"║{sc_1}├──────────────────────┬──────────────────────────────────────────────────────────────────┤ ║",
        "║    .----.        │ ┌─ <b>Perfil</b> ──────(^)┐ │   __        ___           _                      __  ______      │ ║",
        "║    |    |_____   │ │ Josué Iván Molina│ │   \\ \\      / (_)_ __   __| | _____      _____    \\ \\/ /  _ \\     │ ║",
        f"║    |[/&gt;]      |  │ │ {handle_cell} │ │    \\ \\ /\\ / /| | '_ \\ / _` |/ _ \\ \\ /\\ / / __|    \\  /| |_) |    │ ║",
        "║    '----------'  │ │ Java &amp; Web Dev   │ │     \\ V  V / | | | | | (_| | (_) \\ V  V /\\__ \\    /  \\|  __/     │ ║",
        f"║{sc_2}│ │ [SV] El Salvador │ │      \\_/\\_/  |_|_| |_|\\__,_|\\___/ \\_/\\_/ |___/   /_/\\_\\_|        │ ║",
        "║    .----.        │ │ (o) En línea     │ │ ──────────────────────────────────────────────────────────────── │ ║",
        f"║    |    |_____   │ └──────────────────┘ │ <b>Josué Iván Molina Romero</b> ({hlink('@ToteMolina', profile_url)}) • El Salvador [SV]        │ ║",
        "║    |[/&gt;]      |  │ ┌─ <b>Stack Tech</b> ──(^)┐ │ Desarrollador Java y Web • Aplicaciones Java, Web, AR, VR e IoT  │ ║",
        "║    '----------'  │ │ &gt; Java / Backend │ │ Stack: [Java] [HTML/CSS/JS] [PHP] [C# / Unity] [SQL] [GitHub]    │ ║",
        f"║{sc_3}│ │ &gt; HTML / CSS / JS│ │                                                                  │ ║",
        "║    .----.        │ │ &gt; PHP / MySQL    │ │ ┌══ <b>[D] Explorador de Windows - Top Repositorios</b> ═══ [_][□][X] ┐ │ ║",
        "║    |    |_____   │ │ &gt; C# / Unity VR  │ │ │ <b>Nombre del Repositorio</b> │ <b>Tech</b>  │ <b>Descripción</b>         │ <b>Tipo</b>  │ │ ║",
        "║    |[/&gt;]      |  │ │ &gt; AR / IoT / Git │ │ ├────────────────────────┼───────┼─────────────────────┼───────┤ │ ║",
        f"║    '----------'  │ └──────────────────┘ │ {explorer_rows[0]} │ ║",
        f"║{sc_4}│ ┌─ <b>GitHub Live</b> -(^)┐ │ {explorer_rows[1]} │ ║",
        f"║                  │ │ {stat_repos} │ │ {explorer_rows[2]} │ ║",
        f"║  .---''''''---.  │ │ {stat_top} │ │ {explorer_rows[3]} │ ║",
        f"║.'  .------.    '.│ │ {stat_foll} │ │ {explorer_rows[4]} │ ║",
        f"║   | \\ |  / |     │ │ Sync: Actions 6h │ │ {explorer_rows[5]} │ ║",
        "║   |  \\| /  |     │ └──────────────────┘ │ ├────────────────────────┴───────┴─────────────────────┴───────┤ │ ║",
        f"║   '--------'     │  Windows XP Luna     │ {exp_footer} │ ║",
        "║    Papelera      │  Interactivo v3.0    │ └──────────────────────────────────────────────────────────────┘ │ ║",
        "║ ~ ~ \\|/ ~ ~ ~    ├──────────────────────┴──────────────────────────────────────────────────────────────────┤ ║",
        f"║  ,,,  ~ ~ \\|/ ,, │ Listo  •  Haz clic en cualquier proyecto para abrirlo en GitHub  |  [SV] El Salvador    │ ║",
        "║ ~ ~ ,,, ~ ~ ~ ~  └─────────────────────────────────────────────────────────────────────────────────────────┘ ║",
        "╠═══════════════╦══════════╦═══════════════════════════════════════════╦═════════════════════╦═════════════════╣",
        f"║ ( [#] {start_link} )║ [D]  (@) ║ [XP] {tab_main}  ║ [D] {tab_repos} ║ [NET][VOL] {clock_str}║",
        "╚═══════════════╩══════════╩═══════════════════════════════════════════╩═════════════════════╩═════════════════╝",
    ]

    # Autoverificación matemática de ancho visual exacto (112 columnas en cada línea)
    for idx, line in enumerate(desktop_lines, 1):
        vlen = visible_len(line)
        if vlen != 112:
            raise ValueError(f"Línea escritorio {idx} mide {vlen} cols (esperado 112): {line}")

    # ---- Menú Inicio interactivo desplegable (<details>) en ASCII (68 columnas exactas) ----
    # Col 0: '║' (1) + Col izq (34) + '│' (1) + Col der (31) + '║' (1) = 68
    menu_left = [
        fit_link(f"[D] {explorer_items[0]['name']} ({explorer_items[0]['language']})", 32, explorer_items[0]["html_url"], bold=True),
        fit_link(f"[D] {explorer_items[1]['name']} ({explorer_items[1]['language']})", 32, explorer_items[1]["html_url"], bold=True),
        fit_link(f"[D] {explorer_items[2]['name']} ({explorer_items[2]['language']})", 32, explorer_items[2]["html_url"]),
        fit_link(f"[D] {explorer_items[3]['name']} ({explorer_items[3]['language']})", 32, explorer_items[3]["html_url"]),
        fit_link(f"[D] {explorer_items[4]['name']} ({explorer_items[4]['language']})", 32, explorer_items[4]["html_url"]),
        fit_link(f"[D] {explorer_items[5]['name']} ({explorer_items[5]['language']})", 32, explorer_items[5]["html_url"]),
    ]
    menu_right = [
        fit_link("[*] Mi Perfil GitHub", 29, profile_url, bold=True),
        fit_link(f"[D] Mis Repositorios ({stats['public_repos']})", 29, repos_url),
        fit_link("[+] GitHub Home", 29, github_url),
        esc(fit("[i] Rol: Java & Web Dev", 29)),
        esc(fit("[SV] País: El Salvador", 29)),
        esc(fit("[~] Auto-sync: GitHub Actions", 29)),
    ]

    start_menu_lines = [
        "╔══════════════════════════════════════════════════════════════════╗",
        f"║  <b>[XP] Josué Iván Molina Romero (@{esc(USERNAME)})</b>                     ║",
        "╠══════════════════════════════════╦═══════════════════════════════╣",
        "║  <b>Programas / Top Repositorios</b>    ║  <b>Accesos Rápidos del Sistema</b>  ║",
        "╟──────────────────────────────────╫───────────────────────────────╢",
    ]
    for ml, mr in zip(menu_left, menu_right):
        start_menu_lines.append(f"║ {ml} ║ {mr} ║")
    start_menu_lines.extend(
        [
            "╠══════════════════════════════════╩═══════════════════════════════╣",
            f"║  {hlink('[ Apagar / Ir a GitHub.com ]', github_url, bold=True)}      {hlink('[ Explorar Repositorios ]', repos_url)}     ║",
            "╚══════════════════════════════════════════════════════════════════╝",
        ]
    )

    for idx, line in enumerate(start_menu_lines, 1):
        vlen = visible_len(line)
        if vlen != 68:
            raise ValueError(f"Línea Menú Inicio {idx} mide {vlen} cols (esperado 68): {line}")

    # ---- Cabecera a colores reales (MathJax nativo de GitHub, 0 imágenes) ----
    color_header = (
        "```math\n"
        "\\begin{array}{ll}\n"
        "{\\color{#F25022}\\blacksquare}{\\color{#7FBA00}\\blacksquare} & "
        "{\\color{#3B9EFF}\\textsf{\\textbf{WINDOWS XP LUNA BLUE}}}\\ "
        "{\\color{#94A3B8}\\cdot}\\ "
        "{\\color{#E2E8F0}\\textsf{\\textbf{Josué Iván Molina Romero}}} \\\\\n"
        "{\\color{#00A4EF}\\blacksquare}{\\color{#FFB900}\\blacksquare} & "
        "{\\color{#4ADE80}\\textsf{\\textbf{Desarrollador Java y Web}}}\\ "
        "{\\color{#94A3B8}\\cdot}\\ "
        "{\\color{#60A5FA}\\textsf{\\textbf{El Salvador}}}\\ "
        "{\\color{#94A3B8}\\cdot}\\ "
        f"{{\\color{{#FACC15}}\\textsf{{\\textbf{{@{USERNAME}}}}}}}\n"
        "\\end{array}\n"
        "```"
    )

    # ---- Paleta de tecnologías a color (MathJax nativo de GitHub) ----
    color_stack_bar = (
        "```math\n"
        "{\\color{#FB923C}\\texttt{[Java]}}\\ \\ "
        "{\\color{#38BDF8}\\texttt{[Web / HTML / CSS / JS]}}\\ \\ "
        "{\\color{#818CF8}\\texttt{[PHP]}}\\ \\ "
        "{\\color{#C084FC}\\texttt{[C}\\sharp\\texttt{ / Unity VR]}}\\ \\ "
        "{\\color{#4ADE80}\\texttt{[AR e IoT]}}\\ \\ "
        "{\\color{#FACC15}\\texttt{[GitHub Actions]}}\n"
        "```"
    )

    desktop_html = "<pre><code>\n" + "\n".join(desktop_lines) + "\n</code></pre>"
    start_menu_html = (
        "<details>\n"
        "  <summary><b>[ [#] Inicio ] — Abrir Menú Inicio de Windows XP (Clic aquí)</b></summary>\n\n"
        "<pre><code>\n"
        + "\n".join(start_menu_lines)
        + "\n</code></pre>\n"
        "</details>"
    )

    return (
        f"{color_header}\n\n"
        f"{desktop_html}\n\n"
        f"{color_stack_bar}\n\n"
        f"{start_menu_html}\n"
    )


def strip_clock(content: str) -> str:
    return re.sub(r"\[VOL\]\s+\d{2}:\d{2}║", "[VOL] --:--║", content)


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
        f"README.md ASCII interactivo actualizado con éxito "
        f"(Top {len(top_repos)} + reciente '{latest_extra['name']}', {stats['public_repos']} repos públicos)."
    )


if __name__ == "__main__":
    main()
