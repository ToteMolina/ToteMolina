#!/usr/bin/env python3
"""
Genera y actualiza automáticamente el perfil estilo "Living Identity" (blueprint
oscuro minimalista con retrato real en matriz de puntos halftone, tipografía punteada
y métricas reales en vivo) en living-identity.svg + README.md.
"""

from __future__ import annotations

import html
import io
import json
import math
import os
import re
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

USERNAME = os.environ.get("GITHUB_USERNAME", "ToteMolina")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT = Path(__file__).resolve().parent.parent
SVG_PATH = ROOT / "living-identity.svg"
README_PATH = ROOT / "README.md"

# Top 5 Repositorios principales (organización/colaborativos y propios)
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
        "description": "Sistema de inventario con Realidad Aumentada",
        "visibility": "Público",
    },
    {
        "full_name": "fatimarqz9/VirooUnityProject",
        "name": "VirooUnityProject",
        "language": "C#",
        "description": "Proyecto de Realidad Virtual en Unity (VIROO)",
        "visibility": "Colab",
    },
    {
        "full_name": "NathanaelPerez02/Finca-Inteligente-IoT",
        "name": "Finca-Inteligente-IoT",
        "language": "PHP",
        "description": "Monitoreo agrícola y control de acceso vehicular IoT",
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
    "InventarioAR": "Sistema de inventario con Realidad Aumentada",
    "PracticaTPI": "Prácticas web para Técnicas de Programación",
    "PracticaGrupo": "Práctica grupal web de TPI (HTML)",
    "ToteMolina": "Perfil dinámico de GitHub — Living Identity",
    "mr22085_semana_sistemas_2025_tpi": "Proyecto Semana de Sistemas 2025 (TPI)",
}


def clean_text(text: str | None, fallback: str = "") -> str:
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


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def api_get(url: str) -> dict | list | None:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-living-identity",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None


def fetch_avatar_bytes(avatar_url: str) -> bytes | None:
    url = avatar_url + ("&s=460" if "?" in avatar_url else "?s=460")
    req = urllib.request.Request(url, headers={"User-Agent": f"{USERNAME}-living-identity"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read()
    except (urllib.error.URLError, TimeoutError):
        return None


def fetch_github_data(username: str) -> tuple[list[dict], dict, dict]:
    """Obtiene los 5 Top Repositorios, repo más reciente, avatar y estadísticas reales."""
    top_repos: list[dict] = []
    top_names_lower: set[str] = set()
    total_stars = 0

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
            stars = int(data.get("stargazers_count") or 0)
        else:
            name = cfg["name"]
            lang = cfg["language"]
            desc = cfg["description"]
            url = f"https://github.com/{full_name}"
            stars = 0

        top_repos.append(
            {
                "full_name": full_name,
                "name": name,
                "language": lang,
                "description": desc,
                "html_url": url,
                "visibility": cfg["visibility"],
                "stars": stars,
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
        total_stars = sum(int(r.get("stargazers_count") or 0) for r in public_repos)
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
                "stars": int(r.get("stargazers_count") or 0),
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
            "stars": 0,
        }

    # Contar contribuciones/commits públicos recientes
    events_raw = api_get(f"https://api.github.com/users/{username}/events/public?per_page=100")
    recent_commits = 0
    if isinstance(events_raw, list):
        for ev in events_raw:
            if ev.get("type") == "PushEvent":
                commits = ev.get("payload", {}).get("commits") or []
                recent_commits += max(1, len(commits))
            elif ev.get("type") in ("CreateEvent", "PullRequestEvent", "IssuesEvent"):
                recent_commits += 1

    profile_raw = api_get(f"https://api.github.com/users/{username}")
    stats = {
        "public_repos": total_public,
        "stars": total_stars,
        "top_projects": len(top_repos),
        "contributions": max(recent_commits, total_public * 3),
        "followers": 1,
        "avatar_url": f"https://avatars.githubusercontent.com/{username}",
    }
    if isinstance(profile_raw, dict):
        if isinstance(profile_raw.get("public_repos"), int):
            stats["public_repos"] = profile_raw["public_repos"]
        if isinstance(profile_raw.get("followers"), int):
            stats["followers"] = profile_raw["followers"]
        if profile_raw.get("avatar_url"):
            stats["avatar_url"] = profile_raw["avatar_url"]

    return top_repos, latest_extra, stats


def generate_halftone_portrait(avatar_bytes: bytes | None) -> str:
    """
    Convierte el avatar real de GitHub en una matriz halftone/ASCII fina de 62x62
    puntos luminosos (estilo GitSkins / Living Identity), con encuadre enfocado en
    rostro y hombros y esquinas biseladas en diagonal como en la referencia.
    """
    grid_n = 62
    box_x = 620.0
    box_y = 108.0
    box_size = 336.0
    step = box_size / grid_n

    if not avatar_bytes:
        return ""

    img = Image.open(io.BytesIO(avatar_bytes)).convert("L")
    w, h = img.size

    # Encuadre más cercano en rostro, cabello y hombros para máximo detalle facial
    crop_box = (int(w * 0.38), int(h * 0.34), int(w * 0.68), int(h * 0.64))
    img = img.crop(crop_box)
    img = ImageOps.autocontrast(img, cutoff=1)
    img = ImageEnhance.Contrast(img).enhance(1.22)
    img = ImageEnhance.Brightness(img).enhance(1.08)
    img = ImageEnhance.Sharpness(img).enhance(1.6)
    img = img.resize((grid_n, grid_n), Image.Resampling.LANCZOS)

    pixels = img.load()

    # 7 niveles de brillo finos para preservar detalles faciales + fondo luminoso estilo print
    levels = [
        ("#14223B", 0.42),
        ("#1F355C", 0.62),
        ("#35568A", 0.84),
        ("#5C80B4", 1.05),
        ("#90AFD8", 1.24),
        ("#C8DAF2", 1.42),
        ("#EEF5FF", 1.58),
    ]
    buckets: list[list[str]] = [[] for _ in levels]

    for row in range(grid_n):
        for col in range(grid_n):
            # Biselado diagonal elegante en esquinas superior-izquierda e inferior-izquierda
            if (row + col) < 9:
                continue
            if ((grid_n - 1 - row) + col) < 10:
                continue

            lum = pixels[col, row] / 255.0
            # Realce suave de tonos medios para destacar las facciones del rostro
            lum = max(0.0, min(1.0, math.pow(lum, 0.88)))

            # Desvanecimiento muy sutil en el borde inferior
            if row > grid_n - 5:
                lum *= max(0.28, (grid_n - row) / 5.0)

            if lum < 0.05:
                continue

            level_idx = min(len(levels) - 1, int(lum * len(levels)))
            cx = box_x + (col + 0.5) * step
            cy = box_y + (row + 0.5) * step
            _, r = levels[level_idx]
            buckets[level_idx].append(
                f"M{cx - r:.1f},{cy:.1f}a{r:.2f},{r:.2f} 0 1,0 {2*r:.2f},0a{r:.2f},{r:.2f} 0 1,0 {-2*r:.2f},0"
            )

    paths: list[str] = []
    for (color, _), cmds in zip(levels, buckets):
        if cmds:
            paths.append(f'    <path d="{"".join(cmds)}" fill="{color}"/>')

    return "\n".join(paths)


def build_svg(stats: dict, avatar_bytes: bytes | None) -> str:
    """Construye la tarjeta SVG 1100x600 estilo Living Identity."""
    portrait_paths = generate_halftone_portrait(avatar_bytes)

    repos_val = f"{stats['public_repos']:,}"
    top_val = f"{stats['top_projects']:,}"
    contrib_val = f"{stats['contributions']:,}"
    followers_val = f"{stats['followers']:,}"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 600" width="1100" height="600" role="img" aria-label="Living Identity - Josué Iván Molina Romero (@{esc(USERNAME)})">
  <title>Living Identity — Josué Iván Molina Romero (@{esc(USERNAME)})</title>
  <defs>
    <!-- Deep Midnight Blueprint Background -->
    <linearGradient id="bgGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#070B14"/>
      <stop offset="55%" stop-color="#091020"/>
      <stop offset="100%" stop-color="#050811"/>
    </linearGradient>

    <!-- Atmospheric Glows -->
    <radialGradient id="portraitGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#224482" stop-opacity="0.34"/>
      <stop offset="55%" stop-color="#132952" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#060A13" stop-opacity="0"/>
    </radialGradient>

    <radialGradient id="leftGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#1D3E78" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#060A13" stop-opacity="0"/>
    </radialGradient>

    <!-- Blueprint Engineering Grid -->
    <pattern id="blueprintGrid" width="38" height="38" patternUnits="userSpaceOnUse">
      <path d="M 38 0 L 0 0 0 38" fill="none" stroke="#111C33" stroke-width="0.9"/>
    </pattern>

    <!-- Halftone Dotted Typography Pattern (matches GitSkins stippled display lettering) -->
    <pattern id="dottedTextPattern" width="4.6" height="4.6" patternUnits="userSpaceOnUse">
      <circle cx="1.2" cy="1.2" r="1.15" fill="#F4F8FF"/>
      <circle cx="3.5" cy="3.5" r="1.0" fill="#B5CCE8"/>
      <circle cx="3.5" cy="1.2" r="0.5" fill="#5D7EAD"/>
      <circle cx="1.2" cy="3.5" r="0.5" fill="#5D7EAD"/>
    </pattern>

    <!-- Horizontal Divider Fade -->
    <linearGradient id="dividerFade" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#1B2E54" stop-opacity="0"/>
      <stop offset="15%" stop-color="#1B2E54" stop-opacity="0.7"/>
      <stop offset="85%" stop-color="#1B2E54" stop-opacity="0.7"/>
      <stop offset="100%" stop-color="#1B2E54" stop-opacity="0"/>
    </linearGradient>

    <clipPath id="cardClip">
      <rect x="1" y="1" width="1098" height="598" rx="18"/>
    </clipPath>
  </defs>

  <!-- Outer Card -->
  <g clip-path="url(#cardClip)">
    <rect x="0" y="0" width="1100" height="600" fill="url(#bgGrad)"/>
    <rect x="0" y="0" width="1100" height="600" fill="url(#blueprintGrid)"/>

    <!-- Subtle Glows -->
    <circle cx="788" cy="276" r="270" fill="url(#portraitGlow)"/>
    <circle cx="230" cy="265" r="230" fill="url(#leftGlow)"/>

    <!-- ==================== TOP METADATA BAR ==================== -->
    <text x="52" y="54" font-family="'JetBrains Mono', 'Fira Code', 'Consolas', 'Courier New', monospace"
          font-size="13" letter-spacing="3.2" fill="#7D8FA8">TOTEMOLINA  /  LIVING IDENTITY</text>
    <text x="1048" y="54" font-family="'JetBrains Mono', 'Fira Code', 'Consolas', 'Courier New', monospace"
          font-size="13" letter-spacing="1.2" fill="#6D7E99" text-anchor="end">@{esc(USERNAME)}</text>

    <!-- ==================== LEFT IDENTITY TYPOGRAPHY ==================== -->
    <text x="52" y="138" font-family="'JetBrains Mono', 'Fira Code', 'Consolas', 'Courier New', monospace"
          font-size="12.5" letter-spacing="4.2" fill="#3E6AA8">HELLO, WORLD. I'M</text>

    <!-- Halftone Stippled Display Name -->
    <g font-family="Georgia, 'Times New Roman', serif" font-weight="700" font-size="84" letter-spacing="2.2">
      <!-- Subtle glow underlayer -->
      <text x="50" y="224" fill="none" stroke="#3B68B0" stroke-width="1.8" opacity="0.22">Josué</text>
      <text x="50" y="308" fill="none" stroke="#3B68B0" stroke-width="1.8" opacity="0.22">Molina</text>
      <!-- Dotted halftone main fill + ultra-fine rim -->
      <text x="50" y="224" fill="url(#dottedTextPattern)" stroke="#9BB7E0" stroke-width="0.45" stroke-opacity="0.72">Josué</text>
      <text x="50" y="308" fill="url(#dottedTextPattern)" stroke="#9BB7E0" stroke-width="0.45" stroke-opacity="0.72">Molina</text>
    </g>

    <!-- Primary Tech Stack -->
    <text x="52" y="394" font-family="'JetBrains Mono', 'Fira Code', 'Consolas', 'Courier New', monospace"
          font-size="18.5" letter-spacing="0.8" fill="#E8EEF8">Java / Web / PHP / C#</text>

    <!-- Location -->
    <text x="52" y="426" font-family="'JetBrains Mono', 'Fira Code', 'Consolas', 'Courier New', monospace"
          font-size="13.5" letter-spacing="0.6" fill="#6F829E">El Salvador</text>

    <!-- ==================== RIGHT ORBITAL RINGS & HALFTONE PORTRAIT ==================== -->
    <g>
      <!-- Concentric Orbital Technical Rings -->
      <circle cx="788" cy="276" r="204" fill="none" stroke="#152748" stroke-width="1"/>
      <circle cx="788" cy="276" r="196" fill="none" stroke="#234176" stroke-width="1.1"
              stroke-dasharray="115 48 65 95 140 55" opacity="0.85"/>
      <circle cx="788" cy="276" r="184" fill="none" stroke="#182C52" stroke-width="0.9"
              stroke-dasharray="4 7" opacity="0.65"/>

      <!-- Subtle Glowing Accent Nodes on Orbital Ring -->
      <circle cx="788" cy="72" r="2.2" fill="#3B82F6" opacity="0.85"/>
      <circle cx="984" cy="276" r="2.2" fill="#60A5FA" opacity="0.75"/>
      <circle cx="788" cy="480" r="2.2" fill="#3B82F6" opacity="0.75"/>
      <circle cx="592" cy="276" r="2.0" fill="#2563EB" opacity="0.6"/>

      <!-- Real GitHub Avatar Converted to 54x54 Halftone Dot Matrix -->
{portrait_paths}
    </g>

    <!-- ==================== BOTTOM LIVE METRICS BAR ==================== -->
    <line x1="48" y1="478" x2="1052" y2="478" stroke="url(#dividerFade)" stroke-width="1"/>

    <g font-family="'JetBrains Mono', 'Fira Code', 'Consolas', 'Courier New', monospace">
      <!-- Metric 1: Repositories -->
      <text x="52" y="514" font-size="11.5" letter-spacing="2.4" fill="#687A96">REPOSITORIES</text>
      <text x="52" y="552" font-size="27" font-weight="600" fill="#F1F5F9">{repos_val}</text>
      <circle cx="246" cy="510" r="3.2" fill="#3B82F6"/>

      <!-- Metric 2: Top Projects -->
      <text x="324" y="514" font-size="11.5" letter-spacing="2.4" fill="#687A96">TOP PROJECTS</text>
      <text x="324" y="552" font-size="27" font-weight="600" fill="#F1F5F9">{top_val}</text>
      <circle cx="518" cy="510" r="3.2" fill="#3B82F6"/>

      <!-- Metric 3: Contributions -->
      <text x="596" y="514" font-size="11.5" letter-spacing="2.4" fill="#687A96">CONTRIBUTIONS</text>
      <text x="596" y="552" font-size="27" font-weight="600" fill="#F1F5F9">{contrib_val}</text>
      <circle cx="798" cy="510" r="3.2" fill="#3B82F6"/>

      <!-- Metric 4: Followers -->
      <text x="876" y="514" font-size="11.5" letter-spacing="2.4" fill="#687A96">FOLLOWERS</text>
      <text x="876" y="552" font-size="27" font-weight="600" fill="#F1F5F9">{followers_val}</text>
      <circle cx="1046" cy="510" r="3.2" fill="#3B82F6"/>
    </g>

    <!-- Bottom-Right Subtle Signature -->
    <text x="1048" y="582" font-family="'JetBrains Mono', 'Fira Code', 'Consolas', 'Courier New', monospace"
          font-size="10.5" letter-spacing="1" fill="#465773" text-anchor="end">github.com/{esc(USERNAME)}</text>
  </g>

  <!-- Crisp Outer Card Border -->
  <rect x="1" y="1" width="1098" height="598" rx="18" fill="none" stroke="#18284A" stroke-width="1.4"/>
</svg>
"""


def build_readme(top_repos: list[dict], latest_extra: dict, stats: dict) -> str:
    """Genera README.md minimalista con la tarjeta Living Identity y enlaces clicables."""
    items = top_repos[:5] + [latest_extra]
    rows = [
        "| Proyecto | Tecnología | Descripción |",
        "| :--- | :---: | :--- |",
    ]
    for repo in items:
        rows.append(
            f"| [**{repo['full_name']}**]({repo['html_url']}) | `{repo['language']}` | {repo['description']} |"
        )
    table_md = "\n".join(rows)

    return (
        '<div align="center">\n'
        f'  <a href="https://github.com/{USERNAME}">\n'
        '    <img src="./living-identity.svg" alt="Living Identity — Josué Iván Molina Romero (@ToteMolina)" width="100%" />\n'
        "  </a>\n"
        "</div>\n\n"
        '<p align="center">\n'
        "  <b>Java &amp; Web Developer</b> · El Salvador ·\n"
        f'  <a href="https://github.com/{USERNAME}?tab=repositories">Repositorios ({stats["public_repos"]})</a>\n'
        "</p>\n\n"
        "### Top Repositories\n\n"
        f"{table_md}\n"
    )


def main() -> None:
    top_repos, latest_extra, stats = fetch_github_data(USERNAME)
    avatar_bytes = fetch_avatar_bytes(stats["avatar_url"])
    new_svg = build_svg(stats, avatar_bytes)
    new_readme = build_readme(top_repos, latest_extra, stats)

    svg_changed = not SVG_PATH.exists() or SVG_PATH.read_text(encoding="utf-8") != new_svg
    readme_changed = not README_PATH.exists() or README_PATH.read_text(encoding="utf-8") != new_readme

    if not svg_changed and not readme_changed:
        print("Sin cambios detectados; living-identity.svg y README.md ya están al día.")
        return

    if svg_changed:
        SVG_PATH.write_text(new_svg, encoding="utf-8", newline="\n")
    if readme_changed:
        README_PATH.write_text(new_readme, encoding="utf-8", newline="\n")

    print(
        f"Living Identity actualizado con éxito: living-identity.svg ({SVG_PATH.stat().st_size:,} bytes) "
        f"y README.md ({stats['public_repos']} repos, {stats['contributions']} contribuciones)."
    )


if __name__ == "__main__":
    main()
