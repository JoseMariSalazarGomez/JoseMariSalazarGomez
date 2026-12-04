#!/usr/bin/env python3
"""Genera los SVG del README de perfil: cabecera animada, stack y botones.

Todo se define en CONFIG. Los SVG resultantes son autocontenidos (sin servicios
externos), asi que nunca se rompen por limites de API ni caidas de terceros.

Uso:
    npm i devicon                 # fuente de los logos (una sola vez)
    python scripts/build_assets.py

Logo de la cabecera: si existe <out>/logo.png (por defecto assets/logo.png),
se incrusta a la izquierda del nombre recortado en circulo.

Opciones:
    --icons RUTA    carpeta devicon/icons (defecto: node_modules/devicon/icons)
    --out RUTA      carpeta de salida     (defecto: assets)
    --static        sin animaciones (previsualizacion)
    --theme dark    con --static, fuerza el tema (light | dark)
"""
import argparse
import base64
import re
from pathlib import Path

CONFIG = {
    "name": "José María Salazar Gómez",
    # Degradado de la cabecera y botones (izquierda -> derecha)
    "accent": ("#7C3AED", "#D874D0"),
    "font": "'Segoe UI','Inter','Helvetica Neue',Arial,sans-serif",
    # Lineas que se "escriben" bajo el nombre (en bucle)
    "typing": [
        "Sistemas y desarrollo de software",
        "Systems & software development",
        "Soporte técnico · Scripting · Java · Python",
        "Abierto a oportunidades · Open to opportunities",
    ],
    # (titulo del grupo, [(etiqueta, carpeta de icono en devicon)])
    "skills": [
        ("Development", [
            ("Java", "java"), ("Python", "python"), ("HTML5", "html5"),
            ("CSS3", "css3"), ("Git", "git"), ("GitHub", "github"),
        ]),
        ("Systems", [
            ("Windows", "windows8"), ("Linux", "linux"), ("PowerShell", "powershell"),
            ("Bash", "bash"), ("Actions", "githubactions"), ("VS Code", "vscode"),
        ]),
    ],
    "buttons": [
        {"file": "btn-linkedin.svg", "label": "LinkedIn", "icon": "linkedin", "style": "filled"},
        {"file": "btn-email.svg", "label": "Email", "icon": "mail", "style": "outline"},
    ],
    # Tarjetas de proyecto: file, titulo, descripcion (max 2 lineas), icono, repo
    "projects": [
        {"file": "project-java.svg", "title": "Java-1-DAM", "icon": "java",
         "desc": ["Java coursework,", "1st year DAM"], "repo": "Java-1-DAM"},
        {"file": "project-sor.svg", "title": "SOR", "icon": "powershell",
         "desc": ["Network Operating Systems", "scripting in PowerShell"], "repo": "SOR"},
        {"file": "project-datacenter.svg", "title": "Mini Data Center", "icon": "html5",
         "desc": ["Cross-module project:", "classroom data center website"],
         "repo": "Proyecto-Mini-Data-Center-Pagina-web-Hecho-con-IA-"},
        {"file": "project-apweb.svg", "title": "APWEB", "icon": "html5",
         "desc": ["Web Applications", "coursework"], "repo": "APWEB"},
        {"file": "project-lmgsi.svg", "title": "LMGSI", "icon": "html5",
         "desc": ["Markup Languages &", "Information Systems"], "repo": "LMGSI"},
        {"file": "project-python.svg", "title": "Python-", "icon": "python",
         "desc": ["Python practice", "and exercises"], "repo": "Python-"},
    ],
    "github_user": "JoseMariSalazarGomez",
}

MAIL_PATH = ("M20 4H4c-1.1 0-1.99.9-1.99 2L2 18c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6"
             "c0-1.1-.9-2-2-2zm0 4l-8 5-8-5V6l8 5 8-5v2z")
DARK_ICON = "#E6EDF3"


# ----------------------------------------------------------------- utilidades
def fmt(x):
    return f"{x:.4f}".rstrip("0").rstrip(".") or "0"


def animate(attr, pts, dur, discrete=False):
    kt = ";".join(fmt(t) for t, _ in pts)
    vals = ";".join(f"{v:g}" for _, v in pts)
    mode = ' calcMode="discrete"' if discrete else ""
    return (f'<animate attributeName="{attr}" dur="{dur}s" repeatCount="indefinite" '
            f'keyTimes="{kt}" values="{vals}"{mode}/>')


def slot_points(i, slot, hi, lo):
    """Valor lo -> hi (escribe) -> hi (pausa) -> lo (borra) dentro del turno i."""
    t0 = i * slot
    pts = [(0, lo)] if t0 > 0 else []
    pts += [(t0, lo), (t0 + .30 * slot, hi), (t0 + .80 * slot, hi), (t0 + .95 * slot, lo)]
    if pts[-1][0] < 1:
        pts.append((1, lo))
    return pts


def cursor_points(i, slot):
    t0 = i * slot
    pts = [(0, 0)] if t0 > 0 else []
    pts += [(t0, 1), (t0 + .96 * slot, 0)]
    if pts[-1][0] < 1:
        pts.append((1, 0))
    return pts


MAX_ICON_BYTES = 20_000  # por encima, se usa la variante "plain" (mas ligera)


def load_icon(icons, name):
    for variant in ("original", "plain"):
        p = icons / name / f"{name}-{variant}.svg"
        if p.exists() and (p.stat().st_size <= MAX_ICON_BYTES or variant == "plain"):
            return p.read_text(encoding="utf-8")
    raise SystemExit(f"Icono no encontrado: {name} (en {icons})")


def data_uri(svg):
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode()


def luminance(hexc):
    h = hexc.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return .2126 * r + .7152 * g + .0722 * b


def darkify(svg):
    """Variante para tema oscuro: aclara los colores casi negros del logo."""
    def sub(m):
        return m.group(1) + (DARK_ICON if luminance(m.group(2)) < .35 else m.group(2)) + m.group(3)
    svg = re.sub(r'(fill=")(#[0-9a-fA-F]{3,6})(")', sub, svg)
    if not re.search(r'<svg[^>]*\sfill=', svg):
        svg = svg.replace("<svg ", f'<svg fill="{DARK_ICON}" ', 1)
    return svg


def adaptive(svg, force=None):
    """Logo que se adapta solo al tema: los colores casi negros pasan a claro en modo oscuro."""
    if force == "dark":
        return darkify(svg)
    if force == "light":
        return svg
    svg = re.sub(r'fill="(#[0-9a-fA-F]{3,6})"',
                 lambda m: (f'class="d" fill="{m.group(1)}"' if luminance(m.group(1)) < .35 else m.group(0)),
                 svg)
    style = f'<style>@media (prefers-color-scheme:dark){{svg{{fill:{DARK_ICON}}}.d{{fill:{DARK_ICON}}}}}</style>'
    return re.sub(r"(<svg[^>]*>)", lambda m: m.group(1) + style, svg, count=1)


def themed_css(light, dark, force):
    if force == "dark":
        return light + dark
    if force == "light":
        return light
    return light + f"@media (prefers-color-scheme:dark){{{dark}}}"


# ------------------------------------------------------------------- cabecera
def build_header(cfg, static, logo=None):
    W, H = 1000, 250
    X = 256 if logo else 56          # el texto se desplaza si hay logo
    a, b = cfg["accent"]
    lines = cfg["typing"]
    n = len(lines)
    slot, dur = 1 / n, 5 * n

    waves = ""
    for y, amp, d, op in ((186, 10, 9, .10), (202, 8, 7, .14), (218, 12, 11, .20)):
        def path(k):
            return (f"M0,{y} C150,{y - k * amp} 300,{y + k * amp} 500,{y} "
                    f"S850,{y - k * amp} 1000,{y} L1000,{H} L0,{H} Z")
        move = "" if static else (
            f'<animate attributeName="d" dur="{d}s" repeatCount="indefinite" '
            f'calcMode="spline" keyTimes="0;.5;1" keySplines=".45 0 .55 1;.45 0 .55 1" '
            f'values="{path(1)};{path(-1)};{path(1)}"/>')
        waves += f'<path d="{path(1)}" fill="#fff" fill-opacity="{op}">{move}</path>'

    logo_svg = ""
    if logo:
        uri = "data:image/png;base64," + base64.b64encode(logo.read_bytes()).decode()
        logo_svg = (
            '<clipPath id="lg"><circle cx="140" cy="112" r="70"/></clipPath>'
            '<circle cx="140" cy="112" r="76" fill="none" stroke="#fff" stroke-opacity=".9" stroke-width="3"/>'
            f'<image href="{uri}" x="70" y="42" width="140" height="140" clip-path="url(#lg)"/>')

    clips, texts = "", ""
    for i, t in enumerate(lines):
        L = round(len(t) * 11.6 + 8)
        w0 = L if i == 0 else 0
        mw = "" if static else animate("width", slot_points(i, slot, L, 0), dur)
        clips += f'<clipPath id="c{i}"><rect x="{X}" y="120" width="{w0}" height="40">{mw}</rect></clipPath>'
        texts += f'<text class="t" x="{X}" y="148" clip-path="url(#c{i})">{t.replace("&", "&amp;")}</text>'
        if not static:
            texts += (f'<rect x="{X}" y="124" width="2" height="30" rx="1" fill="#fff" opacity="0">'
                      f'{animate("x", slot_points(i, slot, X + L, X), dur)}'
                      f'{animate("opacity", cursor_points(i, slot), dur, discrete=True)}</rect>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{cfg["name"]}">
<defs>
<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>
<clipPath id="r"><rect width="{W}" height="{H}" rx="22"/></clipPath>
{clips}
</defs>
<style>.n{{font:600 46px {cfg["font"]};letter-spacing:-.5px;fill:#fff}}.t{{font:300 20px {cfg["font"]};fill:#fff}}</style>
<g clip-path="url(#r)">
<rect width="{W}" height="{H}" fill="url(#g)"/>
{waves}
</g>
{logo_svg}
<text class="n" x="{X}" y="100">{cfg["name"]}</text>
{texts}
</svg>
'''


# ---------------------------------------------------------------------- stack
def build_skills(cfg, icons, static, theme):
    TW, TH, GAP, LBL, GGAP = 104, 92, 14, 30, 18
    cols = max(len(g[1]) for g in cfg["skills"])
    W = cols * TW + (cols - 1) * GAP
    H = len(cfg["skills"]) * (LBL + TH) + (len(cfg["skills"]) - 1) * GGAP
    font = cfg["font"]

    css = (f".lbl{{font:500 12px {font}}}.grp{{font:600 11px {font};letter-spacing:2px}}"
           ".t{animation:in .6s ease backwards}"
           "@keyframes in{from{opacity:0;transform:translateY(6px)}}"
           "@media (prefers-reduced-motion:reduce){.t{animation:none}}"
           ) if not static else (f".lbl{{font:500 12px {font}}}.grp{{font:600 11px {font};letter-spacing:2px}}")
    css += themed_css(
        ".tile{fill:#F6F8FA;stroke:#D8DEE4}.lbl{fill:#24292F}.grp{fill:#6E7781}",
        ".tile{fill:#161B22;stroke:#30363D}.lbl{fill:#C9D1D9}.grp{fill:#8B949E}",
        theme)

    body, k = "", 0
    for gi, (title, items) in enumerate(cfg["skills"]):
        y0 = gi * (LBL + TH + GGAP)
        body += f'<text class="grp" x="2" y="{y0 + 12}">{title.upper()}</text>'
        for ci, (label, name) in enumerate(items):
            x, y = ci * (TW + GAP), y0 + LBL
            svg = load_icon(icons, name)
            delay = "" if static else f' style="animation-delay:{k * .06:.2f}s"'
            pos = f'x="{TW / 2 - 20}" y="16" width="40" height="40"'
            imgs = f'<image href="{data_uri(adaptive(svg, theme))}" {pos}/>'
            body += (
                f'<g class="t"{delay}><g transform="translate({x} {y})">'
                f'<rect class="tile" width="{TW}" height="{TH}" rx="14"/>{imgs}'
                f'<text class="lbl" x="{TW / 2}" y="{TH - 16}" text-anchor="middle">{label}</text>'
                f'</g></g>')
            k += 1

    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Stack">'
            f'<style>{css}</style>{body}</svg>\n')


# ------------------------------------------------------------------ proyectos
def build_project(cfg, proj, icons, idx, static, theme):
    W, H = 360, 104
    font = cfg["font"]
    css = f".nm{{font:600 15px {font}}}.ds{{font:400 12.5px {font}}}.ar{{fill:none;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}}"
    if not static:
        css += (".t{animation:in .6s ease backwards}@keyframes in{from{opacity:0;transform:translateY(6px)}}"
                "@media (prefers-reduced-motion:reduce){.t{animation:none}}")
    css += themed_css(
        ".tile{fill:#F6F8FA;stroke:#D8DEE4}.nm{fill:#24292F}.ds{fill:#57606A}.ar{stroke:#8C959F}",
        ".tile{fill:#161B22;stroke:#30363D}.nm{fill:#E6EDF3}.ds{fill:#8B949E}.ar{stroke:#6E7681}",
        theme)
    delay = "" if static else f' style="animation-delay:{idx * .08:.2f}s"'
    img = data_uri(adaptive(load_icon(icons, proj["icon"]), theme))
    desc = "".join(f'<text class="ds" x="84" y="{66 + 18 * i}">{l.replace("&", "&amp;")}</text>'
                   for i, l in enumerate(proj["desc"]))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="{proj["title"]}"><style>{css}</style><g class="t"{delay}>'
            f'<rect class="tile" x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14"/>'
            f'<image href="{img}" x="24" y="32" width="40" height="40"/>'
            f'<text class="nm" x="84" y="44">{proj["title"]}</text>{desc}'
            f'<path class="ar" d="M322 30 L332 20 M324 20 H332 V28"/></g></svg>\n')


# -------------------------------------------------------------------- botones
def build_button(cfg, btn, icons, theme):
    W, H = 220, 56
    a, b = cfg["accent"]
    filled = btn["style"] == "filled"

    if btn["icon"] == "mail":
        glyph = f'<path d="{MAIL_PATH}"/>'
        scale = 28 / 24
    else:
        raw = (icons / btn["icon"] / f'{btn["icon"]}-plain.svg').read_text(encoding="utf-8")
        glyph = re.sub(r'\sfill="[^"]*"', "", re.search(r"<svg[^>]*>(.*)</svg>", raw, re.S).group(1))
        scale = 28 / 128

    css = f".l{{font:600 16px {cfg['font']}}}"
    if filled:
        css += ".c{fill:#fff}"
        bg = '<rect width="220" height="56" rx="14" fill="url(#g)"/>'
    else:
        css += themed_css(".c{fill:#6D28D9}.o{stroke:#7C3AED}", ".c{fill:#C4B5FD}.o{stroke:#A78BFA}", theme)
        bg = '<rect class="o" x=".8" y=".8" width="218.4" height="54.4" rx="13.2" fill="none" stroke-width="1.6"/>'

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{btn["label"]}">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs>
<style>{css}</style>
{bg}
<g class="c" transform="translate(24 14) scale({scale:.5f})">{glyph}</g>
<text class="l c" x="68" y="34">{btn["label"]}</text>
</svg>
'''


# ----------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--icons", default="node_modules/devicon/icons")
    ap.add_argument("--out", default="assets")
    ap.add_argument("--static", action="store_true")
    ap.add_argument("--theme", choices=("light", "dark"))
    args = ap.parse_args()

    icons, out = Path(args.icons), Path(args.out)
    (out / "icons").mkdir(parents=True, exist_ok=True)
    theme = args.theme if args.static else None

    logo = out / "logo.png"
    files = {"header.svg": build_header(CONFIG, args.static, logo if logo.exists() else None),
             "skills.svg": build_skills(CONFIG, icons, args.static, theme)}
    for btn in CONFIG["buttons"]:
        files[btn["file"]] = build_button(CONFIG, btn, icons, theme)
    for i, proj in enumerate(CONFIG["projects"]):
        files[proj["file"]] = build_project(CONFIG, proj, icons, i, args.static, theme)

    for fname, content in files.items():
        (out / fname).write_text(content, encoding="utf-8")
        print(f"  {out / fname}  ({len(content) / 1024:.1f} KB)")

    # Fragmento listo para pegar en el README (tarjetas clicables)
    user = CONFIG["github_user"]
    print("\n<!-- Pega esto en el README -->")
    for proj in CONFIG["projects"]:
        print(f'<a href="https://github.com/{user}/{proj["repo"]}">'
              f'<img src="assets/{proj["file"]}" alt="{proj["title"]}" width="48%"></a>')


if __name__ == "__main__":
    main()
