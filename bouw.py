#!/usr/bin/env python3
"""
Bouwt ai-leerlab.nl: van de bestanden in inhoud/ naar gewone HTML in public/.

    python3 bouw.py            bouwen
    python3 bouw.py --bekijk   bouwen en de site openen op http://localhost:8000

Geen extra software nodig: alleen de Python die op elke Mac staat.
public/ wordt bij elke bouw helemaal opnieuw gemaakt. Pas daar dus nooit iets met de hand aan;
wijzig de bron in inhoud/, sjablonen/ of statisch/ en bouw opnieuw.
"""
import datetime
import hashlib
import html
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import types
import urllib.parse

HIER = os.path.dirname(os.path.abspath(__file__))
INHOUD = os.path.join(HIER, "inhoud")
STATISCH = os.path.join(HIER, "statisch")
SJABLONEN = os.path.join(HIER, "sjablonen")
UIT = os.path.join(HIER, "public")

with open(os.path.join(HIER, "site.json"), encoding="utf-8") as f:
    SITE = json.load(f)


def home_avatar(home, vandaag=None):
    """De avatar in de kop van de beginpagina. home.avatar_tijdelijk in site.json zet een andere figuur neer tot en
    met een datum (klus 1159: James als Sint tot en met 5 december). Daarna geldt weer home.avatar, zonder dat
    iemand iets hoeft te doen: de ochtendbouw van de dag erna (GitHub Action, 'Dagelijks bouwen') bouwt de
    beginpagina opnieuw en legt de wijziging vast. Optioneel ook "van" (eerste dag)."""
    vandaag = vandaag or datetime.date.today()
    t = home.get("avatar_tijdelijk") or {}
    try:
        van = datetime.date.fromisoformat(t["van"]) if t.get("van") else datetime.date.min
        tot = datetime.date.fromisoformat(t["tot_en_met"]) if t.get("tot_en_met") else None
    except ValueError:
        return home.get("avatar", "")
    if t.get("avatar") and tot and van <= vandaag <= tot:
        return t["avatar"]
    return home.get("avatar", "")


if "home" in SITE:
    SITE["home"]["avatar_vast"] = SITE["home"].get("avatar", "")
    SITE["home"]["avatar"] = home_avatar(SITE["home"])
ADRES = SITE["adres"].rstrip("/")          # https://ai-leerlab.nl
MAANDEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli",
           "augustus", "september", "oktober", "november", "december"]
SOORTEN = {  # soort -> (label, meervoud, actietekst)
    "uitleg": ("Uitleg", "Uitleg", "Lees het artikel"),
    "tutorial": ("Tutorial", "Tutorials", "Open de tutorial"),
    "tool": ("Tool", "Tools", "Probeer de tool"),
    "verhaal": ("Verhaal", "Verhalen", "Lees het verhaal"),
}
MAANDEN_KORT = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]
WEEKDAGEN = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]
# Categorieën en onderwerpen staan in site.json (één plek, ook voor de contentkalender).
CATEGORIEEN = {c["slug"]: c for c in SITE.get("categorieen", [])}
ONDERWERPEN = list(SITE.get("onderwerpen", []))
MAX_TAGS = 3
NIEUW_MAX = int(SITE.get("home", {}).get("nieuw_max", 8))   # hooguit zoveel kaarten op de plank Nieuw (Bram, 08-10-2026)
PLANK_DREMPEL = 3          # bij zoveel items of minder geen plank: dan staan ze gewoon naast elkaar
SERIES_HOME_MAX = 3        # hooguit zoveel lopende series op de beginpagina
NIEUW_DAGEN = 7            # "Nieuw" staat er zeven dagen: op de publicatiedag en de zes dagen daarna (Frits, 01-10-2026)
ONDERWERP_DREMPEL = 3      # een eigen pagina /onderwerp/<tag>/ pas vanaf zoveel artikelen
WAARSCHUWINGEN = []


def let_op(tekst):
    WAARSCHUWINGEN.append(tekst)


# ---------------------------------------------------------------- iconen
def icoon(naam, klasse=""):
    paden = {
        "tutorial": '<path d="M4 6h2M4 12h2M4 18h2M10 6h10M10 12h10M10 18h10"/>',
        "tool": '<path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>',
        "uitleg": '<path d="M4 5h5a3 3 0 0 1 3 3v11a2 2 0 0 0-2-2H4zM20 5h-5a3 3 0 0 0-3 3v11a2 2 0 0 1 2-2h6z"/>',
        "pijl": '<path d="M5 12h14M13 6l6 6-6 6"/>',
        "voor": '<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M16 5a3 3 0 0 1 0 6M21 20c0-2.6-1.6-4.8-4-5.6"/>',
        "klok": '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>',
        "scherm": '<rect x="3" y="5" width="18" height="12" rx="2"/><path d="M8 21h8M12 17v4"/>',
        "download": '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
        "verhaal": '<path d="M5 5h14v10h-8l-4 4v-4H5z"/>',
        "serie": '<path d="M8 3h12v14M5 6h12v15H5z"/>',
        # Profielen in de voet: lijntekeningen in dezelfde stijl als de andere iconen, geen gevulde merklogo's.
        "linkedin": '<rect x="3" y="3" width="18" height="18" rx="4"/><path d="M8 11v6M8 7.5v.01M12 17v-6M12 13.5c0-1.4 1.1-2.5 2.5-2.5s2.5 1.1 2.5 2.5V17"/>',
        "instagram": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><path d="M17.5 6.5v.01"/>',
        # Delen onder een item (03-10-2026): dezelfde lijnstijl als de profielen in de voet.
        "mail": '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="M4 7l8 6 8-6"/>',
        "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
        "pijl-terug": '<path d="M19 12H5M11 6l-6 6 6 6"/>',
        # Cursus (Leerpad, klus 402, naar Brams mockup): lezen en doen apart, wat je nodig hebt, klaar en het eind.
        "boek": '<path d="M4 5.5A1.5 1.5 0 0 1 5.5 4H11v16H5.5A1.5 1.5 0 0 1 4 18.5zM20 5.5A1.5 1.5 0 0 0 18.5 4H13v16h5.5a1.5 1.5 0 0 0 1.5-1.5z"/>',
        "hand": '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.5-.5-.5-2.5z"/>',
        "laptop": '<rect x="4" y="5" width="16" height="11" rx="1.5"/><path d="M2 19h20"/>',
        "terminal": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M12 15h5"/>',
        "assistent": '<path d="M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-7l-4 3v-3H6a2 2 0 0 1-2-2z"/><path d="M9 10.5h.01M15 10.5h.01"/>',
        "slot": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
        "vink": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
        "doel": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/>',
        "vlag": '<path d="M6 21V4M6 4h11l-2 4 2 4H6"/>',
        # Nieuw: een kiemplantje, twee blaadjes in mos met een lijn in inkt.
        "nieuw": '<path d="M12 21v-8"/><path class="blad" d="M12 14C7.6 14 5 11.4 5 7c4.4 0 7 2.6 7 7z"/>'
                 '<path class="blad" d="M12 12c0-4.2 2.4-6.8 7-6.8 0 4.2-2.4 6.8-7 6.8z"/>',
    }
    k = f' class="{klasse}"' if klasse else ""
    return f'<svg{k} viewBox="0 0 24 24" aria-hidden="true">{paden[naam]}</svg>'


# ---------------------------------------------------------------- hulpjes
def esc(t):
    return html.escape(str(t), quote=True)


def datum_nl(d):
    return f"{d.day} {MAANDEN[d.month - 1]} {d.year}"


def datum_kort(d):
    """Korte datum op een kaart: "1 okt 2026"."""
    return f"{d.day} {MAANDEN_KORT[d.month - 1]} {d.year}"


def is_nieuw(item, vandaag=None):
    """Nieuw tot en met de zesde dag na de publicatiedatum. De site wordt elke ochtend opnieuw gebouwd
    (GitHub Action), dus het teken verdwijnt vanzelf, ook als er niets nieuws verschijnt."""
    vandaag = vandaag or datetime.date.today()
    return 0 <= (vandaag - item.datum).days < NIEUW_DAGEN


def lees_datum(t):
    return datetime.date.fromisoformat(str(t).strip())


def slugify(t):
    t = t.lower()
    for a, b in (("ë", "e"), ("é", "e"), ("è", "e"), ("ï", "i"), ("ö", "o"), ("ü", "u"), ("á", "a")):
        t = t.replace(a, b)
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t


def voor_tekst(voor):
    namen = {"studenten": "studenten", "docenten": "docenten", "student": "studenten", "docent": "docenten"}
    v = [namen.get(x, x) for x in voor]
    if not v:
        return ""
    return "Voor " + (" en ".join(v) if len(v) <= 2 else ", ".join(v[:-1]) + " en " + v[-1])


def voor_kort(voor):
    """Korte vorm van voor wie, voor een smalle kaart: "Studenten en docenten" zonder "Voor"."""
    t = voor_tekst(voor)
    return t[5].upper() + t[6:] if t.startswith("Voor ") and " en " in t else t


# De voetregel van een kaart staat op één regel (Frits, 01-10-2026). Hij toont de lange vorm (volledige
# serienaam, "Voor studenten en docenten") en wisselt naar de korte vorm als de kaart te smal is. Dat doet
# een container query op de kaart; het script schat hier per regel de breedte waaronder dat moet.
# Tekenbreedte bij 16px Roboto Flex: ongeveer 7,7px (400) en 8,1px (500). Plus 28px voor het Nieuw-icoon, en
# 50px extra voor het woord "Nieuw" ernaast als het item nieuw is (expertscan 11-10-2026).
DREMPELS = range(200, 421, 20)     # moet gelijk lopen met de @container-regels in site.css
KAART_SMALST = 230                 # smalste kaart (telefoon van 320px), tekstbreedte in px


def voet_breedte(tekst, vet=False):
    return len(tekst) * (8.1 if vet else 7.7) + 28


def voet_html(item, lang, kort, vet=False, nieuw=False, tijd=""):
    """Voetregel van een kaart: tekst links (lang en kort), de leestijd erachter (klus 559), Nieuw-icoon rechts.
    Op de telefoon staat de leestijd op een eigen regel (css), dus die telt niet mee voor de smalste kaart.
    Geeft (html, klasse)."""
    klasse = ""
    extra = (len(tijd) * 7.7 + 20) if tijd else 0
    if kort and kort != lang:
        nodig = voet_breedte(lang, vet) + 8 + (50 if nieuw else 0) + extra
        drempel = next((d for d in DREMPELS if d >= nodig), None)
        if drempel is None:
            klasse = " altijd-kort"            # te lang voor elke kaart: altijd de korte vorm
        elif nodig > KAART_SMALST:
            klasse = f" past-{drempel}"        # lang vanaf deze breedte, daaronder kort
        tekst = f'<span class="v-lang">{esc(lang)}</span><span class="v-kort">{esc(kort)}</span>'
    else:
        tekst = esc(lang)
        kort = lang
    if voet_breedte(kort, vet) > KAART_SMALST:
        waar = f"series/{item.serie}.md: kaartnaam" if item.is_deel else os.path.basename(item.pad)
        let_op(f"{waar}: '{kort}' past op een smalle kaart niet op één regel")
    span = f'<span class="v-tekst{" serie-voet" if vet else ""}">{tekst}</span>' if lang else ""
    tijd_html = f'<span class="v-tijd">{esc(tijd)}</span>' if tijd else ""
    return f'<p class="voor{" met-tijd" if tijd else ""}">{span}{tijd_html}{NIEUW_ICOON if nieuw else ""}</p>', klasse


def beeldmaat(pad):
    """Breedte en hoogte van een PNG of WebP, zonder extra software."""
    with open(pad, "rb") as f:
        kop = f.read(40)
    if kop[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", kop[16:24])
    if kop[:4] == b"RIFF" and kop[8:12] == b"WEBP":
        soort = kop[12:16]
        if soort == b"VP8X":
            w = 1 + int.from_bytes(kop[24:27], "little")
            h = 1 + int.from_bytes(kop[27:30], "little")
            return w, h
        if soort == b"VP8L":
            b = kop[21:25]
            w = 1 + (((b[1] & 0x3F) << 8) | b[0])
            h = 1 + (((b[3] & 0xF) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6))
            return w, h
        if soort == b"VP8 ":
            w, h = struct.unpack("<HH", kop[26:30])
            return w & 0x3FFF, h & 0x3FFF
    return None


def avatar(naam):
    """Geeft (url, breedte, hoogte) van een avatar uit statisch/assets/img/avatars/."""
    for ext in ("webp", "png"):
        p = os.path.join(STATISCH, "assets", "img", "avatars", f"{naam}.{ext}")
        if os.path.exists(p):
            w, h = beeldmaat(p)
            return f"/assets/img/avatars/{naam}.{ext}", w, h
    let_op(f"avatar '{naam}' niet gevonden in statisch/assets/img/avatars/")
    return None


# ---------------------------------------------------------------- bestanden lezen
def lees_bestand(pad):
    """Leest een bestand met een kopje tussen twee regels '---' (frontmatter)."""
    with open(pad, encoding="utf-8") as f:
        tekst = f.read().replace("\r\n", "\n")
    meta = {}
    if tekst.startswith("---\n"):
        eind = tekst.index("\n---\n", 4)
        for regel in tekst[4:eind].split("\n"):
            if ":" in regel and not regel.strip().startswith("#"):
                k, v = regel.split(":", 1)
                meta[k.strip()] = v.strip()
        tekst = tekst[eind + 5:]
    return meta, tekst


# ---------------------------------------------------------------- markdown
def inline(t):
    """Opmaak binnen een regel: `code`, [links](url), losse https-adressen, **vet**, *cursief*."""
    bewaard = []

    def bewaar(h):
        bewaard.append(h)
        return f"\x00{len(bewaard) - 1}\x00"

    t = re.sub(r"`([^`]+)`", lambda m: bewaar(f"<code>{esc(m.group(1))}</code>"), t)
    t = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)",
               lambda m: bewaar(f'<img src="{esc(m.group(2))}" alt="{esc(m.group(1))}" loading="lazy">'), t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
               lambda m: bewaar(f'<a href="{esc(m.group(2))}">{inline(m.group(1))}</a>'), t)
    t = re.sub(r"(?<![\"'(=])(https?://[^\s<)]+[^\s<).,;:])",
               lambda m: bewaar(f'<a href="{esc(m.group(1))}">{esc(m.group(1))}</a>'), t)
    t = esc(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"(?<![\w])_(?!\s)(.+?)(?<!\s)_(?![\w])", r"<em>\1</em>", t)
    return re.sub(r"\x00(\d+)\x00", lambda m: bewaard[int(m.group(1))], t)


def markdown(tekst, verwijzing=None):
    """Kleine Markdown-omzetter voor wat de artikelen gebruiken.
    verwijzing(soort, regels) maakt van een blok '> [!tutorial]' een verwijsblok."""
    regels = tekst.split("\n")
    uit, i = [], 0
    while i < len(regels):
        r = regels[i]
        if not r.strip():
            i += 1
            continue
        if r.startswith("```"):
            j = i + 1
            while j < len(regels) and not regels[j].startswith("```"):
                j += 1
            uit.append("<pre><code>" + esc("\n".join(regels[i + 1:j])) + "</code></pre>")
            i = j + 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", r)
        if m:
            n, kop = len(m.group(1)), m.group(2).strip()
            eigen = re.search(r"\s*\{#([\w-]+)\}$", kop)   # '## Kop {#anker}' geeft een eigen anker
            anker = eigen.group(1) if eigen else slugify(kop)
            kop = kop[:eigen.start()] if eigen else kop
            uit.append(f'<h{n} id="{anker}">{inline(kop)}</h{n}>')
            i += 1
            continue
        if re.match(r"^(-{3,}|\*{3,})\s*$", r):
            uit.append("<hr>")
            i += 1
            continue
        if r.startswith(">"):
            blok = []
            while i < len(regels) and regels[i].startswith(">"):
                blok.append(re.sub(r"^>\s?", "", regels[i]))
                i += 1
            m = re.match(r"^\[!([a-z-]+)\]\s*(.*)$", blok[0].strip())
            if m and m.group(1) in BESTURINGSSYSTEMEN:
                # Twee os-blokken direct onder elkaar worden één paar: verzamel ze in een lijst.
                h = os_blok(m.group(1), m.group(2), "\n".join(blok[1:]))
                if uit and isinstance(uit[-1], list):
                    uit[-1].append(h)
                else:
                    uit.append([h])
            elif m and verwijzing:
                uit.append(verwijzing(m.group(1), [m.group(2)] + blok[1:]))
            else:
                uit.append("<blockquote>" + markdown("\n".join(blok)) + "</blockquote>")
            continue
        if re.match(r"^\s*([-*+]|\d+\.)\s+", r):
            geordend = bool(re.match(r"^\s*\d+\.", r))
            # Een genummerde lijst die na een codeblok verdergaat, telt door: '2.' geeft <ol start="2">.
            begin = int(re.match(r"^\s*(\d+)\.", r).group(1)) if geordend else 1
            items = []
            while i < len(regels) and regels[i].strip() and not regels[i].startswith("```"):
                m = re.match(r"^\s*([-*+]|\d+\.)\s+(.*)$", regels[i])
                if m:
                    items.append(m.group(2))
                elif items:
                    items[-1] += " " + regels[i].strip()
                i += 1
            tag = "ol" if geordend else "ul"
            start = f' start="{begin}"' if geordend and begin != 1 else ""
            uit.append(f"<{tag}{start}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
            continue
        alinea = []
        while i < len(regels) and regels[i].strip() and not re.match(r"^(#{1,6}\s|>|```|\s*([-*+]|\d+\.)\s+)", regels[i]):
            alinea.append(regels[i].strip())
            i += 1
        uit.append("<p>" + inline(" ".join(alinea)) + "</p>")
    return "\n".join(
        (x[0] if len(x) == 1 else '<div class="os-paar">\n' + "\n".join(x) + "\n</div>")
        if isinstance(x, list) else x for x in uit)


# Instructies per besturingssysteem: '> [!mac] Titel' en '> [!windows] Titel' worden een uitklap,
# standaard dicht. Naam en icoon samen zijn het signaal, niet de kleur.
BESTURINGSSYSTEMEN = {
    "mac": ("Mac", '<path d="M9 9V6.5A2.5 2.5 0 1 0 6.5 9H9zm0 0h6m-6 0v6m6-6V6.5A2.5 2.5 0 1 1 17.5 9H15zm0 0v6m0 0H9m6 0v2.5a2.5 2.5 0 1 0 2.5-2.5H15zm-6 0v2.5A2.5 2.5 0 1 1 6.5 15H9z"/>'),
    "windows": ("Windows", '<rect x="4" y="4" width="16" height="16" rx="1.5"/><path d="M12 4v16M4 12h16"/>'),
}


def os_blok(soort, titel, tekst):
    naam, pad = BESTURINGSSYSTEMEN[soort]
    if not titel.strip():
        let_op(f"blok [!{soort}] zonder titel: zet de titel achter [!{soort}] op dezelfde regel")
    titel_html = f'<span class="os-titel">{inline(titel.strip())}</span>' if titel.strip() else ""
    return f"""<details class="os os-{soort}">
  <summary><span class="os-teken" aria-hidden="true"><svg viewBox="0 0 24 24">{pad}</svg></span><span class="os-naam">{naam}<span class="sr">: </span></span>{titel_html}</summary>
  <div class="os-inhoud">
{markdown(tekst)}
  </div>
</details>"""


# ---------------------------------------------------------------- covers (klus 559, ontwerp Bram)
# Elk item heeft een beeld in één vaste vorm: 16:9, afronding 8 px (14 px in de kop van een artikel), een haarlijn.
# Twee behandelingen houden wisselend beeld rustig (Styleguides/AI-leerlab/DESIGN.md):
#   vol     een 3D-scène of foto die zelf licht en rustig is: vult het kader, met een focuspunt per artikel;
#   plaat   al het andere (schermbeeld, diagram): op munt, linksboven uitgesneden en aflopend over de onderrand;
#   figuur  een teamlid op de plaat, staand op de onderrand, op 86% van de hoogte.
# Kopje: cover (pad onder /assets/img/, of bij figuur de naam van een avatar), cover_soort, cover_focus ("50% 30%"),
# cover_alt en cover_onderschrift (optioneel). Zonder cover neemt het script het eerste beeld uit de tekst op de plaat, en anders de
# avatar als figuur. Alleen een cover die in het kopje staat, komt groot in de kop van het artikel; een beeld
# dat al in de tekst staat, zou daar anders twee keer te zien zijn.
COVER_SOORTEN = ("vol", "plaat", "figuur")
COVER_MAP = "assets/img/cover"      # afgeleide beelden; alleen in public/ (zie maak_coverbeelden)
COVER_VERSIE = 1                    # ophogen als de samenstelling verandert: dan komen er nieuwe bestanden
BEELD_MD = re.compile(r"!\[([^\]]*)\]\((/assets/img/(?!avatars/)[^)\s]+\.(?:webp|png|jpe?g))\)")
BEELD_HTML = re.compile(r'<img\b[^>]*?\bsrc="(/assets/img/(?!avatars/)[^"]+\.(?:webp|png|jpe?g))"[^>]*>')
SCHEMA_MATEN = (("16x9", 1200, 675), ("4x3", 1200, 900), ("1x1", 1200, 1200))   # voor Google, zonder tekst
BEELD_BREEDTES = (800, 1600)        # verkleinde versies voor srcset; een schermbeeld van 3200 px is te zwaar


class Cover:
    def __init__(self, soort, url, pad, alt="", focus="", expliciet=False, avatar_naam=""):
        self.soort = soort
        self.url = url              # /assets/img/... of /assets/img/avatars/...
        self.pad = pad
        self.alt = alt
        self.focus = focus or "50% 50%"
        self.expliciet = expliciet
        self.avatar_naam = avatar_naam
        self.maat = beeldmaat(pad) or (1600, 900)
        self.varianten = []         # [(url, breedte, hoogte)], van klein naar groot (maak_coverbeelden)
        self.schema = {}            # "16x9" -> url

    @property
    def focus_xy(self):
        x, y = (float(v.rstrip("%")) / 100 for v in self.focus.split())
        return min(max(x, 0), 1), min(max(y, 0), 1)

    @property
    def schaal(self):
        return avatar_schaal(self.avatar_naam, self.maat[1]) if self.avatar_naam else 1.0


def lees_focus(t, naam):
    """'50% 30%', '50 30' of '50%' wordt '50% 30%'. Fout: een waarschuwing en het midden."""
    delen = t.replace(",", " ").split()
    try:
        getallen = [float(d.rstrip("%")) for d in delen][:2]
    except ValueError:
        getallen = []
    if not getallen or any(not 0 <= g <= 100 for g in getallen):
        let_op(f"{naam}: cover_focus '{t}' begrijp ik niet; schrijf twee percentages, bv. '50% 30%'")
        return "50% 50%"
    if len(getallen) == 1:
        getallen.append(50.0)
    return " ".join(f"{g:g}%" for g in getallen)


def beelden_in_tekst(item):
    """[(alt, url)] van de beelden in de tekst, in volgorde (geen avatars)."""
    if item.vorm == "md":
        return BEELD_MD.findall(item.tekst)
    uit = []
    for m in BEELD_HTML.finditer(item.tekst):
        alt = re.search(r'\balt="([^"]*)"', m.group(0))
        uit.append((html.unescape(alt.group(1)) if alt else "", m.group(1)))
    return uit


def figuur_cover(naam, expliciet=False):
    a = avatar(naam) if naam else None
    if not a:
        return None
    return Cover("figuur", a[0], os.path.join(STATISCH, a[0].lstrip("/")), expliciet=expliciet, avatar_naam=naam)


def lees_cover(item):
    m = item.meta
    naam = os.path.basename(item.pad)
    soort = m.get("cover_soort", "").strip().lower()
    bron = m.get("cover", "").strip()
    if soort and soort not in COVER_SOORTEN:
        let_op(f"{naam}: cover_soort '{soort}' bestaat niet (kies vol, plaat of figuur)")
        soort = ""
    focus = lees_focus(m["cover_focus"], naam) if m.get("cover_focus", "").strip() else ""
    beelden = beelden_in_tekst(item)
    in_tekst = {u: a for a, u in beelden}
    if bron:
        if soort == "figuur" or ("/" not in bron and "." not in bron):
            c = figuur_cover(bron, expliciet=True)
            if c:
                return c
        else:
            url = bron if bron.startswith("/") else f"/assets/img/{bron}"
            pad = os.path.join(STATISCH, url.lstrip("/"))
            if os.path.exists(pad) and beeldmaat(pad):
                return Cover(soort or "plaat", url, pad, alt=m.get("cover_alt", "").strip() or in_tekst.get(url, ""),
                             focus=focus, expliciet=True)
            let_op(f"{naam}: cover {bron} niet gevonden in statisch/ (of geen webp/png)")
    elif soort == "figuur":
        return figuur_cover(item.avatar)
    # Zonder eigen cover (de bestaande artikelen, klus 559): het eerste beeld uit de tekst op de plaat, anders het figuur.
    for alt, url in beelden:
        pad = os.path.join(STATISCH, url.lstrip("/"))
        if os.path.exists(pad) and beeldmaat(pad):
            return Cover(soort if soort in ("vol", "plaat") else "plaat", url, pad, alt=alt, focus=focus)
    return figuur_cover(item.avatar)


# Waar een cover staat en hoe breed hij daar ongeveer wordt: voor sizes, zodat de browser het lichtste bestand kiest.
COVER_SIZES = {
    "kop": "(max-width: 640px) 100vw, 880px",
    "uitgelicht": "(max-width: 820px) calc(100vw - 64px), 620px",
    "groot": "(max-width: 1000px) calc(100vw - 64px), 560px",
    "kaart": "(max-width: 640px) 80vw, 360px",
    "rij": "(max-width: 640px) 112px, 224px",
    "cursus": "(max-width: 640px) 100vw, 480px",
}


def cover_html(item, plek, lui=True):
    """De cover als echte img met breedte en hoogte (vindbaar, geen verspringende opmaak). In een kaart of rij
    staat de titel ernaast, dus alt is leeg; in de kop van een artikel de beschrijving van het beeld.
    De cover onder de kop laadt meteen (lui=False), alle andere pas als ze in beeld komen."""
    c = item.cover
    if not c:
        if plek in ("kaart", "rij", "uitgelicht", "groot"):
            # Zonder beeld en zonder figuur: het soort-icoon groot op de plaat, mos op inkt (DESIGN.md).
            return f'<div class="cover icoon"><span>{icoon("serie" if item.is_deel else item.soort if item.soort in SOORTEN else "uitleg")}</span></div>'
        return ""
    laden = ' loading="lazy" decoding="async"' if lui else ' fetchpriority="high"'
    if c.soort == "figuur":
        w, h = c.maat
        stijl = f' style="--schaal: {c.schaal:.3f}"' if abs(c.schaal - 1) > 0.005 else ""
        img = per_stand(f'<img src="{c.url}" width="{w}" height="{h}" alt=""{laden}{stijl}>', avatar_donker(c.avatar_naam))
        return f'<div class="cover figuur">{img}</div>'
    url, w, h = c.varianten[-1] if c.varianten else (c.url, *c.maat)
    srcset = ""
    if len(c.varianten) > 1:
        srcset = (' srcset="' + ", ".join(f"{u} {b}w" for u, b, _ in c.varianten)
                  + f'" sizes="{COVER_SIZES.get(plek, "100vw")}"')
    alt = esc(c.alt) if plek in ("kop", "cursus") else ""
    stijl = f' style="--focus: {c.focus}"' if c.soort == "vol" and c.focus != "50% 50%" else ""
    return f'<div class="cover {c.soort}"{stijl}><img src="{url}"{srcset} width="{w}" height="{h}" alt="{alt}"{laden}></div>'


def schema_beeld(item):
    """image voor schema.org: de cover zonder tekst in 16:9, 4:3 en 1:1 (Google kiest), anders de deelafbeelding."""
    c = item.cover
    if c and len(c.schema) == len(SCHEMA_MATEN):
        return [ADRES + c.schema[k] for k, _, _ in SCHEMA_MATEN]
    return ADRES + deelbeeld(item.slug)


def _pil():
    try:
        from PIL import Image, ImageDraw
        return Image, ImageDraw
    except Exception:   # noqa: BLE001  geen Pillow (bijvoorbeeld de ochtendbouw): dan de vorige bestanden
        return None


def _open_rgb(pad):
    Image, _ = _pil()
    im = Image.open(pad)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        grond = Image.new("RGB", im.size, (255, 255, 255))
        grond.paste(im, mask=im.split()[-1])
        return grond
    return im.convert("RGB")


def _vul(im, b, h, fx=0.5, fy=0.5):
    """object-fit: cover met object-position fx fy, zoals de css."""
    Image, _ = _pil()
    s = max(b / im.width, h / im.height)
    nb, nh = max(b, round(im.width * s)), max(h, round(im.height * s))
    im = im.resize((nb, nh), Image.LANCZOS)
    x, y = round((nb - b) * fx), round((nh - h) * fy)
    return im.crop((x, y, x + b, y + h))


def _componeer(c, b, h):
    """De cover zonder tekst als los beeld, in de behandeling van de site (voor schema.org)."""
    Image, ImageDraw = _pil()
    munt, lijn = (0xE4, 0xF1, 0xE8), (0xDD, 0xE2, 0xDA)
    if c.soort == "vol":
        return _vul(_open_rgb(c.pad), b, h, *c.focus_xy)
    doek = Image.new("RGB", (b, h), munt)
    if c.soort == "plaat":
        # css: padding 7% boven en 9% opzij; percentages van padding rekenen altijd met de breedte
        zij, boven = round(b * .09), round(b * .07)
        bb, bh = b - 2 * zij, h - boven
        r = max(4, round(b * .012))
        beeld = _vul(_open_rgb(c.pad), bb, bh, 0, 0)
        masker = Image.new("L", (bb, bh), 0)
        ImageDraw.Draw(masker).rounded_rectangle((0, 0, bb - 1, bh + 2 * r), radius=r, fill=255)
        doek.paste(beeld, (zij, boven), masker)
        ImageDraw.Draw(doek).rounded_rectangle((zij - 1, boven - 1, zij + bb, h + 2 * r), radius=r + 1, outline=lijn, width=2)
        return doek
    av = Image.open(c.pad).convert("RGBA")
    hoogte = round(h * min(.98, .86 * c.schaal))
    breedte = round(av.width * hoogte / av.height)
    av = av.resize((breedte, hoogte), Image.LANCZOS)
    doek.paste(av, ((b - breedte) // 2, h - hoogte), av)
    return doek


def maak_coverbeelden(items, oud):
    """Verkleinde versies (srcset) en de drie beelden voor schema.org, naar public/assets/img/cover/.
    De naam bevat een vingerafdruk van bron en instelling: een bestand dat er al was (uit de vorige bouw, map oud),
    gaat ongewijzigd mee. Pillow is alleen nodig voor een nieuw of gewijzigd beeld; zonder Pillow (de ochtendbouw
    op GitHub) gebruikt de site wat er al was, en anders het bronbestand en de deelafbeelding."""
    doel = os.path.join(UIT, COVER_MAP)
    os.makedirs(doel, exist_ok=True)
    pil = _pil()
    ontbreekt = 0
    for item in items:
        c = item.cover
        if not c:
            continue
        with open(c.pad, "rb") as f:
            vinger = hashlib.sha1(f.read()).hexdigest()

        def bestand(sleutel, maak):
            nonlocal ontbreekt
            h = hashlib.sha1(f"{vinger}|{c.soort}|{c.focus}|{sleutel}|{COVER_VERSIE}".encode()).hexdigest()[:10]
            naam = f"{item.slug}-{sleutel}-{h}.webp"
            pad = os.path.join(doel, naam)
            if oud and os.path.exists(os.path.join(oud, naam)):
                shutil.copy2(os.path.join(oud, naam), pad)
            elif pil:
                maak().save(pad, "WEBP", quality=82, method=6)
            else:
                ontbreekt += 1
                return None
            return f"/{COVER_MAP}/{naam}"

        if c.soort != "figuur":
            w, h = c.maat
            for b in BEELD_BREEDTES:
                if w > b:
                    nh = round(h * b / w)
                    u = bestand(f"{b}w", lambda b=b, nh=nh: _open_rgb(c.pad).resize((b, nh), pil[0].LANCZOS))
                    if u:
                        c.varianten.append((u, b, nh))
            if c.varianten and w <= BEELD_BREEDTES[-1]:
                c.varianten.append((c.url, w, h))      # kleiner dan de grootste maat: het bronbestand zelf
        for sleutel, b, h in SCHEMA_MATEN:
            u = bestand(sleutel, lambda b=b, h=h: _componeer(c, b, h))
            if u:
                c.schema[sleutel] = u
    if ontbreekt:
        let_op(f"{ontbreekt} coverbeelden ontbreken en Pillow staat er niet: bouw op de Mac (python3 bouw.py)")


# ---------------------------------------------------------------- items
class Item:
    """Eén pagina onder /leren/ (of later /tools/): een artikel, tutorial of tool."""

    def __init__(self, pad, map_):
        self.pad = pad
        self.meta, self.tekst = lees_bestand(pad)
        naam, ext = os.path.splitext(os.path.basename(pad))
        self.slug = self.meta.get("adres", naam)
        self.vorm = "html" if ext == ".html" else "md"
        m = self.meta
        self.concept = m.get("status", "live").lower() == "concept"
        self.url = f"/test/{self.slug}/" if self.concept else f"/{map_}/{self.slug}/"
        self.soort = m.get("soort", "uitleg")
        self.voor = [x.strip() for x in m.get("voor", "").split(",") if x.strip()]
        self.datum = lees_datum(m["datum"]) if m.get("datum") else datetime.date.today()
        self.bijgewerkt = lees_datum(m["bijgewerkt"]) if m.get("bijgewerkt") else self.datum
        self.avatar = m.get("avatar", "")
        # uitgelicht: ja        -> groot bovenaan de beginpagina
        # uitgelicht: categorie -> de grote kaart in het blok van zijn categorie op de beginpagina (Frits, 02-10-2026)
        u = m.get("uitgelicht", "").strip().lower()
        self.uitgelicht = u in ("ja", "yes", "true")
        self.uitgelicht_categorie = u == "categorie"
        # Categorie (slug uit site.json), onderwerpen (tags) en een plek in een serie.
        cat = m.get("categorie", "").strip()
        self.categorie = next((c for c in CATEGORIEEN if cat.lower() in (c, CATEGORIEEN[c]["naam"].lower())), cat)
        self.tags = [t.strip().lower() for t in m.get("tags", "").split(",") if t.strip()]
        self.serie = m.get("serie", "").strip()
        self.deel = None
        if m.get("deel", "").strip():
            try:
                self.deel = int(m["deel"])
            except ValueError:
                let_op(f"{os.path.basename(pad)}: deel '{m['deel']}' is geen getal")
        # Een stap in een cursus (soort: cursus in het seriebestand, klus 402). Staptitel, resultaat, doetijd
        # en klaar_als staan in het seriebestand, niet hier: de artikelen komen uit de contentkalender.
        # lees_series vult ze in (Serie.zet_stap).
        self.staptitel = self.resultaat = self.klaar_als = ""
        self.doetijd = None
        self.map = map_
        self.titel = m.get("titel", "")
        self.transparantie = m.get("transparantie", "")
        self.woorden = 0
        if self.vorm == "md":
            self._lees_markdown()
        self.cover = lees_cover(self)
        self.seotitel = m.get("seotitel", self.titel)
        self.beschrijving = m.get("beschrijving", "")
        self.kaarttekst = m.get("kaarttekst", self.beschrijving)
        self.lede = m.get("lede", "")
        if not self.titel:
            let_op(f"{os.path.basename(pad)}: geen titel")
        if not self.beschrijving:
            let_op(f"{os.path.basename(pad)}: geen beschrijving (meta description)")
        if len(self.seotitel) + len(" · AI-leerlab") > 65:
            let_op(f"{os.path.basename(pad)}: seotitel is lang ({len(self.seotitel)} tekens), Google kort hem af")
        if len(self.beschrijving) > 160:
            let_op(f"{os.path.basename(pad)}: beschrijving is lang ({len(self.beschrijving)} tekens)")

    def _lees_markdown(self):
        t = self.tekst.strip("\n")
        m = re.match(r"^#\s+(.+)\n", t)
        if m:
            self.titel = self.titel or m.group(1).strip()
            t = t[m.end():].lstrip("\n")
        # Een losse regel "Frits Coers, docent bij Windesheim" direct onder de titel valt weg: Frits is de
        # enige auteur, dus de naam boven elk artikel zegt niets (Frits, 01-10-2026). Hij blijft author in
        # schema.org. Alleen precies op die plek en alleen een korte regel; een alinea die met zijn naam
        # begint, blijft staan.
        eerste = t.split("\n\n", 1)
        if re.fullmatch(r"Frits Coers(,[^\n]{0,80})?", eerste[0].strip()):
            t = eerste[1] if len(eerste) > 1 else ""
        # De GenAI-vermelding onderaan (na de laatste '---') gaat naar een eigen blok.
        delen = re.split(r"\n-{3,}\s*\n", t)
        if len(delen) > 1 and "Transparantie" in delen[-1]:
            self.transparantie = delen[-1].strip()
            t = "\n---\n".join(delen[:-1])
        self.tekst = t
        self.woorden = len(re.findall(r"\w+", t))

    @property
    def soortlabel(self):
        return SOORTEN.get(self.soort, (self.soort.capitalize(),))[0]

    @property
    def kaartlabel(self):
        """Het woord in de labelregel: de categorie, met de korte vorm uit site.json ("label", bijvoorbeeld
        "Praktijk"). Een tool houdt "Tool"; zonder categorie blijft de soort staan (Frits, klus 402). Het veld
        soort blijft voor het filter op Leren en voor learningResourceType in de JSON-LD."""
        c = CATEGORIEEN.get(self.categorie)
        if self.soort == "tool" or not c:
            return self.soortlabel
        return c.get("label") or c["naam"]

    @property
    def minuten(self):
        """Leestijd van een artikel in minuten: 220 woorden per minuut, minstens één."""
        return max(1, -(-self.woorden // 220)) if self.woorden else 0    # hele minuten, naar boven (DESIGN.md)

    @property
    def leestijd(self):
        """Wat er in de voetregel achter voor wie staat (Bram, klus 559): "8 min lezen" bij een artikel,
        bij een tutorial het aantal stappen uit het kopje ("Vier stappen"), bij een tool niets (DESIGN.md)."""
        if self.vorm == "md":
            return f"{self.minuten} min lezen"
        if self.soort == "tutorial":
            return self.meta.get("duur", "").strip()
        return ""

    @property
    def is_deel(self):
        """Een deel van een zichtbare serie (een serie verschijnt pas met één gepubliceerd deel)."""
        return bool(self.serie and self.deel and self.serie in STAAT["series"])

    @property
    def is_stap(self):
        """Een deel van een zichtbare cursus: dan krijgt de kop "Stap 3 van 6", Klaar als en vorige/volgende."""
        return self.is_deel and STAAT["series"][self.serie].cursus

    @property
    def stap_titel(self):
        """De titel in de cursusweergave: de staptitel van Kamiel, anders de titel van het artikel."""
        return self.staptitel or self.titel

    @property
    def categorie_info(self):
        return CATEGORIEEN.get(self.categorie)


# Wat er zichtbaar is, berekend in bouw(): alleen series met een gepubliceerd deel, categorieën
# met artikelen en onderwerpen vanaf ONDERWERP_DREMPEL artikelen krijgen een pagina en een link.
STAAT = {"series": {}, "categorieen": {}, "onderwerpen": {}, "tools": [], "apps": []}
GEPLAND = []   # artikelen met een datum in de toekomst: nog niet op de site, wel nodig voor "Deel 6 verschijnt op ..."


def lees_items():
    items = []
    GEPLAND.clear()
    for map_ in ("leren", "tools"):
        d = os.path.join(INHOUD, map_)
        if not os.path.isdir(d):
            continue
        for naam in sorted(os.listdir(d)):
            if naam.startswith((".", "_")) or not naam.endswith((".md", ".html")):
                continue
            item = Item(os.path.join(d, naam), map_)
            # Gepland publiceren: een artikel met een datum in de toekomst gaat pas op die dag
            # online. De GitHub Action bouwt elke ochtend (zie README, "Gepland publiceren").
            if item.datum > datetime.date.today() and not item.concept:
                GEPLAND.append(item)
                continue
            items.append(item)
    return items


# ---------------------------------------------------------------- series
STAPVELDEN = ("staptitel", "resultaat", "doetijd", "klaar_als")   # per stap in het seriebestand (klus 402)


class Serie:
    """Een serie: inhoud/series/<naam>.md met een kopje en de tekst voor "Over deze serie".
    De delen zijn gewone artikelen met 'serie: <naam>' en 'deel: <nummer>' in hun kopje."""

    def __init__(self, pad):
        self.pad = pad
        self.meta, tekst = lees_bestand(pad)
        m = self.meta
        self.slug = os.path.splitext(os.path.basename(pad))[0]
        self.url = f"/series/{self.slug}/"
        self.titel = m.get("titel", self.slug.capitalize())
        self.seotitel = m.get("seotitel", self.titel)
        self.beschrijving = m.get("beschrijving", "")
        self.lede = m.get("lede", self.beschrijving)
        self.categorie = m.get("categorie", "").strip()
        self.avatar = m.get("avatar", "")
        # Korte naam voor de voetregel van een kaart en het kruimelpad op mobiel. Zonder: de titel.
        self.kaartnaam = m.get("kaartnaam", "").strip() or self.titel
        self.ritme = m.get("ritme", "").strip()          # "elke week"
        self.dag = m.get("dag", "").strip()              # "donderdag", optioneel
        self.lopend = m.get("status", "lopend").strip().lower() != "afgerond"
        # Optioneel het geplande aantal delen: alleen dan staat er "deel 3 van 7" (Bram, 08-10-2026).
        self.aantal = None
        if m.get("delen", "").strip():
            try:
                self.aantal = int(m["delen"])
            except ValueError:
                let_op(f"series/{self.slug}.md: delen '{m['delen']}' is geen getal")
        self.over = tekst.strip()
        self.delen = []      # gepubliceerd, op volgorde
        self.gepland = []    # datum in de toekomst, op volgorde
        # Cursus (Leerpad, Frits 08-11-2026, klus 402; DESIGN.md Cursuspagina). Een serie waarin je iets bouwt.
        # Alle teksten staan hier en in de delen, niet in het script: belofte (lede), voor_wie, voorkennis_geen,
        # voorkennis (regels gescheiden door |, elk eventueel met [icoon] ervoor), route_intro, eind_titel,
        # eind_tekst, beeld met beeld_alt en beeld_onderschrift, doelgroep (educationalRole voor schema.org).
        self.cursus = m.get("soort", "").strip().lower() == "cursus"
        self.voor_wie = m.get("voor_wie", "").strip()
        self.voorkennis_geen = m.get("voorkennis_geen", "").strip()
        self.voorkennis = []
        for regel in (x.strip() for x in m.get("voorkennis", "").split("|")):
            r = re.match(r"\[(\w+)\]\s*(.+)", regel)
            if r:
                self.voorkennis.append((r.group(1), r.group(2)))
            elif regel:
                self.voorkennis.append(("vink", regel))
        self.route_intro = m.get("route_intro", "").strip()
        self.eind_titel = m.get("eind_titel", "").strip()
        self.eind_tekst = m.get("eind_tekst", "").strip()
        self.beeld_onderschrift = m.get("beeld_onderschrift", "").strip()
        self.doelgroep = m.get("doelgroep", "").strip()
        self.cover = SERIE_COVERS.get(self.slug)
        # Hooguit één zijpad (DESIGN.md, Route): een stap die niet nodig is voor de stappen erna.
        self.zijpad = self.zijpad_na = None
        z = m.get("zijpad", "").strip()
        if z:
            if not z.isdigit():
                let_op(f"series/{self.slug}.md: zijpad '{z}' is geen stapnummer (hooguit één zijpad per cursus)")
            else:
                self.zijpad = int(z)
                na = m.get("zijpad_na", "").strip()
                self.zijpad_na = int(na) if na.isdigit() else None
        # Per stap, gekoppeld aan het adres van het artikel (de bestandsnaam zonder .md):
        #   <adres>.staptitel, <adres>.resultaat, <adres>.doetijd (minuten, een schatting) en optioneel
        #   <adres>.klaar_als, als "Klaar als" iets anders moet zeggen dan het resultaat. De teksten zijn van Kamiel.
        # Ze staan hier en niet in het artikel: een artikel verandert alleen via de contentkalender.
        self.stapvelden = {}
        for k, v in m.items():
            adres, punt, veld = k.rpartition(".")
            if punt and veld in STAPVELDEN:
                self.stapvelden.setdefault(adres, {})[veld] = v.strip()
            elif punt:
                let_op(f"series/{self.slug}.md: onbekend stapveld '{veld}' bij {adres}")
        # Eén veld om de staptitels ook als kop van de artikelen te gebruiken (Frits, 08-11-2026: ja).
        self.staptitel_als_kop = m.get("staptitel_als_kop", "nee").strip().lower() in ("ja", "yes", "true")
        if len(self.seotitel) + len(" · AI-leerlab") > 65:
            let_op(f"series/{self.slug}.md: seotitel is lang ({len(self.seotitel)} tekens), Google kort hem af; "
                   "zet een eigen seotitel")
        if self.categorie and self.categorie not in CATEGORIEEN:
            let_op(f"series/{self.slug}.md: onbekende categorie '{self.categorie}'")
        if not self.beschrijving:
            let_op(f"series/{self.slug}.md: geen beschrijving (meta description)")

    def zet_stap(self, item):
        """Staptitel, resultaat, doetijd en klaar_als uit dit seriebestand op het artikel."""
        v = self.stapvelden.get(item.slug, {})
        item.staptitel = v.get("staptitel", "")
        item.resultaat = v.get("resultaat", "")
        item.klaar_als = v.get("klaar_als", "") or item.resultaat
        item.doetijd = None
        if v.get("doetijd"):
            try:
                item.doetijd = int(v["doetijd"])
            except ValueError:
                let_op(f"series/{self.slug}.md: doetijd '{v['doetijd']}' bij {item.slug} is geen aantal minuten")

    @property
    def label(self):
        if not self.lopend:
            return "Serie · afgerond"
        return f"Serie · {self.ritme}" if self.ritme else "Serie"

    @property
    def eerstvolgende(self):
        """Het eerstvolgende geplande deel (vroegste datum), alleen bij een lopende serie. Daarvan tonen we
        alleen nummer en datum, nooit de titel: werktitels veranderen (Bram, 08-10-2026)."""
        if not self.lopend or not self.gepland:
            return None
        return min(self.gepland, key=lambda x: (x.datum, x.deel))

    @property
    def nieuwste(self):
        """Het deel dat het laatst verscheen (datum), niet per se het hoogste nummer."""
        return max(self.delen, key=lambda x: (x.datum, x.deel))

    @property
    def stappen(self):
        """Alle stappen van een cursus in volgorde: verschenen en (bij een lopende serie) gepland."""
        return sorted(self.delen + (self.gepland if self.lopend else []), key=lambda x: x.deel)

    @property
    def aantal_stappen(self):
        return max(len(self.stappen), self.aantal or 0)

    def na(self, x):
        """De stap waarop x voortbouwt: bij het zijpad zijpad_na, anders de vorige stap van de hoofdlijn."""
        if x.deel == self.zijpad:
            return self.zijpad_na
        eerder = [y.deel for y in self.stappen if y.deel < x.deel and y.deel != self.zijpad]
        return max(eerder) if eerder else None

    def buren(self, item):
        """(vorige, volgende, gepland) rond een deel; gepland alleen als er geen volgende uit is."""
        i = self.delen.index(item)
        vorige = self.delen[i - 1] if i > 0 else None
        volgende = self.delen[i + 1] if i + 1 < len(self.delen) else None
        gepland = self.eerstvolgende if not volgende else None
        return vorige, volgende, gepland


def lees_series(items):
    """Leest inhoud/series/*.md en hangt de delen eraan. Alleen een serie met minstens één
    gepubliceerd deel komt in STAAT["series"]; de rest blijft onzichtbaar (geen menu, geen sitemap)."""
    alle = {}
    d = os.path.join(INHOUD, "series")
    if os.path.isdir(d):
        for naam in sorted(os.listdir(d)):
            if naam.endswith(".md") and not naam.startswith((".", "_")):
                s = Serie(os.path.join(d, naam))
                alle[s.slug] = s
    for item in items + GEPLAND:
        if item.serie and item.serie not in alle:
            let_op(f"{os.path.basename(item.pad)}: serie '{item.serie}' bestaat niet (geen inhoud/series/{item.serie}.md)")
            continue
        if item.serie and not item.deel:
            let_op(f"{os.path.basename(item.pad)}: serie '{item.serie}' zonder deelnummer (zet 'deel: 1' in het kopje)")
            continue
        if item.deel and not item.serie:
            let_op(f"{os.path.basename(item.pad)}: deel {item.deel} zonder serie")
            continue
        if item.serie:
            alle[item.serie].zet_stap(item)
        if not item.serie or item.concept:
            continue
        s = alle[item.serie]
        (s.gepland if item in GEPLAND else s.delen).append(item)
    adressen = {x.slug for x in items + GEPLAND}
    for s in alle.values():
        for adres in s.stapvelden:
            if adres not in adressen:
                let_op(f"series/{s.slug}.md: stapvelden voor '{adres}', maar dat artikel bestaat niet")
        s.delen.sort(key=lambda x: x.deel)
        s.gepland.sort(key=lambda x: (x.deel, x.datum))
        nummers = [x.deel for x in s.delen + s.gepland]
        for n in sorted(set(nummers)):
            if nummers.count(n) > 1:
                let_op(f"serie '{s.slug}': deel {n} komt twee keer voor")
        if s.cursus:
            controleer_cursus(s)
    return {k: s for k, s in alle.items() if s.delen}


def controleer_cursus(s):
    """Waarschuwingen voor een cursus, en de schakelaar staptitel_als_kop."""
    for x in s.delen + s.gepland:
        naam = os.path.basename(x.pad)
        for veld in ("staptitel", "resultaat", "doetijd"):
            if not getattr(x, veld):
                let_op(f"{naam}: stap in de cursus '{s.slug}' zonder {veld}")
        if s.staptitel_als_kop and x.staptitel:
            x.titel = x.staptitel
    nummers = {x.deel for x in s.delen + s.gepland}
    if s.zijpad and s.zijpad not in nummers:
        let_op(f"series/{s.slug}.md: zijpad {s.zijpad} is geen stap van deze cursus")
    if s.zijpad and not s.zijpad_na:
        let_op(f"series/{s.slug}.md: zijpad zonder zijpad_na (na welke stap kan het?)")
    if not s.cover:
        let_op(f"series/{s.slug}.md: cursus zonder beeld (het eindresultaat in de kop)")
    for veld in ("voor_wie", "eind_titel"):
        if not getattr(s, veld):
            let_op(f"series/{s.slug}.md: cursus zonder {veld}")


SERIE_COVERS = {}   # slug -> Cover: het beeld in de kop van een cursus, gelezen vóór maak_coverbeelden


def lees_serie_covers():
    """Het beeld van een cursus (beeld: in het seriebestand) als Cover, zodat maak_coverbeelden er net als bij een
    artikel kleinere versies en de beelden voor schema.org van maakt. Geeft nepitems voor maak_coverbeelden."""
    SERIE_COVERS.clear()
    d = os.path.join(INHOUD, "series")
    nep = []
    if not os.path.isdir(d):
        return nep
    for naam in sorted(os.listdir(d)):
        if not naam.endswith(".md") or naam.startswith((".", "_")):
            continue
        m, _ = lees_bestand(os.path.join(d, naam))
        bron = m.get("beeld", "").strip()
        if not bron:
            continue
        slug = naam[:-3]
        url = bron if bron.startswith("/") else f"/assets/img/{bron}"
        pad = os.path.join(STATISCH, url.lstrip("/"))
        if not (os.path.exists(pad) and beeldmaat(pad)):
            let_op(f"series/{naam}: beeld {bron} niet gevonden in statisch/ (of geen webp/png)")
            continue
        c = Cover("plaat", url, pad, alt=m.get("beeld_alt", "").strip(), expliciet=True)
        SERIE_COVERS[slug] = c
        nep.append(types.SimpleNamespace(cover=c, slug=f"serie-{slug}"))
    return nep


def controleer_kopje(item):
    """Waarschuwingen voor categorie, onderwerpen en de naam van een artikel."""
    naam = os.path.basename(item.pad)
    if item.map != "leren":
        return
    if not item.categorie:
        let_op(f"{naam}: geen categorie (kies uit {', '.join(CATEGORIEEN)})")
    elif item.categorie not in CATEGORIEEN:
        let_op(f"{naam}: onbekende categorie '{item.categorie}' (kies uit {', '.join(CATEGORIEEN)})")
    for t in item.tags:
        if t not in ONDERWERPEN:
            let_op(f"{naam}: onbekend onderwerp '{t}' (de lijst staat in site.json)")
    if len(item.tags) > MAX_TAGS:
        let_op(f"{naam}: {len(item.tags)} onderwerpen, hooguit {MAX_TAGS}")
    if item.slug in CATEGORIEEN:
        let_op(f"{naam}: heet als een categorie; /leren/{item.slug}/ is de categoriepagina. Kies een andere naam")


# ---------------------------------------------------------------- onderdelen
def soort_label(item):
    """Het label boven een kaart of titel: soort, of bij een seriedeel "Deel 3" met het serie-icoon."""
    if item.is_deel:
        return f'{icoon("serie")}<span class="serie-deel">Deel {item.deel}</span>'
    return f"{icoon(item.soort)}{esc(item.kaartlabel)}"


# "Nieuw" is een klein icoon rechts in de voetregel (Frits, 01-10-2026: minder nadruk dan het blokje in de
# labelregel), met het woord ernaast: alleen bij muisover was de betekenis niet te vinden (expertscan 11-10-2026).
NIEUWSTE_WOORD = '<span class="nieuwste-woord">Nieuwste deel</span>'
NIEUW_ICOON = ('<span class="nieuw-icoon">' + icoon("nieuw") + '<span>Nieuw</span></span>')


def datum_pill(item):
    """De publicatiedatum als kleine pill rechts in de labelregel van een kaart."""
    return f'<time class="datum-pill" datetime="{item.datum.isoformat()}">{datum_kort(item.datum)}</time>'


def kaart_label(item):
    """Labelregel van een kaart: de categorie ("Didactiek", "Praktijk"), een tool "Tool" (klus 402). Een seriedeel
    krijgt "<categorie> · deel 3";
    het deelnummer staat vóór de titel en de serienaam onderaan (Bram, 01-10-2026)."""
    if item.is_stap:
        # Een stap uit een cursus: het label "Cursus" met het serie-icoon (DESIGN.md, Kop van een stap).
        return f"{icoon('serie')}Cursus<span aria-hidden=\"true\">· stap {item.deel}</span>"
    if item.is_deel:
        # "deel 3" erbij, zodat het cijfer in het vakje een betekenis heeft (expertscan 11-10-2026). Voor een
        # schermlezer verborgen: die hoort "Deel 3:" al in de titel.
        return f"{icoon('serie')}{esc(item.kaartlabel)}<span aria-hidden=\"true\">· deel {item.deel}</span>"
    return f"{icoon(item.soort)}{esc(item.kaartlabel)}"


def titel_html(item):
    """De titel, bij een seriedeel met het nummer ervoor. Een schermlezer leest "Deel 3: titel".
    Het nummer staat in een vierkantje zoals de haltes in de serierij (Frits, 08-10-2026); de titel
    in een eigen span, zodat de onderstreping bij hover niet door het vierkantje loopt."""
    if item.is_deel:
        return (f'<span class="nr"><span class="sr">Deel </span>{item.deel}<span class="sr">: </span></span>'
                f'<span class="nr-titel">{esc(item.titel)}</span>')
    return esc(item.titel)


def tegel_etiket(item):
    """Het etiket op een tegel: één woord of twee, de categorie of de soort (DESIGN.md, Etiket)."""
    if item.is_stap:
        return f"Cursus · stap {item.deel}"
    if item.is_deel:
        return f"Serie · deel {item.deel}"
    return item.kaartlabel


def kaart(item, nieuw=False, tag="li", kop=3, uitleg=True, breed=False, auteur=True, attr=""):
    """Een tegel (Fris licht, klus 1473). Met eigen beeld: wit met dunne rand, het beeld binnen 12px. Zonder:
    lichtgroen met de figuur op de onderrand. Daaronder etiket, titel en datum met auteur. De hele tegel is één
    link; de titel is geen kop (DESIGN.md, Vindbaarheid). breed: twee kolommen in het mozaïek van de beginpagina,
    dan staat ook de korte tekst erbij. auteur=False op de auteurspagina."""
    c = item.cover
    foto = bool(c and c.soort in ("vol", "plaat"))
    if foto:
        beeld = cover_html(item, "kaart").replace('class="cover ', 'class="tg-beeld cover ', 1)
    else:
        naam = item.avatar or (item.categorie_info or {}).get("avatar", "")
        beeld = f'<div class="tg-beeld tg-fig">{avatar_img(naam, "") if naam else ""}</div>'
    kort = f'<span class="tg-kort">{esc(item.kaarttekst)}</span>' if (breed and uitleg and item.kaarttekst) else ""
    wie = f" · {esc(auteur_van(item)['naam'])}" if auteur else ""
    klasse = f"tg {'tg-w' if foto else 'tg-m'}{' breed' if breed else ''}"
    return f"""<{tag} class="{klasse}"{attr}><a class="tg-a" href="{item.url}">{beeld}<div class="tg-tekst"><span class="etiket">{esc(tegel_etiket(item))}</span><span class="tg-titel"><span>{titel_html(item)}</span></span>{kort}<span class="tg-meta"><time datetime="{item.datum.isoformat()}">{datum_nl(item.datum)}</time>{wie}</span></div></a></{tag}>"""


def raster(items, nieuw=False, kop="", niveau=3):
    """Kaarten in een raster. Met nieuw=True krijgen items van de afgelopen NIEUW_DAGEN het teken
    (alleen op de beginpagina). kop is het id van een zichtbare kop boven het raster. niveau is het kopniveau
    van de kaarttitels: 2 op een lijstpagina die direct onder de h1 begint, anders slaat de pagina een niveau
    over (axe-core, expertscan 11-10-2026)."""
    attr = f' aria-labelledby="{kop}"' if kop else ""
    return f'<ul class="rooster"{attr}>\n' + "\n".join(kaart(x, nieuw and is_nieuw(x), kop=niveau) for x in items) + "\n</ul>"


def figuur(naam):
    """Het teamlid in een avatarwaarde: 'job-bouwen' wordt 'job'. De versie (rust, rol, bouwen) telt niet mee."""
    return naam.split("-", 1)[0] if naam else ""


def avatar_schaal(naam, h):
    """Hoe hoog dit bestand is ten opzichte van de rustpose van dezelfde figuur. Een expressie staat op de
    schaal van rust (still 1635 px wordt 560 px), dus blij met opgeheven armen is hoger dan 560. De css
    vermenigvuldigt de vaste hoogte met deze factor, zodat het lijf even groot blijft en niet het bestand
    (Bram, 03-10-2026). Rust en de rol-bestanden van de site zijn 560 hoog en geven 1."""
    rust = os.path.join(STATISCH, "assets", "img", "avatars", f"{figuur(naam)}-rust.webp")
    if not os.path.exists(rust):
        return 1.0
    maat = beeldmaat(rust)
    return h / maat[1] if maat and maat[1] else 1.0


def avatar_donker(naam, voor_bel=False):
    """Fris licht (klus 1473): de site is alleen licht, er is geen donkere versie meer. Blijft als lege functie,
    zodat oude aanroepen niets doen.
    Was: Het figuur met lichte lijnen voor de donkere stand (Anouk, 08-10-2026): zelfde naam en maat in
    statisch/assets/img/avatars/donker/. Een figuur dat voor een bel in mos staat (kop van de beginpagina,
    categoriekaarten) houdt in donker zijn inktlijnen, want lichte lijnen op mos hebben weinig contrast (Frits,
    08-10-2026). Omzetten kan met één vlag in site.json: "donker_lichte_lijnen_voor_bel": true."""
    return None
    p = os.path.join(STATISCH, "assets", "img", "avatars", "donker", f"{naam}.webp")
    if not os.path.exists(p):
        let_op(f"avatar '{naam}' heeft geen versie voor donker in statisch/assets/img/avatars/donker/")
        return None
    return f"/assets/img/avatars/donker/{naam}.webp"


def per_stand(img, donker_url):
    """Zet een <img> in een <picture> die in donker het andere bestand laadt. Zonder JavaScript, zonder flits."""
    if not donker_url:
        return img
    return (f'<picture class="per-stand"><source media="(prefers-color-scheme: dark)" srcset="{donker_url}">'
            f'{img}</picture>')


def avatar_img(naam, klasse, hoogte=None, voor_bel=False):
    a = avatar(naam) if naam else None
    if not a:
        return ""
    url, w, h = a
    schaal = avatar_schaal(naam, h)
    stijl = f' style="--schaal: {schaal:.3f}"' if abs(schaal - 1) > 0.005 else ""
    img = f'<img class="{klasse}" src="{url}" width="{w}" height="{h}" alt=""{stijl}>'
    return per_stand(img, avatar_donker(naam, voor_bel))


def maak_verwijzing(pagina, alle):
    """Maakt de functie die een '> [!tutorial]'-blok omzet in een verwijsblok of 'Lees ook'."""
    per_url = {x.url: x for x in alle}

    def verwijzing(soort, regels):
        regels = [r.strip() for r in regels if r.strip()]
        titel, url, linktekst, uitleg = "", "", "", []
        for r in regels:
            m_link = re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", r)
            m_vet = re.fullmatch(r"\*\*(.+)\*\*", r)
            if m_link and not url:
                url, linktekst = m_link.group(2), m_link.group(1)
                if not titel:
                    titel = linktekst
            elif m_vet and not titel:
                titel = m_vet.group(1)
            elif not titel:
                titel = r
            else:
                uitleg.append(r)
        doel = per_url.get(url)
        if not url:
            let_op(f"{os.path.basename(pagina.pad)}: verwijzing '{titel}' heeft geen link")
        elif url.startswith("/") and not doel:
            let_op(f"{os.path.basename(pagina.pad)}: verwijzing naar {url}, maar die pagina bestaat (nog) niet")
        uitleg_html = f"<p>{inline(' '.join(uitleg))}</p>" if uitleg else ""

        if soort == "lees-ook":
            return f"""<nav class="lees-ook" aria-label="Lees ook">
  <p class="label">Lees ook</p>
  <a href="{esc(url)}">{inline(titel)}{icoon("pijl")}</a>
  {uitleg_html}
</nav>"""

        label = SOORTEN.get(soort, (soort.capitalize(),))[0]
        actie = linktekst if linktekst and linktekst != titel else SOORTEN.get(soort, ("", "", "Bekijk"))[2]
        teken = f'<div class="teken" aria-hidden="true">{icoon(soort if soort in SOORTEN else "tool")}</div>'
        # Dubbelcontrole op de figuur, niet op de versie: james-overdragen in de kop en james-rust in het
        # blok is twee keer James (Bram, 03-10-2026). Het teken is uitgesneden op het hoofd van de rust- en
        # rolpose; bij een expressie toont het daarom de rustpose van die figuur.
        if doel and doel.avatar and figuur(doel.avatar) != figuur(pagina.avatar):
            teken_naam = doel.avatar
            if teken_naam.split("-", 1)[-1] not in ("rust", "rol"):
                teken_naam = f"{figuur(teken_naam)}-rust"
            a = avatar(teken_naam)
            if a:
                beeld = per_stand(f'<img src="{a[0]}" alt="">', avatar_donker(teken_naam))
                teken = f'<div class="teken avatar" aria-hidden="true">{beeld}</div>'
        extra = f" · {esc(doel.meta['duur'])}" if doel and doel.meta.get("duur") else ""
        return f"""<aside class="verwijs" aria-label="{esc(label)}">
  {teken}
  <div>
    <p class="meta"><span class="etiket">{esc(label)}</span>{f'<span>{esc(extra.lstrip(" ·"))}</span>' if extra else ""}</p>
    <h3><a href="{esc(url)}">{inline(titel)}</a></h3>
    {uitleg_html}
    <span class="actie" aria-hidden="true">{esc(actie)}{icoon("pijl")}</span>
  </div>
</aside>"""

    return verwijzing


LABELS_URL = "/leren/human-ai-labels/"


def transparantie_html(item):
    """GenAI-vermelding, alleen onder artikelen. Niet op home, /leren/, /over/, 404 of tutorials (Frits, 30-09-2026).

    Component: een zin met het Human-AI Agency Label (link naar het labels-artikel), en de rest
    (wat er met AI is gedaan, de bron van de labels) in een uitklap die standaard dicht is."""
    t = item.transparantie.strip()
    if not t:
        let_op(f"{os.path.basename(item.pad)}: geen GenAI-vermelding (Transparantie GenAI) gevonden")
        return ""
    regels = [r.strip() for r in t.split("\n") if r.strip()]
    if "Agency Label" in t and not any("Labels-bron" in r for r in regels):
        regels.append(SITE["labels_bron"])
    m = re.search(r"Human-AI Agency Label:\s*([^.\n]+?)\s*(?:\.|$)", t, re.M)
    if not m:
        let_op(f"{os.path.basename(item.pad)}: geen Human-AI Agency Label in de GenAI-vermelding")
        label = ""
    else:
        label = m.group(1).strip()
    # Uit de uitklap: het kopje en de labelzin, die staan al in de zin erboven.
    uitleg = []
    for r in regels:
        r = re.sub(r"^\*\*Transparantie GenAI\.\*\*\s*", "", r)
        r = re.sub(r"\s*Human-AI Agency Label:[^.\n]*\.?", "", r).strip()
        if r:
            uitleg.append(f"<p>{inline(r)}</p>")
    if label:
        naam = esc(label) if item.url == LABELS_URL else f'<a href="{LABELS_URL}">{esc(label)}</a>'
        zin = f"Geschreven met hulp van AI · label: {naam}"
    else:
        zin = "Geschreven met hulp van AI"
    return f"""<div class="gemaakt">
  <p class="gemaakt-zin">{zin}</p>
  <details class="gemaakt-meer">
    <summary>Hoe AI is gebruikt</summary>
    {"".join(uitleg)}
  </details>
</div>"""


# ---------------------------------------------------------------- schema.org
# ---------------------------------------------------------------- auteurs (Fris licht, klus 1473)
# De auteurs staan in site.json onder "auteurs"; de eerste is de standaard. Een artikel kiest een andere met
# 'auteur: <slug>' in het kopje. Een tweede auteur komt er pas bij als zijn gegevens compleet zijn: niets live
# met een plekhouder (Frits, 07-12-2026).
AUTEURS = {a["slug"]: a for a in SITE.get("auteurs", [])} or {
    "frits-coers": {"slug": "frits-coers", "naam": SITE["auteur"], "functie": SITE["functie"],
                    "portret": "/assets/img/frits-portret.webp", "kort": SITE.get("over_kort", "")}}
AUTEUR_STANDAARD = next(iter(AUTEURS))


def auteur_van(item):
    """De auteur van een item uit 'auteur:' in het kopje, anders de eerste uit site.json."""
    slug = (item.meta.get("auteur", "") or "").strip() if hasattr(item, "meta") else ""
    if slug and slug not in AUTEURS:
        let_op(f"{os.path.basename(item.pad)}: onbekende auteur '{slug}' (kies uit {', '.join(AUTEURS)}); het wordt {AUTEUR_STANDAARD}")
        slug = ""
    return AUTEURS[slug or AUTEUR_STANDAARD]


def auteur_url(a):
    return f"/auteurs/{a['slug']}/"


def auteur_id(a):
    """Het @id van een auteur in schema.org. Frits houdt zijn oude id, zodat bestaande verwijzingen kloppen."""
    return f"{ADRES}/#frits" if a["slug"] == "frits-coers" else f"{ADRES}{auteur_url(a)}#persoon"


def initialen(naam):
    delen = [d for d in naam.split() if d[:1].isupper()]
    return (delen[0][0] + delen[-1][0]) if len(delen) > 1 else naam[:2].upper()


def portret_html(a, klasse="portret"):
    """Portret als cirkel; zonder foto de initialen in een limoen cirkel (DESIGN.md, Auteursregel)."""
    if a.get("portret"):
        return f'<img class="{klasse}" src="{esc(a["portret"])}" width="96" height="96" alt="" loading="lazy">'
    return f'<span class="{klasse} init" aria-hidden="true">{esc(initialen(a["naam"]))}</span>'


def auteursregel(item):
    """In het kopvlak: portret van 48px, de naam als link naar de auteurspagina, daaronder de functie."""
    a = auteur_van(item)
    return (f'<p class="door">{portret_html(a)}<span><a class="naam" href="{auteur_url(a)}">{esc(a["naam"])}</a>'
            f'<span class="door-rol">{esc(a.get("functie", ""))}</span></span></p>')


def auteursblok(item, wit=False, a=None, al_in_tekst=""):
    """Onder een artikel: Geschreven door, naam, twee tot drie regels en links (DESIGN.md, Auteursblok).
    Op de Over-pagina wit met een rand, met de auteur als a."""
    a = a or (auteur_van(item) if item is not None else AUTEURS[AUTEUR_STANDAARD])
    links = [f'<a class="stil" href="{auteur_url(a)}">Alle artikelen van {esc(a["naam"].split()[0])}</a>']
    if a.get("linkedin"):
        links.append(f'<a class="stil" href="{esc(a["linkedin"])}" rel="noopener">LinkedIn</a>')
    return f"""<aside class="ablok{' wit' if wit else ''}" aria-label="Over de auteur">
      {portret_html(a, "portret groot")}
      <div>
        <span class="ab-lab">{"Auteur" if wit else "Geschreven door"}</span>
        <p class="ab-naam"><a href="{auteur_url(a)}">{esc(a["naam"])}</a></p>
        <p>{esc(a.get("functie", "") if a.get("kort", "") and a.get("kort", "") in al_in_tekst else a.get("kort", ""))}</p>
        <p class="ab-links">{" ".join(links)}</p>
      </div>
    </aside>"""


def beeldmerk(klasse="bm"):
    """De kolf en de reageerbuis met twee belletjes (A en i). Lijnen in currentColor, vloeistof limoen."""
    s = 'stroke="currentColor"'
    f = 'fill="#9FE870"'
    return (f'<svg class="{klasse}" viewBox="5 8 54 47" aria-hidden="true" focusable="false"><g transform="translate(2.5 0)">'
            f'<polygon points="11.27,37 28.73,37 32.61,50.5 7.39,50.5" {f}/>'
            f'<path d="M17 14 V17 L7.39 50.5 H32.61 L23 17 V14" fill="none" {s} stroke-width="5" stroke-linejoin="round"/>'
            f'<path d="M13.5 14 H26.5" {s} stroke-width="4.5" stroke-linecap="round"/>'
            f'<path d="M11.27 37 H28.73" {s} stroke-width="4.5"/>'
            f'<path d="M40.5 40 H49.5 V46 A4.5 4.5 0 0 1 40.5 46 Z" {f}/>'
            f'<path d="M40.5 32 V46 A4.5 4.5 0 0 0 49.5 46 V32" fill="none" {s} stroke-width="4.5" stroke-linejoin="round"/>'
            f'<path d="M38.5 32 H51.5" {s} stroke-width="4.5" stroke-linecap="round"/>'
            f'<circle cx="45" cy="22.5" r="4.6" fill="currentColor"/><circle cx="50" cy="12.5" r="2.4" fill="currentColor"/></g></svg>')


PERSOON = {
    "@type": "Person", "@id": f"{ADRES}/#frits", "name": SITE["auteur"],
    "url": f"{ADRES}/auteurs/frits-coers/", "jobTitle": SITE["functie"],
}
if SITE.get("sameAs"):
    PERSOON["sameAs"] = SITE["sameAs"]
if SITE.get("werkgever"):
    PERSOON["worksFor"] = {"@type": "CollegeOrUniversity", "name": SITE["werkgever"]["naam"],
                           "url": SITE["werkgever"]["url"]}
WEBSITE = {"@type": "WebSite", "@id": f"{ADRES}/#site", "name": SITE["naam"], "url": f"{ADRES}/",
           "inLanguage": "nl", "publisher": {"@id": f"{ADRES}/#frits"}}


def persoon_schema(a):
    """Person voor schema.org; Frits is PERSOON, een andere auteur krijgt een eigen knoop."""
    if a["slug"] == "frits-coers":
        return PERSOON
    p = {"@type": "Person", "@id": auteur_id(a), "name": a["naam"], "url": ADRES + auteur_url(a)}
    if a.get("functie"):
        p["jobTitle"] = a["functie"]
    if a.get("linkedin"):
        p["sameAs"] = [a["linkedin"]]
    return p


def persoon_schemas(item):
    """PERSOON (uitgever) en, als die iemand anders is, de auteur van dit item."""
    a = auteur_van(item)
    return [PERSOON] if a["slug"] == "frits-coers" else [PERSOON, persoon_schema(a)]


def kruimelpad(*stappen):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": n + 1, "name": naam, **({"item": ADRES + url} if url else {})}
        for n, (naam, url) in enumerate(stappen)]}


def jsonld(*delen):
    data = {"@context": "https://schema.org", "@graph": list(delen)}
    return ('<script type="application/ld+json">\n'
            + json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
            + "\n</script>")


# ---------------------------------------------------------------- pagina's
with open(os.path.join(SJABLONEN, "basis.html"), encoding="utf-8") as f:
    BASIS = f.read()


def deelbeeld(slug):
    p = os.path.join(STATISCH, "assets", "img", "deel", f"{slug}.png")
    return f"/assets/img/deel/{slug}.png" if os.path.exists(p) else "/assets/img/deel/ai-leerlab.png"


# Profielen van Frits als icoon in de voet. Bron: sameAs in site.json; een nieuw adres daar verschijnt vanzelf.
PROFIELEN = (("linkedin.com", "linkedin", "Frits Coers op LinkedIn"), ("instagram.com", "instagram", "AI-leerlab op Instagram"))


def voet_profielen():
    links = []
    for domein, naam, label in PROFIELEN:
        url = next((u for u in SITE.get("sameAs", []) if domein in u), "")
        if url:
            links.append(f'<a href="{esc(url)}" rel="noopener">{"LinkedIn" if naam == "linkedin" else "Instagram"}</a>')
    return ("\n      " + "\n      ".join(links)) if links else ""


def pagina(pad, *, titel, beschrijving, inhoud, url, menu="", ogtype="website", deel="/assets/img/deel/ai-leerlab.png",
           schema="", noindex=False, extra_kop="", extra_voet="", hoofd_titel=None):
    volle_titel = hoofd_titel or f"{titel} · {SITE['naam']}"
    # Series staat pas in het menu als er een serie met een gepubliceerd deel is.
    huidig = ' aria-current="page"' if menu == "series" else ""
    menu_series = f'\n        <a href="/series/"{huidig}>Series</a>' if STAAT["series"] else ""
    # Tools staat pas in het menu als er een live tool is.
    huidig_t = ' aria-current="page"' if menu == "tools" else ""
    menu_tools = f'\n        <a href="/tools/"{huidig_t}>Tools</a>' if STAAT["tools"] else ""
    voet_tools = '\n        <a href="/tools/">Tools</a>' if STAAT["tools"] else ""
    # Apps staat pas in het menu als er een app op zichtbaar staat (les-apps niet).
    huidig_a = ' aria-current="page"' if menu == "apps" else ""
    menu_apps = f'\n        <a href="/apps/"{huidig_a}>Apps</a>' if STAAT["apps"] else ""
    voet_apps = '\n        <a href="/apps/">Apps</a>' if STAAT["apps"] else ""
    voet_series = '\n        <a href="/series/">Series</a>' if STAAT["series"] else ""
    # Nieuws direct na Leren, in menu en voet, zodra er een nieuwspagina is (Bram, DESIGN.md § Menu en voet). Zolang
    # de pagina een concept is, staat de link alleen op die pagina zelf, naar /test/nieuws/.
    n_url = nieuws_url()
    toon_nieuws = n_url and (nieuws_live() or menu == "nieuws")
    huidig_n = ' aria-current="page"' if menu == "nieuws" else ""
    menu_nieuws = f'\n        <a href="{n_url}"{huidig_n}>Nieuws</a>' if toon_nieuws else ""
    voet_nieuws = f'\n        <a href="{n_url}">Nieuws</a>' if toon_nieuws else ""
    # Vacatures direct na Nieuws (mockup Bram), alleen als site.json "status": "live" zegt. Zolang de pagina een
    # concept is, staat de link alleen op die pagina zelf, naar /test/vacatures/ (klus 1634).
    v_url = vacatures_url()
    toon_vac = v_url and (vacatures_live() or menu == "vacatures")
    huidig_v = ' aria-current="page"' if menu == "vacatures" else ""
    menu_vacatures = f'\n        <a href="{v_url}"{huidig_v}>Vacatures</a>' if toon_vac else ""
    voet_vacatures = f'\n        <a href="{v_url}">Vacatures</a>' if toon_vac else ""
    vervang = {
        "titel": esc(volle_titel),
        "ogtitel": esc(titel),
        "beschrijving": esc(beschrijving),
        "canonical": ADRES + url,
        # Grote beelden mogen groot in Google staan (Bram, klus 559); noindex-pagina's houden alleen noindex.
        "robots": '<meta name="robots" content="noindex, nofollow">' if noindex else '<meta name="robots" content="max-image-preview:large">',
        "ogtype": ogtype,
        "deelafbeelding": ADRES + deel,
        "schema": schema,
        # De feed van de hele site op elke pagina, zodat een feedlezer hem vindt met alleen ai-leerlab.nl.
        "extra_kop": f'<link rel="alternate" type="application/rss+xml" title="{esc(SITE["naam"])}" href="{FEED}">'
                     + (f"\n  {extra_kop}" if extra_kop else ""),
        "extra_voet": extra_voet,
        "inhoud": inhoud,
        "menu_leren": ' aria-current="page"' if menu == "leren" else "",
        "menu_series": menu_series,
        "menu_nieuws": menu_nieuws,
        "voet_nieuws": voet_nieuws,
        "menu_vacatures": menu_vacatures,
        "voet_vacatures": voet_vacatures,
        "menu_tools": menu_tools,
        "voet_tools": voet_tools,
        "menu_apps": menu_apps,
        "voet_apps": voet_apps,
        "voet_series": voet_series,
        "voet_profielen": voet_profielen(),
        "beeldmerk": beeldmerk(),
        "voet_auteurs": " en ".join(f'<a href="{auteur_url(a)}">{esc(a["naam"])}</a>' for a in AUTEURS.values()),
        "menu_over": ' aria-current="page"' if menu == "over" else "",
        "jaar": str(datetime.date.today().year),
        "versie": VERSIE,
        # Statistieken (Google Analytics, alleen na toestemming) op elke pagina behalve noindex: /test/ en de 404.
        "statistieken": "" if noindex or not SITE.get("analytics") else
            f'\n  <script src="/assets/toestemming.js?v={VERSIE}" data-meet-id="{esc(SITE["analytics"])}" defer></script>',
        "voet_cookies": "" if noindex or not SITE.get("analytics") else
            '\n        <a href="/over/#colofon" data-cookie-instellingen>Cookie-instellingen</a>',
    }
    tekst = re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda m: vervang[m.group(1)], BASIS)
    doel = os.path.join(UIT, pad.strip("/"), "index.html") if not pad.endswith(".html") else os.path.join(UIT, pad.strip("/"))
    os.makedirs(os.path.dirname(doel), exist_ok=True)
    with open(doel, "w", encoding="utf-8") as f:
        f.write(tekst)


def kruimel_html(*stappen):
    """Het zichtbare kruimelpad: stappen zijn (naam, url) of (naam, url, korte naam). De beginpagina staat er
    niet in, want het logo gaat daarheen (Frits, 01-10-2026); in het BreadcrumbList-schema wel. Een korte naam
    vervangt de lange op mobiel, zodat het pad op één regel past. Zonder stappen: geen kruimelpad."""
    if not stappen:
        return ""
    sep = '<span class="sep" aria-hidden="true">/</span>'

    def naam(stap):
        if len(stap) > 2 and stap[2] and stap[2] != stap[0]:
            return f'<span class="lang">{esc(stap[0])}</span><span class="kort">{esc(stap[2])}</span>'
        return esc(stap[0])
    return ('<nav aria-label="Kruimelpad"><p class="kruimel">'
            + sep.join(f'<a href="{s[1]}">{naam(s)}</a>' for s in stappen) + "</p></nav>")


def item_stappen(item):
    """Het kruimelpad boven een item: (naam, url) per stap, zonder het item zelf."""
    if item.is_deel:
        s = STAAT["series"][item.serie]
        return [("Series", "/series/"), (s.titel, s.url, s.kaartnaam)]
    if item.map == "tools" and not item.concept:
        return [("Tools", "/tools/")]
    stappen = [("Leren", "/leren/")]
    c = item.categorie_info
    if c and not item.concept and c["slug"] in STAAT["categorieen"]:
        stappen.append((c["naam"], f"/leren/{c['slug']}/"))
    return stappen


def item_kruimelpad_schema(item):
    stappen = [("AI-leerlab", "/")] + [(s[0], s[1]) for s in item_stappen(item)]
    return kruimelpad(*stappen, (item.titel, None))


def kop_cover(item):
    """Komt de cover groot in de kop? Alleen bij een artikel (geen tutorial of tool: daar staat de start bovenaan),
    alleen een beeld (vol of plaat; een figuur staat al als avatar in de kop) en alleen als hij in het kopje staat."""
    c = item.cover
    return bool(item.vorm == "md" and c and c.expliciet and c.soort in ("vol", "plaat"))


def kop_onderschrift(item):
    """Optioneel cover_onderschrift onder de cover in de kop, bijvoorbeeld "Illustratie, gemaakt door een AI-teamlid."
    Een AI-beeld staat er als illustratie bij; dat label verdwijnt niet als het beeld van de tekst naar de kop gaat."""
    t = item.meta.get("cover_onderschrift", "").strip()
    return f'<p class="kop-onderschrift">{esc(t)}</p>' if t else ""


def kop_label(item):
    """De regel boven de titel: het soortlabel, of in een cursus "Stap 3 van 6" met de stapbalk."""
    if item.is_stap and not item.concept:
        return cursus_plek_html(item)
    return f'<p class="label">{soort_label(item)}</p>'


def terug_html(item):
    """Eén link terug in plaats van het kruimelpad (DESIGN.md, Layout). Het kruimelpad blijft in de gegevens."""
    stappen = item_stappen(item)
    naam, url = (stappen[-1][0], stappen[-1][1]) if stappen else ("Leren", "/leren/")
    return f'<a class="terug" href="{url}"><span aria-hidden="true">←</span> {esc(naam)}</a>'


def kop_beeld(item):
    """Het eigen beeld van een artikel (cover in het kopje) staat als eerste beeld in de leeskolom, direct onder
    het kopvlak; in het kopvlak zelf blijft de figuur (DESIGN.md, Figuren). Laadt meteen."""
    if not kop_cover(item):
        return ""
    return f'<figure class="kop-beeld">{cover_html(item, "kop", lui=False)}{kop_onderschrift(item)}</figure>'


def item_kop(item, lede_html="", feiten_extra=()):
    """Het kopvlak (Fris licht, klus 1473): lichtgroen, hoek 32px. Links terug, etiket met datum, titel,
    inleiding en de auteursregel. Rechts de figuur van het teamlid dat meewerkte."""
    datumtekst = (f"Bijgewerkt {datum_nl(item.bijgewerkt)}" if item.bijgewerkt != item.datum
                  else datum_nl(item.datum))
    extra = "".join(f'<span class="sep" aria-hidden="true">·</span><span>{esc(tekst)}</span>' for _, tekst in feiten_extra if tekst)
    if item.is_stap and not item.concept:
        boven = kop_label(item)
        meta = f'<p class="meta"><time datetime="{item.bijgewerkt.isoformat()}">{datumtekst}</time>{extra}</p>'
    else:
        boven = ""
        meta = (f'<p class="meta"><span class="etiket">{esc(tegel_etiket(item))}</span>'
                f'<time datetime="{item.bijgewerkt.isoformat()}">{datumtekst}</time>{extra}</p>')
    a = avatar_img(item.avatar, "kop-fig")
    return f"""<section class="kopvlak{' met-fig' if a else ''}" aria-labelledby="titel">
    <div class="kv-tekst">
      {terug_html(item)}
      {boven}
      {meta}
      <h1 id="titel">{esc(item.titel)}</h1>
      {lede_html}
      {auteursregel(item)}
      {serie_plek_html(item)}
    </div>
    {a}
</section>"""


def onderwerpen_html(item):
    """De onderwerpen onder een item. Een link alleen als het onderwerp een eigen pagina heeft,
    en nooit op een seriedeel: daar is de serienavigatie het enige blok met links."""
    tags = [t for t in item.tags if t in ONDERWERPEN]
    if not tags:
        return ""
    delen = []
    for t in tags:
        if t in STAAT["onderwerpen"] and not item.is_deel and not item.concept:
            delen.append(f'<a href="/onderwerp/{t}/">{esc(t)}</a>')
        else:
            delen.append(f"<span>{esc(t)}</span>")
    return f'<p class="onderwerpen"><span class="label">Onderwerpen</span>{"".join(delen)}</p>'


DELEN_JS = "/assets/delen.js"


DEELKNOPPEN = "<!--deelknoppen-->"   # markering in een tool: daar komt de deelrij (bij de uitslag)


def live_url(item):
    """Het adres dat het item heeft zodra het live staat, ook als het nu nog een concept is."""
    return f"/{item.map}/{item.slug}/"


def delen_html(item, altijd=False):
    """Delen onder een artikel, tutorial of seriedeel: LinkedIn, mail en link kopiëren (03-10-2026).
    LinkedIn en mail zijn gewone links: geen scripts of knoppen van derden, geen trackers.
    Link kopiëren staat er alleen met JavaScript: de knop is hidden tot delen.js hem toont.
    Niet op een concept: een adres onder /test/ deel je niet. Uitzondering (altijd=True): een tool met de
    markering DEELKNOPPEN, zodat Frits de knoppen bij de uitslag al in de testversie ziet; die delen het live adres."""
    if item.concept and not altijd:
        return ""
    url = ADRES + live_url(item)
    q = urllib.parse.quote
    linkedin = "https://www.linkedin.com/sharing/share-offsite/?url=" + q(url, safe="")
    mail = f"mailto:?subject={q(item.titel)}&body={q(item.titel + chr(10) + chr(10) + url)}"
    return f"""<div class="deelrij" role="group" aria-label="Deel deze pagina">
      <span class="label" aria-hidden="true">Delen</span>
      <a class="deelknop" href="{esc(linkedin)}" target="_blank" rel="noopener" aria-label="Delen op LinkedIn (opent in een nieuw tabblad)">{icoon("linkedin")}</a>
      <a class="deelknop" href="{esc(mail)}" aria-label="Delen per mail">{icoon("mail")}</a>
      <button class="deelknop" type="button" data-kopieer="{esc(url)}" aria-label="Link kopiëren" hidden>{icoon("link")}</button>
      <span class="gekopieerd" role="status" aria-live="polite"></span>
    </div>"""


def beweging_html():
    """Rustige beweging bij scrollen (proef, Roel 08-10-2026): blokken komen één keer op, de kop krijgt diepte,
    figuren in kaarten staan op. Aan met "beweging_bij_scrollen": true in site.json; alleen beginpagina en
    artikelen. Alle tekst staat gewoon in de HTML: zonder JavaScript of bij "minder beweging" staat alles stil."""
    if not SITE.get("beweging_bij_scrollen"):
        return "", ""
    return (f'<link rel="stylesheet" href="/assets/beweging.css?v={VERSIE}">',
            f'<script src="/assets/beweging.js?v={VERSIE}" defer></script>')


def delen_script(item, altijd=False):
    return "" if item.concept and not altijd else f'<script src="{DELEN_JS}?v={VERSIE}" defer></script>'


def dag_nl(d):
    """'donderdag 12 november', met het jaar erbij als dat niet dit jaar is."""
    t = f"{WEEKDAGEN[d.weekday()]} {d.day} {MAANDEN[d.month - 1]}"
    return t if d.year == datetime.date.today().year else f"{t} {d.year}"


def datum_dag(d):
    """'12 oktober', met het jaar erbij als dat niet dit jaar is. Voor een deel dat nog moet verschijnen."""
    t = f"{d.day} {MAANDEN[d.month - 1]}"
    return t if d.year == datetime.date.today().year else f"{t} {d.year}"


def serie_plek_html(item):
    """Plek in de serie, in de kop van een deel onder de feiten (Bram, 08-10-2026): een korte balk met de
    delen (dezelfde vorm als de voortgang in een tutorial) en voor wie halverwege binnenkomt één zin met
    een link naar het begin. Deel 1 krijgt die zin niet. Een deel dat nog niet uit is, heeft geen link
    en geen titel; alleen het eerstvolgende noemt zijn datum. Geen balk als er maar één deel is."""
    if not item.is_deel or item.concept or item.is_stap:   # in een cursus vervangt de stapbalk dit blok
        return ""
    s = STAAT["series"][item.serie]
    uit = {x.deel: x for x in s.delen}
    volgt = s.eerstvolgende
    hoogste = max([x.deel for x in s.delen] + ([volgt.deel] if volgt else []) + [s.aantal or 0])
    if hoogste < 2:
        return ""
    stukken = []
    for n in range(1, hoogste + 1):
        x = uit.get(n)
        if x is item:
            stukken.append(f'<li><a href="{x.url}" aria-current="step"><span class="sr">Deel {n}, dit deel</span></a></li>')
        elif x:
            stukken.append(f'<li><a href="{x.url}"><span class="sr">Deel {n}: {esc(x.titel)}</span></a></li>')
        elif volgt and n == volgt.deel:
            stukken.append(f'<li><span class="nog"><span class="sr">Deel {n} volgt op {datum_dag(volgt.datum)}</span></span></li>')
        else:
            stukken.append(f'<li><span class="nog"><span class="sr">Deel {n} is nog niet verschenen</span></span></li>')
    plek = f"Deel {item.deel} van {s.aantal}." if s.aantal else f"Deel {item.deel} van de serie."
    eerste = s.delen[0]
    zin = ""
    if item is not eerste:
        zin = f'<p>{plek} Begin je hier? <a class="begin" href="{eerste.url}">Lees eerst deel {eerste.deel}</a></p>'
    elif s.aantal:
        zin = f"<p>{plek}</p>"
    # Een div met de rol navigation, geen nav: de css van de kop op mobiel plaatst '.tekst > nav' als kruimelpad.
    return f"""<div class="serie-plek" role="navigation" aria-label="Plek in de serie">
        <ol class="voortgang-balk">{"".join(stukken)}</ol>
        {zin}
      </div>"""


def serie_nav_html(item):
    """Serienavigatie onder een deel: vorige en volgende naast elkaar, en een link naar alle delen.
    Is het volgende deel gepland, dan de datum in een kaart met stippelrand, zonder link."""
    if not item.is_deel or item.concept:
        return ""
    s = STAAT["series"][item.serie]
    vorige, volgende, gepland = s.buren(item)
    # In een cursus dezelfde navigatie in cursustermen, zodat de voet zegt wat de stapkop zegt (klus 402).
    if item.is_stap:
        woord, soort, alle, aria = "Stap", "Cursus", "Over deze cursus", "Andere stappen van deze cursus"
        naam = lambda x: x.stap_titel
    else:
        woord, soort, alle, aria = "Deel", "Serie", "Alle delen van deze serie", "Andere delen van deze serie"
        naam = lambda x: x.titel
    links = rechts = "<span></span>"
    if vorige:
        links = f"""<a class="stap vorige" href="{vorige.url}">
            <span class="richting">{icoon("pijl-terug")}{woord} {vorige.deel}</span>
            <span class="titel">{esc(naam(vorige))}</span>
          </a>"""
    if volgende:
        rechts = f"""<a class="stap volgende" href="{volgende.url}">
            <span class="richting">{woord} {volgende.deel}{icoon("pijl")}</span>
            <span class="titel">{esc(naam(volgende))}</span>
          </a>"""
    elif gepland:
        rechts = f"""<div class="stap volgende nog-niet">
            <span class="richting">{woord} {gepland.deel}</span>
            <span class="titel">Volgt op {datum_dag(gepland.datum)}</span>
          </div>"""
    return f"""<nav class="serie-nav" aria-label="{aria}">
        <p class="label">{soort} · <a href="{s.url}">{esc(s.titel)}</a></p>
        <div class="paar">
          {links}
          {rechts}
        </div>
        <a class="tekstlink alle" href="{s.url}">{alle}</a>
      </nav>"""


# ---------------------------------------------------------------- cursus (Leerpad, klus 402)
# Een serie met 'soort: cursus' (DESIGN.md: Cursuspagina, Route, Cursusrij, Kop van een stap). Alle tekst staat als
# gewone HTML in de pagina; zonder JavaScript staat er "Begin bij stap 1". Voortgang bestaat alleen in de browser
# van de lezer: localStorage, één sleutel per cursus (CURSUS_SLEUTEL + slug) met de stappen die klaar zijn.
# Een functionele voorkeur, net als spreker.js: geen account, niets wordt gemeten. cursus.js vult de stand in.
CURSUS_JS = "/assets/cursus.js"
CURSUS_SLEUTEL = "ail-cursus:"


def doen_tekst(minuten):
    """Doetijd is een schatting (DESIGN.md): onder het uur in minuten zoals opgegeven, daarboven in halve uren."""
    if minuten < 60:
        return f"{minuten} min"
    uren = round(minuten / 30) / 2
    return f"{uren:g}".replace(".", ",") + " uur"


def iso_duur(minuten):
    """timeRequired voor schema.org, met dezelfde afronding als de tekst."""
    if minuten >= 60:
        minuten = round(minuten / 30) * 30
    u, m = divmod(minuten, 60)
    return "PT" + (f"{u}H" if u else "") + (f"{m}M" if m or not u else "")


def cursus_lezen(s):
    return sum(x.minuten for x in s.stappen)


def cursus_doen(s):
    return sum(x.doetijd or 0 for x in s.stappen)


def cursus_feiten(s, account=False):
    """Lezen en doen staan altijd apart, elk met een eigen icoon; doen draagt het woord "ongeveer"."""
    feiten = [f'<li>{icoon("boek")}{cursus_lezen(s)} min lezen</li>']
    if cursus_doen(s):
        feiten.append(f'<li>{icoon("hand")}ongeveer {doen_tekst(cursus_doen(s))} doen</li>')
    if account:
        feiten.append(f'<li>{icoon("slot")}zonder account</li>')
    return f'<ul class="feiten">{"".join(feiten)}</ul>'


def stap_feiten(x, na=None):
    feiten = [f'<li>{icoon("boek")}{x.minuten} min lezen</li>']
    if x.doetijd:
        feiten.append(f'<li>{icoon("hand")}ongeveer {doen_tekst(x.doetijd)} doen</li>')
    if na:
        feiten.append(f"<li>na stap {na}</li>")
    return f'<ul class="feiten">{"".join(feiten)}</ul>'


def cursus_label(s):
    return f'{icoon("serie")}Cursus · {s.aantal_stappen} stappen'


def cursus_gegevens(s):
    """De stappen voor cursus.js, één keer per pagina per cursus. Alleen verschenen stappen hebben een adres."""
    stappen = [{"nr": x.deel, "titel": x.stap_titel, "url": x.url if x in s.delen else "",
                "zijpad": x.deel == s.zijpad, "doen": doen_tekst(x.doetijd) if x.doetijd else ""} for x in s.stappen]
    data = json.dumps({"stappen": stappen}, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/json" data-cursus-gegevens="{esc(s.slug)}">{data}</script>'


def cursus_kop_script(slugs):
    """In de head, vóór de eerste weergave: staat er voortgang in deze browser, dan zet dit een attribuut op <html>,
    zodat "Ga verder" en "Begin bij stap 1" niet verspringen (DESIGN.md, Cursuspagina). Een attribuut en geen
    klasse: basis.html zet de klasse van <html> daarna op 'js'."""
    lijst = json.dumps([CURSUS_SLEUTEL + s for s in slugs])
    return ("<script>try{" + lijst + ".some(function(k){var c=JSON.parse(localStorage.getItem(k)||'null');"
            "return c&&c.klaar&&c.klaar.length})&&document.documentElement.setAttribute('data-cursus-terug','')}"
            "catch(e){}</script>")


def cursus_extra(slugs):
    """(extra_kop, extra_voet) voor een pagina met een cursus. cursus.js staat onderaan zonder defer, zodat hij
    draait vóór de eerste weergave (net als spreker.js op de beginpagina)."""
    if not slugs:
        return "", ""
    return cursus_kop_script(slugs), f'<script src="{CURSUS_JS}?v={VERSIE}"></script>'


def halte_html(nr):
    return (f'<span class="c-halte" aria-hidden="true"><span class="nr">{nr}</span>'
            f'{icoon("vink", "vink")}</span>')


def volgende_knop(s, eerste):
    """De ene primaire knop: eerste bezoek "Begin bij stap 1", daarna "Ga verder met stap 3"."""
    return (f'<a class="knop knop-primair" href="{eerste.url}" data-volgende-link>'
            f'<span data-als-nieuw>Begin bij stap {eerste.deel}</span>'
            f'<span data-als-terug>Ga verder met stap <span data-volgende-nr></span></span>'
            f'<span data-als-af hidden>Lees stap {eerste.deel} terug</span>{icoon("pijl")}</a>')


def route_html(s):
    """De route op de cursuspagina: een genummerde lijst met haltes op één lijn, het zijpad takt af."""
    li = []
    eerste = s.delen[0].deel     # zonder JavaScript en bij een eerste bezoek is stap 1 de volgende stap
    for x in s.stappen:
        zij = x.deel == s.zijpad
        uit = x in s.delen
        hier = x.deel == eerste
        titel = (f'<a href="{x.url}">{esc(x.stap_titel)}</a>' if uit
                 else f'{esc(x.stap_titel)} <span class="c-volgt">verschijnt op {datum_dag(x.datum)}</span>')
        zijlabel = f'<span class="label">· Zijpad, kan na stap {s.zijpad_na}</span>' if zij and s.zijpad_na else ""
        resultaat = (f'<p class="c-klaar-als">{icoon("doel")}<span><span class="sr">Klaar als: </span>'
                     f'{esc(x.resultaat)}</span></p>') if x.resultaat else ""
        li.append(f"""<li class="c-stapitem{' zijpad' if zij else ''}{' is-hier' if hier else ''}" data-stap="{x.deel}">
      {halte_html(x.deel)}
      <div class="c-stap">
        <p class="c-kopregel"><span class="label">Stap {x.deel}</span>{zijlabel}<span class="c-hier"{'' if hier else ' hidden'}>Volgende stap</span><span class="c-klaarwoord" hidden>· klaar</span></p>
        <h3>{titel}</h3>
        {resultaat}
        {stap_feiten(x)}
      </div>
    </li>""")
    if s.eind_titel:
        tekst = f"<p>{esc(s.eind_tekst)}</p>" if s.eind_tekst else ""
        li.append(f"""<li class="c-eind">
      <span class="c-halte" aria-hidden="true">{icoon("vlag")}</span>
      <div class="c-stap"><h3>{esc(s.eind_titel)}</h3>{tekst}</div>
    </li>""")
    return f'<ol class="c-route" aria-labelledby="route-titel">\n    ' + "\n    ".join(li) + "\n  </ol>"


def mini_route_html(s):
    """De haltes op één lijn, elk een link van 44px; het zijpad staat erboven (DESIGN.md, Cursusrij)."""
    hoofd = [x for x in s.stappen if x.deel != s.zijpad]
    kolom = {x.deel: i + 1 for i, x in enumerate(hoofd)}
    met_zij = any(x.deel == s.zijpad for x in s.stappen)
    li = []
    for x in s.stappen:
        zij = x.deel == s.zijpad
        if zij:
            k = kolom.get(s.zijpad_na, 1)
            stijl = f' style="grid-column: {k} / {k + 2}"'
        else:
            stijl = f' style="grid-column: {kolom[x.deel]}"'
        naam = f"Stap {x.deel}{' (zijpad)' if zij else ''}: {x.stap_titel}"
        if x in s.delen:
            binnen = f'<a href="{x.url}" aria-label="{esc(naam)}">{halte_html(x.deel)}</a>'
        else:
            binnen = f'<span class="c-mini-nog" role="img" aria-label="{esc(naam)}, verschijnt op {datum_dag(x.datum)}">{halte_html(x.deel)}</span>'
        extra = '<span class="c-zijlabel" aria-hidden="true">Zijpad</span>' if zij else ""
        hier = " is-hier" if x is s.delen[0] else ""
        li.append(f'<li class="{"zijpad" if zij else "hoofd"}{hier}" data-stap="{x.deel}"{stijl}>{binnen}{extra}</li>')
    klasse = "c-mini" + (" met-zijpad" if met_zij else "")
    return (f'<ol class="{klasse}" style="--kolommen: {len(hoofd)}" aria-label="De {len(s.stappen)} stappen">'
            + "".join(li) + "</ol>")


def cursus_rij(s, kop=3):
    """De cursus op een overzicht (beginpagina en /series/), op beide plekken gelijk (DESIGN.md, Cursusrij)."""
    eerste = s.delen[0]
    doen = f", ongeveer {doen_tekst(eerste.doetijd)} doen" if eerste.doetijd else ""
    return f"""<article class="c-rij" data-cursus="{esc(s.slug)}">
    <div>
      <p class="label">{cursus_label(s)}</p>
      <h{kop}><a href="{s.url}">{esc(s.titel)}</a></h{kop}>
      <p class="c-lede">{esc(s.lede)}</p>
      {cursus_feiten(s)}
    </div>
    <div>
      {mini_route_html(s)}
      <p class="c-volgende"><span data-als-nieuw>Begin met <b>stap {eerste.deel}: {esc(eerste.stap_titel)}</b>{esc(doen)}.</span><span data-als-terug>Volgende: <b>stap <span data-volgende-nr></span>: <span data-volgende-titel></span></b>.</span><span data-als-af hidden>Je hebt alle stappen afgevinkt.</span></p>
      {volgende_knop(s, eerste)}
    </div>
  </article>"""


def cursus_plek_html(item):
    """Kop van een stap, de plek: "Stap 3 van 6" en de balk met de stappen. Klaar is vol inkt, deze pagina mos,
    het zijpad gestippeld. Vervangt in een cursus "Plek in de serie", ook op stap 1 (DESIGN.md)."""
    s = STAAT["series"][item.serie]
    li = []
    for x in s.stappen:
        klasse = " ".join(k for k in ("zijpad" if x.deel == s.zijpad else "", "is-pagina" if x is item else "") if k)
        k = f' class="{klasse}"' if klasse else ""
        if x is item:
            binnen = f'<a href="{x.url}" aria-current="step"><span class="sr">Stap {x.deel}, deze stap</span></a>'
        elif x in s.delen:
            binnen = f'<a href="{x.url}"><span class="sr">Stap {x.deel}: {esc(x.stap_titel)}</span></a>'
        else:
            binnen = f'<span class="nog"><span class="sr">Stap {x.deel} verschijnt op {datum_dag(x.datum)}</span></span>'
        li.append(f'<li{k} data-stap="{x.deel}">{binnen}</li>')
    return f"""<div class="c-plek" data-cursus="{esc(s.slug)}" role="navigation" aria-label="Stappen van de cursus">
        <p class="label">Stap {item.deel} van {s.aantal_stappen}</p>
        <ol class="c-balk">{"".join(li)}</ol>
      </div>"""


def stap_kop_html(item):
    """Bovenaan een stap, onder de kop: Klaar als met zelf afvinken, en vorige en volgende (DESIGN.md)."""
    if not item.is_stap or item.concept:
        return ""
    s = STAAT["series"][item.serie]
    vorige, volgende, _ = s.buren(item)
    if vorige:
        links = (f'<a href="{vorige.url}">{icoon("pijl-terug")}<span class="label">Vorige · stap {vorige.deel}</span>'
                 f'<span class="t">{esc(vorige.stap_titel)}</span></a>')
    else:
        links = (f'<a href="{s.url}">{icoon("pijl-terug")}<span class="label">Cursus</span>'
                 f'<span class="t">Over deze cursus</span></a>')
    if volgende:
        rechts = (f'<a href="{volgende.url}"><span class="label">Volgende · stap {volgende.deel}</span>{icoon("pijl")}'
                  f'<span class="t">{esc(volgende.stap_titel)}</span></a>')
    else:
        rechts = (f'<a href="{s.url}"><span class="label">Cursus</span>{icoon("pijl")}'
                  f'<span class="t">Over deze cursus</span></a>')
    zin = f'<p class="c-zin">{esc(item.klaar_als)}</p>' if item.klaar_als else ""
    return f"""<div class="c-stapkop" data-cursus="{esc(s.slug)}">
      <section class="c-klaarblok" aria-labelledby="klaar-als">
        <span class="c-teken" aria-hidden="true">{icoon("vink")}</span>
        <div>
          <h2 class="label" id="klaar-als">Klaar als</h2>
          {zin}
          {stap_feiten(item, s.na(item))}
        </div>
        <button class="knop knop-secundair" type="button" aria-pressed="false" data-werkt="{item.deel}">{icoon("vink", "vink")}<span data-werkt-tekst>Dit werkt bij mij</span></button>
      </section>
      <ul class="c-buren" aria-label="Vorige en volgende stap">
        <li>{links}</li>
        <li>{rechts}</li>
      </ul>
    </div>"""


def cursus_pagina_inhoud(s):
    """De cursuspagina, vier lagen: kop, vooraf, de route en eventueel Over deze serie (DESIGN.md, Cursuspagina)."""
    eerste = s.delen[0]
    beeld = ""
    if s.cover:
        nep = types.SimpleNamespace(cover=s.cover, is_deel=False, soort="uitleg")
        onder = f"<figcaption>{esc(s.beeld_onderschrift)}</figcaption>" if s.beeld_onderschrift else ""
        beeld = f'<figure class="c-eindbeeld">{cover_html(nep, "cursus", lui=False)}{onder}</figure>'
    nodig = ""
    if s.voorkennis_geen or s.voorkennis:
        geen = f'<p class="geen">{esc(s.voorkennis_geen)}</p>' if s.voorkennis_geen else ""
        regels = "".join(f"<li>{icoon(i if i in ICOON_NAMEN else 'vink')}<span>{esc(t)}</span></li>"
                         for i, t in s.voorkennis)
        nodig = f'<div><h2>Wat je nodig hebt</h2>{geen}<ul>{regels}</ul></div>'
    voor = f'<div><h2>Voor wie</h2><p>{esc(s.voor_wie)}</p></div>' if s.voor_wie else ""
    vooraf = f'<section class="c-vooraf" aria-label="Voor wie en wat je nodig hebt">{voor}{nodig}</section>' if (voor or nodig) else ""
    intro = f'<p class="c-route-intro">{esc(s.route_intro)}</p>' if s.route_intro else ""
    over = ""
    if s.over:
        over = f"""<section class="serie-over" aria-labelledby="over-serie">
    <h2 id="over-serie">Over deze cursus</h2>
    {markdown(s.over)}
  </section>"""
    return f"""<section class="item-kop c-kop-vlak labpapier" aria-labelledby="titel">
  <div class="wrap">
    <div class="c-kop{' met-beeld' if beeld else ''}" data-cursus="{esc(s.slug)}">
      <div class="tekst">
        {kruimel_html(("Series", "/series/"))}
        <p class="label">{cursus_label(s)}</p>
        <h1 id="titel">{esc(s.titel)}</h1>
        <p class="lede">{esc(s.lede)}</p>
        {cursus_feiten(s, account=True)}
        <div class="c-start">
          {volgende_knop(s, eerste)}
          <button class="tekstknop" type="button" data-opnieuw data-als-bezig>Opnieuw beginnen</button>
          <p class="c-onthoud"><span data-als-nieuw>Je browser onthoudt waar je bent. Geen account, niets wordt gemeten.</span><span data-als-terug>Je was bij stap <span data-volgende-nr></span>. Dat onthoudt alleen je eigen browser.</span><span data-als-af hidden>Je hebt alle stappen afgevinkt. Dat onthoudt alleen je eigen browser.</span></p>
        </div>
      </div>
      {beeld}
    </div>
  </div>
</section>
<div class="wrap c-lijf" data-cursus="{esc(s.slug)}">
  {vooraf}
  <div class="c-laagkop"><h2 id="route-titel">De route</h2></div>
  {intro}
  {route_html(s)}
  {over}
</div>
{cursus_gegevens(s)}"""


def cursus_schema(s):
    """Course én CreativeWorkSeries, met de stappen als hasPart (DESIGN.md, Cursuspagina)."""
    voorkennis = " ".join(x for x in [s.voorkennis_geen] + [t for _, t in s.voorkennis] if x)
    d = {"@type": ["Course", "CreativeWorkSeries"], "@id": f"{ADRES}{s.url}#serie", "name": s.titel,
         "description": s.beschrijving, "url": ADRES + s.url, "inLanguage": "nl", "isAccessibleForFree": True,
         "author": {"@id": f"{ADRES}/#frits"}, "provider": {"@id": f"{ADRES}/#frits"},
         "isPartOf": {"@id": f"{ADRES}/#site"}, "startDate": s.delen[0].datum.isoformat()}
    if s.doelgroep:
        d["audience"] = {"@type": "EducationalAudience", "educationalRole": s.doelgroep}
    if voorkennis:
        d["coursePrerequisites"] = voorkennis
    if cursus_doen(s):
        d["timeRequired"] = iso_duur(cursus_doen(s))
    if s.cover and s.cover.schema:
        d["image"] = [ADRES + s.cover.schema[k] for k, _, _ in SCHEMA_MATEN if k in s.cover.schema]
    if CATEGORIEEN.get(s.categorie):
        d["genre"] = CATEGORIEEN[s.categorie]["naam"]
    delen = []
    for x in s.delen:
        stap = {"@type": "LearningResource", "position": x.deel, "name": x.stap_titel, "url": ADRES + x.url}
        if x.doetijd:
            stap["timeRequired"] = iso_duur(x.doetijd)
        if x.resultaat:
            stap["teaches"] = x.resultaat
        delen.append(stap)
    d["hasPart"] = delen
    return d


ICOON_NAMEN = ("laptop", "assistent", "terminal", "boek", "hand", "slot", "vink", "doel", "vlag", "klok", "scherm",
               "voor", "uitleg", "tool", "download", "link", "mail")


VERDER_MAX = 3


def verder(item, alle):
    """Verder in het lab, onder elke uitleg (Bram, klus 559; eerder alleen onder een artikel zonder eigen verwijzing).
    Eerst items uit dezelfde categorie, aangevuld met items die onderwerpen delen; wat de tekst zelf al noemt
    (verwijsblok, Lees ook of een gewone link) staat er niet in. Niet onder een tutorial, tool of seriedeel
    (Frits, 01-10-2026: de onderkant was te druk), en geen seriedelen in de lijst (Bram, 01-10-2026)."""
    if item.is_deel or item.vorm != "md" or item.soort not in ("uitleg", "verhaal"):
        return ""
    genoemd = {x.url for x in alle if x is not item and (f"]({x.url}" in item.tekst or f"]({live_url(x)}" in item.tekst)}
    kandidaten = [x for x in leren_items(alle) if x is not item and not x.is_deel and x.url not in genoemd]
    # binnen de categorie: wat de meeste onderwerpen deelt eerst, dan het nieuwste
    zelfde = sorted((x for x in kandidaten if item.categorie and x.categorie == item.categorie),
                    key=lambda x: (len(set(x.tags) & set(item.tags)), x.datum), reverse=True)
    aanvulling = sorted((x for x in kandidaten if x not in zelfde and set(x.tags) & set(item.tags)),
                        key=lambda x: (len(set(x.tags) & set(item.tags)), x.datum), reverse=True)
    anderen = (zelfde + aanvulling)[:VERDER_MAX]
    if not anderen:
        return ""
    c = item.categorie_info
    alles = ""
    if c and c["slug"] in STAAT["categorieen"] and not item.concept:
        alles = f'<a class="cat-alles" href="/leren/{c["slug"]}/">Alles in {esc(c["naam"])}{icoon("pijl")}</a>'
    kaarten = "\n".join(kaart(x, uitleg=False) for x in anderen)
    return f"""<section class="verder sectie" aria-labelledby="verder-titel">
  <div class="sectie-kop">
    <h2 id="verder-titel">Lees verder</h2>
    {alles}
  </div>
  <ul class="rooster">
{kaarten}
  </ul>
</section>"""


def schema_extra(item):
    """articleSection en keywords; op een deel isPartOf de serie met position."""
    extra = {}
    if item.categorie_info:
        extra["articleSection"] = item.categorie_info["naam"]
    if item.tags:
        extra["keywords"] = ", ".join(item.tags)
    deel_van = [{"@id": f"{ADRES}/#site"}]
    if item.is_deel:
        s = STAAT["series"][item.serie]
        deel_van.append({"@type": ["Course", "CreativeWorkSeries"] if s.cursus else "CreativeWorkSeries",
                         "@id": f"{ADRES}{s.url}#serie", "name": s.titel, "url": ADRES + s.url})
        extra["position"] = item.deel
        if item.is_stap:
            # Een stap in een cursus: ook een LearningResource met doetijd, resultaat en waar hij op voortbouwt.
            if item.doetijd:
                extra["timeRequired"] = iso_duur(item.doetijd)
            if item.resultaat:
                extra["teaches"] = item.resultaat
            na = s.na(item)
            vorige = next((x for x in s.stappen if x.deel == na), None)
            if vorige:
                extra["competencyRequired"] = f"Stap {vorige.deel}: {vorige.stap_titel}"
    extra["isPartOf"] = deel_van if len(deel_van) > 1 else deel_van[0]
    return extra


def bouw_artikel(item, alle):
    lijf = markdown(item.tekst, maak_verwijzing(item, alle))
    stapkop = stap_kop_html(item)
    inhoud = f"""{item_kop(item, feiten_extra=[("klok", item.leestijd)])}
<div class="wrap">
  <article class="artikel">
    {stapkop}
    {kop_beeld(item)}
    {lijf}
    {onderwerpen_html(item)}
    {delen_html(item)}
    {auteursblok(item)}
    {transparantie_html(item)}
    {serie_nav_html(item)}
    {"" if stapkop else aanmeldblok()}
  </article>
  {verder(item, alle)}
</div>{cursus_gegevens(STAAT["series"][item.serie]) if stapkop else ""}"""
    c_kop, c_voet = cursus_extra([item.serie] if stapkop else [])
    schema = jsonld(
        {"@type": ["Article", "LearningResource"] if stapkop else "Article", "headline": item.titel, "description": item.beschrijving,
         "inLanguage": "nl", "datePublished": item.datum.isoformat(), "dateModified": item.bijgewerkt.isoformat(),
         "author": {"@id": auteur_id(auteur_van(item))}, "publisher": {"@id": f"{ADRES}/#frits"},
         "image": schema_beeld(item), "mainEntityOfPage": ADRES + item.url,
         **schema_extra(item)},
        *persoon_schemas(item), WEBSITE,
        item_kruimelpad_schema(item))
    pagina(item.url, titel=item.seotitel, beschrijving=item.beschrijving, inhoud=inhoud, url=item.url,
           menu="series" if item.is_deel else "leren", ogtype="article", deel=deelbeeld(item.slug), schema=schema,
           noindex=item.concept, extra_voet="\n  ".join(x for x in (delen_script(item), beweging_html()[1], c_voet,
                                                                 "" if stapkop else nieuwsbrief_script()) if x),
           extra_kop=f'<meta property="article:published_time" content="{item.datum.isoformat()}">\n'
                     f'  <meta property="article:modified_time" content="{item.bijgewerkt.isoformat()}">'
                     + (f"\n  {beweging_html()[0]}" if beweging_html()[0] else "")
                     + (f"\n  {c_kop}" if c_kop else ""))


EXTERNE_LINK = re.compile(r'<a\b([^>]*\bhref="https?://(?!(?:www\.)?ai-leerlab\.nl[/"])[^"]*"[^>]*)>(.*?)</a>', re.S)


def extern_nieuw_tabblad(tekst):
    """Externe links in een tutorial of tool openen in een nieuw tabblad, zodat je de tool niet uit gaat
    en je voortgang blijft staan (Frits, 05-10-2026). Een link met een eigen target blijft zoals hij is.
    Schermlezers horen dat er een nieuw tabblad opengaat."""
    def vervang(m):
        attr, binnen = m.group(1), m.group(2)
        if re.search(r'\btarget=', attr):
            return m.group(0)
        if re.search(r'\brel="', attr):
            attr = re.sub(r'\brel="([^"]*)"', lambda r: r.group(0) if "noopener" in r.group(1).split()
                          else f'rel="{r.group(1)} noopener"', attr)
        else:
            attr += ' rel="noopener"'
        return f'<a{attr} target="_blank">{binnen}<span class="sr"> (opent in een nieuw tabblad)</span></a>'
    return EXTERNE_LINK.sub(vervang, tekst)


def bouw_html_item(item, alle):
    """Een item met eigen HTML (tutorial, later een tool). De tekst komt uit het bestand zelf."""
    lede = f'<p class="lede">{esc(item.lede)}</p>' if item.lede else ""
    feiten = [tuple(x.split("=", 1)) for x in item.meta.get("feiten", "").split("|") if "=" in x]
    # Een tool met de markering DEELKNOPPEN krijgt de deelrij op die plek (bij de uitslag) en niet onderaan.
    eigen_delen = DEELKNOPPEN in item.tekst
    tekst = item.tekst.replace(DEELKNOPPEN, delen_html(item, altijd=True)) if eigen_delen else item.tekst
    tekst = extern_nieuw_tabblad(tekst)
    # GenAI-vermelding: niet bij tutorials (Frits, 30-09-2026), wel bij een tool met een veld transparantie.
    gemaakt = transparantie_html(item) if item.soort == "tool" and item.transparantie else ""
    inhoud = f"""{item_kop(item, lede, [(a.strip(), b.strip()) for a, b in feiten])}
<div class="wrap">
  <div class="{esc(item.meta.get('klasse', 'eigen'))}">
{tekst}
  </div>
  {onderwerpen_html(item)}
  {"" if eigen_delen else delen_html(item)}
  {gemaakt}
  {verder(item, alle)}
</div>"""
    stappen = [s.strip() for s in item.meta.get("stappen", "").split("|") if s.strip()]
    hoofd = {"@type": ["LearningResource", "HowTo"] if stappen else "LearningResource",
             "name": item.titel, "description": item.beschrijving, "inLanguage": "nl",
             "learningResourceType": item.soortlabel, "url": ADRES + item.url,
             "datePublished": item.datum.isoformat(), "dateModified": item.bijgewerkt.isoformat(),
             "image": schema_beeld(item),
             "author": {"@id": auteur_id(auteur_van(item))},
             "audience": [{"@type": "EducationalAudience",
                           "educationalRole": "student" if v.startswith("student") else "teacher"} for v in item.voor]}
    extra = schema_extra(item)
    extra.pop("isPartOf", None)
    hoofd.update(extra)
    if stappen:
        hoofd["step"] = [{"@type": "HowToStep", "position": n + 1, "name": s, "url": f"{ADRES}{item.url}#stap-{n + 1}"}
                         for n, s in enumerate(stappen)]
    # hulpmiddelen: ChatGPT Work | Claude  -> de tools waarmee je de tutorial kunt volgen (HowToTool)
    hulp = [h.strip() for h in item.meta.get("hulpmiddelen", "").split("|") if h.strip()]
    if stappen and hulp:
        hoofd["tool"] = [{"@type": "HowToTool", "name": h} for h in hulp]
    schema = jsonld(hoofd, *persoon_schemas(item), WEBSITE, item_kruimelpad_schema(item))
    script = item.meta.get("script", "")
    pagina(item.url, titel=item.seotitel, beschrijving=item.beschrijving, inhoud=inhoud, url=item.url,
           menu="tools" if item.map == "tools" else "leren", deel=deelbeeld(item.slug), schema=schema,
           noindex=item.concept,
           extra_voet="\n  ".join(x for x in (
               f'<script src="{esc(script)}?v={VERSIE}" defer></script>' if script else "",
               delen_script(item, altijd=eigen_delen)) if x))


def kaart_figuur(slug):
    """Het figuur in de cirkel op de grote kaart van een categorieblok: de avatar van de categorie uit site.json.
    Staat die al in de kop van de beginpagina (nu james-rust), dan de rol-pose, zodat dezelfde avatar
    niet twee keer op de pagina staat (Bram, 02-10-2026)."""
    naam = CATEGORIEEN[slug].get("avatar", "")
    if naam and figuur(naam) == figuur(SITE["home"].get("avatar")):   # ook bij een tijdelijke versie (james-sint)
        rol = re.sub(r"-rust$", "-rol", naam)
        if avatar(rol):
            naam = rol
    return avatar_img(naam, "kaart-figuur", voor_bel=True)


def categorie_keuze(slug, live, uit, ook_niet=frozenset()):
    """(grote kaart, totaal) voor het blok van een categorie op de beginpagina.

    Het uitgelichte item van de beginpagina komt niet terug. Een seriedeel telt als gewoon artikel.
    De grote kaart is het artikel met 'uitgelicht: categorie' (Frits kiest, 02-10-2026), anders het nieuwste.
    De lijst "Laatst verschenen" is vervallen: wat nieuw is, staat op de plank Nieuw (Frits, 08-10-2026)."""
    alle = [x for x in live if x.categorie == slug]
    totaal = len(alle)
    rest = [x for x in alle if x is not uit and id(x) not in ook_niet]   # ook_niet: delen die al in een serieblok staan
    if not rest:
        return None, totaal, []
    gemarkeerd = [x for x in rest if x.uitgelicht_categorie]
    if len(gemarkeerd) > 1:
        let_op(f"categorie '{slug}': meer dan één artikel met 'uitgelicht: categorie' ("
               + ", ".join(os.path.basename(x.pad) for x in gemarkeerd)
               + f"); de beginpagina neemt de nieuwste: {os.path.basename(gemarkeerd[0].pad)}")
    groot = gemarkeerd[0] if gemarkeerd else rest[0]
    # De rest van de categorie, nieuwste eerst, voor de plank onder de grote kaart (alleen bij "plank": true).
    return groot, totaal, [x for x in rest if x is not groot]


def voet_van(item, nieuw):
    if item.is_deel:
        s = STAAT["series"][item.serie]
        return voet_html(item, s.titel, s.kaartnaam, vet=True, nieuw=nieuw, tijd=item.leestijd)
    return voet_html(item, voor_tekst(item.voor), voor_kort(item.voor), nieuw=nieuw, tijd=item.leestijd)


def groot_kaart(item, slug, breed):
    """De grote kaart links in een categorieblok, met rechtsonder de belletjes en het figuur van de categorie.
    Breed (bij een categorie met alleen dit artikel): titel links, uitleg rechts, over de hele breedte."""
    voet, klasse = voet_van(item, is_nieuw(item))
    label = f'<p class="label"><span class="soort">{kaart_label(item)}</span>{datum_pill(item)}</p>'
    titel = f'<h3><a href="{item.url}">{titel_html(item)}</a></h3>'
    uitleg = f'<p class="uitleg">{esc(item.kaarttekst)}</p>'
    cover = cover_html(item, "groot")
    if cover:
        # Het beeld van het artikel vervangt het figuur in de bel (Frits, klus 559): cover links, tekst rechts.
        return f"""<article class="kaart kaart-groot met-cover{klasse}">
        {cover}
        <div class="kaart-tekst">
          {label}
          {titel}
          {uitleg}
          {voet}
        </div>
      </article>"""
    sfeer = ('<span class="bel-kaart" aria-hidden="true"></span><span class="bel-kaart klein" aria-hidden="true"></span>'
             + kaart_figuur(slug))
    if breed:
        return f"""<article class="kaart kaart-groot kaart-breed met-figuur{klasse}">
        {sfeer}
        <div class="links">
          {label}
          {titel}
        </div>
        <div class="rechts">
          {uitleg}
          {voet}
        </div>
      </article>"""
    return f"""<article class="kaart kaart-groot met-figuur{klasse}">
        {sfeer}
        {label}
        {titel}
        {uitleg}
        {voet}
      </article>"""


def categorie_blok(slug, groot, totaal, rest=()):
    """Een blok per categorie: de keuze van Frits als brede kaart en de link naar de categorie.
    De lijst "Laatst verschenen" staat er niet meer in; dat doet de plank Nieuw (Frits, 08-10-2026).
    Met "plank": true bij de categorie in site.json komt onder de grote kaart een plank met de rest van de
    categorie, nieuwste eerst, met dezelfde bediening als de plank Nieuw (Frits, 08-10-2026: eerst Didactiek,
    "daar komen veel artikelen"). De grote kaart en het uitgelichte item van de pagina staan er niet nog eens op."""
    c = CATEGORIEEN[slug]
    alles = f'<a class="cat-alles" href="/leren/{slug}/">Alles in {esc(c["naam"])} <span class="aantal">{totaal}</span>{icoon("pijl")}</a>'
    plank, pijlen = "", ""
    if c.get("plank") and rest:
        weinig = len(rest) <= PLANK_DREMPEL
        id_ = f"{slug}-baan"
        kaarten = "\n".join(f"<li>{kaart(x, is_nieuw(x), tag='article', uitleg=False)}</li>" for x in rest)
        eind = ""
        if not weinig:
            pijlen = pijlen_html(id_, "artikelen")
            eind = (f'\n<li class="eind"><a class="plank-eind" href="/leren/{slug}/"><span class="aantal">{totaal} in totaal</span>'
                    f'Alles in {esc(c["naam"])}{icoon("pijl")}</a></li>')
        plank = f"""
    <div class="plank cat-plank{' weinig' if weinig else ''}">
      <ul class="plank-baan" id="{id_}" aria-label="Meer in {esc(c["naam"])}">
{kaarten}{eind}
      </ul>
    </div>"""
    acties = f'<div class="sectie-acties cat-acties">{pijlen}{alles}</div>' if pijlen else alles
    return f"""<section class="cat-blok enkel{' met-plank' if plank else ''}" aria-labelledby="c-{slug}">
    <h2 id="c-{slug}">{esc(c["naam"])}</h2>
    <p class="cat-lede">{esc(c["lede"])}</p>
    <div class="cat-lijf">
      {groot_kaart(groot, slug, True)}
    </div>{plank}
    {acties}
  </section>"""


def pijlen_html(id_, wat):
    """Twee ronde pijlknoppen voor een plank. Ze staan in de HTML, maar de css toont ze alleen met
    JavaScript, met een muis en als er iets te scrollen is (plank.js). De plank werkt zonder."""
    return (f'<div class="pijlen">'
            f'<button class="pijl terug" type="button" aria-label="Vorige {wat}" aria-controls="{id_}">{icoon("pijl-terug")}</button>'
            f'<button class="pijl verder" type="button" aria-label="Volgende {wat}" aria-controls="{id_}">{icoon("pijl")}</button>'
            f'</div>')


def plank_nieuw(items, alle_leren):
    """De plank "Nieuw in het lab" (Bram, 08-10-2026): een rij gewone kaarten die op de tekstkolom begint en
    doorloopt tot de rand van het scherm. Scrollen met trackpad, touch of Tab; pijlen alleen met een muis.
    Alle kaarten zijn gewone links in een lijst, er wordt niets later ingeladen. Bij drie items of minder geen
    plank maar een gewone rij, zonder slotkaart. Geen items: geen sectie."""
    if not items:
        return ""
    aantal = len(alle_leren)
    wat = "artikelen en tools" if STAAT["tools"] else "artikelen"
    alles = f'<a class="cat-alles" href="/leren/">Alles op Leren <span class="aantal">{aantal}</span>{icoon("pijl")}</a>'
    kaarten = "\n".join(f"<li>{kaart(x, is_nieuw(x), tag='article', uitleg=False)}</li>" for x in items)
    weinig = len(items) <= PLANK_DREMPEL
    if weinig:
        pijlen = eind = onder = ""
    else:
        pijlen = pijlen_html("nieuw-baan", "artikelen")
        eind = (f'\n<li class="eind"><a class="plank-eind" href="/leren/"><span class="aantal">{aantal} {wat}</span>'
                f'Alles op Leren{icoon("pijl")}</a></li>')
        onder = alles.replace('class="cat-alles"', 'class="cat-alles sectie-onder"')
    return f"""<section class="sectie" aria-labelledby="nieuw">
    <div class="sectie-kop">
      <div><h2 id="nieuw">Nieuw in het lab</h2></div>
      <div class="sectie-acties">{pijlen}{alles}</div>
    </div>
    <div class="plank{' weinig' if weinig else ''}">
      <ul class="plank-baan" id="nieuw-baan" aria-labelledby="nieuw">
{kaarten}{eind}
      </ul>
    </div>{onder}
  </section>"""


def serie_blok(s):
    """Een lopende serie op de beginpagina (Bram, 08-10-2026): een lijn met genummerde haltes in leesvolgorde,
    onder elke halte het deel. Het laatst verschenen deel heeft een volle halte; nieuw zie je aan het kiemplantje
    op het deel zelf, zodat de volgorde nooit schuift. Daarna alleen het eerstvolgende geplande deel, gestippeld,
    met een datum en zonder titel of link."""
    eerste, laatste = s.delen[0], s.nieuwste
    volgt = s.eerstvolgende
    n = len(s.delen)
    if s.aantal:
        stand = f"{n} van de {s.aantal} delen verschenen. Lees ze op volgorde."
    elif n == 1:
        stand = f"Deel {eerste.deel} is verschenen."
    else:
        stand = f"{n} delen verschenen. Lees ze op volgorde."
    begin = f"Begin bij deel {eerste.deel}" if n > 1 else f"Lees deel {eerste.deel}"
    rijen = [(x.deel, x) for x in s.delen] + ([(volgt.deel, None)] if volgt else [])
    rijen.sort(key=lambda r: r[0])
    li = []
    for i, (nr, x) in enumerate(rijen):
        klassen = []
        if x is None:
            klassen.append("gepland")
        elif x is laatste and n > 1:
            klassen.append("laatst-uit")
        if i + 1 < len(rijen) and rijen[i + 1][1] is None:
            klassen.append("naar-gepland")      # de lijn naar een deel dat nog moet komen, is gestippeld
        k = f' class="{" ".join(klassen)}"' if klassen else ""
        if x is None:
            kaart_ = f'<div class="deel-kaart"><p><span class="sr">Deel {nr}: </span><b>Volgt</b> op {datum_dag(volgt.datum)}</p></div>'
        else:
            # Het laatst verschenen deel: de volle halte met het woord erbij; dat zegt al dat het nieuw is.
            if "laatst-uit" in klassen:
                nieuw = NIEUWSTE_WOORD
            else:
                nieuw = NIEUW_ICOON if is_nieuw(x) else ""
            kaart_ = (f'<div class="deel-kaart"><h3><a href="{x.url}"><span class="sr">Deel {nr}: </span>{esc(x.titel)}</a></h3>'
                      f'<p class="meta"><time datetime="{x.datum.isoformat()}">{datum_kort(x.datum)}</time>{nieuw}</p></div>')
        li.append(f'<li{k}><span class="halte" aria-hidden="true">{nr}</span>\n          {kaart_}</li>')
    id_ = f"s-{s.slug}"
    return f"""<section class="sectie serie-blok" aria-labelledby="{id_}">
    <p class="label">{icoon("serie")}Serie · lopend</p>
    <div class="sectie-kop">
      <div><h2 id="{id_}">{esc(s.titel)}</h2><p class="lede-klein">{esc(s.lede)}</p><p class="serie-stand">{esc(stand)}</p></div>
      <div class="sectie-acties serie-kop-acties">{pijlen_html(id_ + "-baan", "delen")}<a class="serie-begin" href="{eerste.url}">{begin}{icoon("pijl")}</a></div>
    </div>
    <div class="plank">
      <ol class="plank-baan lees-delen" id="{id_}-baan" aria-label="Delen van {esc(s.titel)}, in leesvolgorde">
        {chr(10).join("        " + x for x in li).strip()}
      </ol>
    </div>
    <a class="serie-alle" href="{s.url}">Over deze serie{icoon("pijl")}</a>
  </section>"""


def filter_attr(item):
    """data-soort en data-voor voor het filter op Leren en de categoriepagina's (filter.js)."""
    soort = "serie" if item.is_deel else item.soort
    voor = " ".join(sorted({"studenten" if v.startswith("student") else "docenten" if v.startswith("docent") else v
                            for v in item.voor}))
    return f' data-soort="{esc(soort)}" data-voor="{esc(voor)}"'


def uitgelicht_html(uit, attr=""):
    """Het uitgelichte item op de beginpagina (Fris licht, klus 1473): een lichtgroen vlak met links het etiket
    Nieuw (alleen in de eerste week), soort, datum en auteur, de titel, de korte tekst en één primaire knop. Rechts
    het eigen beeld, of zonder beeld de figuur op de onderrand. Niet lui laden: het staat bovenaan in beeld."""
    c = uit.cover
    foto = bool(c and c.soort in ("vol", "plaat"))
    nieuw = '<span class="etiket">Nieuw</span>' if is_nieuw(uit) else ""
    soort = SOORTEN.get(uit.soort, ("", "", ""))[0] or uit.kaartlabel
    meta = (f'<p class="meta">{nieuw}<span>{esc(soort)}</span><span class="sep" aria-hidden="true">·</span>'
            f'<time datetime="{uit.datum.isoformat()}">{datum_nl(uit.datum)}</time><span class="sep" aria-hidden="true">·</span>'
            f'<span>{esc(auteur_van(uit)["naam"])}</span></p>')
    actie = SOORTEN.get(uit.soort, ("", "", "Lees verder"))[2]
    tekst = f"""<div class="uit-tekst">
    {meta}
    <h2 id="uitgelicht-titel">{titel_html(uit)}</h2>
    <p>{esc(uit.kaarttekst)}</p>
    <a class="knop knop-primair" href="{uit.url}" aria-describedby="uitgelicht-titel">{esc(actie)}</a>
  </div>"""
    if foto:
        beeld = cover_html(uit, "uitgelicht", lui=False)
        return f'<section class="uit" aria-labelledby="uitgelicht-titel"{attr}>\n  {tekst}\n  {beeld}\n</section>'
    fig = avatar_img(uit.avatar, "uit-fig")
    return f'<section class="uit los" aria-labelledby="uitgelicht-titel"{attr}>\n  {tekst}\n  {fig}\n</section>'


def mozaiek(items):
    """Tegels in het mozaïek van de beginpagina: een tegel met eigen beeld twee kolommen, een met figuur één.
    Elke rij is drie kolommen vol: breed + smal of drie smal, in de volgorde van de datum. Past een brede tegel
    niet meer in de rij, dan wordt hij smal. Een laatste rij die niet vol is, valt weg (de rest staat op Leren),
    zodat er nooit een gat in het mozaïek staat."""
    rijen, rij, vrij = [], [], 3
    for x in items:
        foto = bool(x.cover and x.cover.soort in ("vol", "plaat"))
        breed = foto and vrij >= 2
        rij.append((x, breed))
        vrij -= 2 if breed else 1
        if vrij == 0:
            rijen.append(rij)
            rij, vrij = [], 3
    if rij and not rijen:
        rijen.append(rij)
    # Rijen met een brede tegel wisselen af: breed links, dan breed rechts (Frits, 07-12-2026). De gespiegelde rij
    # draait de volgorde in de HTML om, zodat lees- en tabvolgorde gelijk blijven aan wat je ziet.
    k = 0
    for i, r in enumerate(rijen):
        if any(b for _, b in r):
            rijen[i] = sorted(r, key=lambda xb: xb[1] == bool(k % 2))  # even: breed eerst, oneven: breed laatst
            k += 1
    regels = [kaart(x, breed=b) for r in rijen for x, b in r]
    return '<ul class="rooster mozaiek" aria-labelledby="nieuwste">\n' + "\n".join(regels) + "\n</ul>"


def bouw_home(items):
    """De beginpagina (Fris licht, klus 1473): kop met markeerstift, het uitgelichte item, de nieuwste artikelen
    als mozaïek en de lopende cursussen. De plank, de categorieblokken en de serieblokken van de vorige stijl
    vervallen (DESIGN.md, Layout)."""
    live = [x for x in items if not x.concept]
    live.sort(key=lambda x: x.datum, reverse=True)
    gemarkeerd = [x for x in live if x.uitgelicht]
    if len(gemarkeerd) > 1:
        let_op("meer dan één item heeft 'uitgelicht: ja' (" + ", ".join(os.path.basename(x.pad) for x in gemarkeerd)
               + f"); de beginpagina neemt de nieuwste: {os.path.basename(gemarkeerd[0].pad)}")
    uit = gemarkeerd[0] if gemarkeerd else (live[0] if live else None)
    h = SITE["home"]
    alle_leren = leren_items(items)
    nieuwste = [x for x in alle_leren if x is not uit][:NIEUW_MAX]
    lopend = sorted((s for s in STAAT["series"].values() if s.lopend), key=lambda s: s.nieuwste.datum, reverse=True)
    cursussen = [s for s in lopend[:SERIES_HOME_MAX] if s.cursus]
    cursuslaag = ""
    if cursussen:
        rijen = "\n  ".join(cursus_rij(s) for s in cursussen)
        cursuslaag = f"""<section class="sectie c-laag" aria-labelledby="cursussen-titel">
    <div class="lk">
      <h2 id="cursussen-titel">Cursussen</h2>
      <a class="alle" href="/series/">Alle series</a>
    </div>
    <div class="c-rijen">
  {rijen}
    </div>
  </section>{"".join(cursus_gegevens(s) for s in cursussen)}"""
    wat = "artikelen" if not STAAT["tools"] else "artikelen en tools"
    tegels = ""
    if nieuwste:
        tegels = f"""<section class="tegels" aria-labelledby="nieuwste">
    <div class="lk">
      <h2 id="nieuwste">Nieuwste artikelen</h2>
      <a class="alle" href="/leren/">Alle {len(alle_leren)} {wat}</a>
    </div>
    {mozaiek(nieuwste)}
  </section>"""
    inhoud = f"""{held_html(h)}
{uitgelicht_html(uit) if uit else ""}
{tegels}
{cursuslaag}"""
    getoond = ([uit] if uit else []) + nieuwste + [d for s in cursussen for d in s.delen]
    gezien = []
    for x in getoond:
        if x not in gezien:
            gezien.append(x)
    lijst = {"@type": "ItemList", "itemListElement": [
        {"@type": "ListItem", "position": n + 1, "url": ADRES + x.url, "name": x.titel} for n, x in enumerate(gezien)]}
    c_kop, c_voet = cursus_extra([s.slug for s in cursussen])
    pagina("/", titel=h["seotitel"], beschrijving=h["beschrijving"], inhoud=inhoud, url="/",
           schema=jsonld(WEBSITE, PERSOON, lijst), hoofd_titel=h["seotitel"],
           extra_kop=c_kop or "", extra_voet=c_voet or "")


def held_html(h):
    """De kop van de beginpagina: één zware kop met de markeerstift achter een paar woorden (home.kop_markering
    in site.json), en de inleiding. Geen figuur, geen belletjes (DESIGN.md, Layout)."""
    kop = esc(h["kop"])
    markering = (h.get("kop_markering") or "").strip()
    if markering and esc(markering) in kop:
        kop = kop.replace(esc(markering), f"<mark>{esc(markering)}</mark>", 1)
    elif markering:
        let_op("home.kop_markering in site.json staat niet letterlijk in home.kop")
    return f"""<section class="held" aria-labelledby="titel">
  <h1 id="titel">{kop}</h1>
  <p class="lede">{esc(h["lede"])}</p>
</section>"""


def leren_items(items):
    """Alles wat onder Leren en de categorieën valt: artikelen, tutorials en tools (een tool heeft een categorie,
    zoals de zelftest in Didactiek; Frits, 03-10-2026). Series en losse pagina's niet."""
    return sorted([x for x in items if not x.concept and x.url.startswith(("/leren/", "/tools/"))],
                  key=lambda x: x.datum, reverse=True)


def tabrij(items, actief=""):
    """De categorieën als echte links op /leren/ en /leren/<categorie>/ (vindbaar, werkt zonder JavaScript).
    Op de telefoon één rij die je opzij schuift (Bram, klus 559). Een lege categorie verschijnt niet."""
    if not STAAT["categorieen"]:
        return ""
    def tab(naam, url, n, aan):
        huidig = ' aria-current="page"' if aan else ""
        return f'<li><a href="{url}"{huidig}>{esc(naam)} <span class="aantal">{n}</span></a></li>'
    tabs = [tab("Alles", "/leren/", len(leren_items(items)), not actief)]
    for slug, c in CATEGORIEEN.items():
        if slug in STAAT["categorieen"]:
            tabs.append(tab(c["naam"], f"/leren/{slug}/", len(STAAT["categorieen"][slug]), actief == slug))
    return f'''<nav class="tabrij" aria-label="Categorieën">
      <ul>{"".join(tabs)}</ul>
    </nav>'''


def subfilter_html(leden):
    """Soort en voor wie: filteren in de pagina (filter.js); alle items staan in de HTML. Zonder JavaScript is
    de rij verborgen (hidden), want dan doen de knoppen niets. Een groep met maar één keuze staat er niet."""
    soorten = {}
    for x in leden:
        s = "serie" if x.is_deel else x.soort
        soorten[s] = soorten.get(s, 0) + 1
    namen = {"uitleg": "Uitleg", "serie": "Serie", "tutorial": "Tutorial", "tool": "Tool", "verhaal": "Verhaal"}
    groepen = []
    if len(soorten) > 1:
        knoppen = ['<button type="button" aria-pressed="true" data-soort="">Alle</button>'] + [
            f'<button type="button" aria-pressed="false" data-soort="{s}">{namen.get(s, s.capitalize())} <span class="aantal">{n}</span></button>'
            for s, n in sorted(soorten.items(), key=lambda kv: list(namen).index(kv[0]) if kv[0] in namen else 9)]
        groepen.append(f'<div class="groep" role="group" aria-labelledby="f-soort"><span id="f-soort">Soort</span>{"".join(knoppen)}</div>')
    voor = [x.voor for x in leden]
    if any(set(v) != set(voor[0]) for v in voor):
        knoppen = ('<button type="button" aria-pressed="true" data-voor="">Iedereen</button>'
                   '<button type="button" aria-pressed="false" data-voor="studenten">Studenten</button>'
                   '<button type="button" aria-pressed="false" data-voor="docenten">Docenten</button>')
        groepen.append(f'<div class="groep" role="group" aria-labelledby="f-voor"><span id="f-voor">Voor wie</span>{knoppen}</div>')
    if not groepen:
        return ""
    return (f'<div class="subfilter" data-filter hidden>{"".join(groepen)}</div>'
            '<p class="filter-stand sr" role="status" aria-live="polite"></p>')


def rij_html(item):
    """Een regel in de lijst per maand (variant A, Bram): klein beeld, label met datum, titel, twee regels uitleg,
    voor wie en leestijd. Op de telefoon staat het beeld rechts op 112 px en vervalt de uitleg."""
    voet, klasse = voet_van(item, is_nieuw(item))
    return f'''<li class="rij-li"{filter_attr(item)}>
          <article class="rij{' met-cover' if item.cover else ''}{klasse}">
            {cover_html(item, "rij")}
            <div class="rij-tekst">
              <p class="label"><span class="soort">{kaart_label(item)}</span>{datum_pill(item)}</p>
              <h3><a href="{item.url}">{titel_html(item)}</a></h3>
              <p class="uitleg">{esc(item.kaarttekst)}</p>
              {voet}
            </div>
          </article>
        </li>'''


def rail_html(leden):
    """Rechts naast de lijst (onder de lijst op een smal scherm): de series en de onderwerpen met een eigen pagina."""
    delen = []
    series = sorted(STAAT["series"].values(), key=lambda s: s.nieuwste.datum, reverse=True)
    if series:
        regels = "".join(
            f'<li><a class="serie-a" href="{s.url}"><strong>{esc(s.titel)}</strong>'
            f'<span>{len(s.delen)} {"deel" if len(s.delen) == 1 else "delen"}, {"loopt nog" if s.lopend else "afgerond"}</span></a></li>'
            for s in series)
        delen.append(f'<section aria-labelledby="r-series"><h2 id="r-series">Series</h2><ul>{regels}'
                     f'<li><a class="serie-a" href="/series/"><strong>Alle series</strong><span>Op volgorde lezen</span></a></li></ul></section>')
    tags = sorted(STAAT["onderwerpen"].items(), key=lambda kv: (-len(kv[1]), kv[0]))
    if tags:
        regels = "".join(f'<li><a href="/onderwerp/{t}/"><span>{esc(t[0].upper() + t[1:])}</span><span class="aantal">{len(l)}</span></a></li>'
                         for t, l in tags)
        delen.append(f'<section aria-labelledby="r-onderwerpen"><h2 id="r-onderwerpen">Onderwerpen</h2><ul>{regels}</ul></section>')
    return f'<aside class="rail" aria-label="Verder zoeken">{"".join(delen)}</aside>' if delen else ""


def archief_html(items, leden, actief, uit):
    """Leren, variant A (Frits, klus 559): één item groot bovenaan, daaronder een lijst per
    maand, nieuwste eerst, met een filter. Het grote item staat niet nog eens in de lijst."""
    rest = [x for x in leden if x is not uit]
    maanden = []
    for x in rest:
        sleutel = (x.datum.year, x.datum.month)
        if not maanden or maanden[-1][0] != sleutel:
            maanden.append((sleutel, []))
        maanden[-1][1].append(x)
    secties = []
    for (j, m), lijst in maanden:
        id_ = f"m-{j}-{m:02d}"
        n = len(lijst)
        secties.append(f'''<section class="maand" aria-labelledby="{id_}">
        <h2 id="{id_}">{MAANDEN[m - 1].capitalize()} {j} <span class="aantal" data-aantal="{n}">{n} {"artikel" if n == 1 else "artikelen"}</span></h2>
        <ul class="maand-lijst">
        {"".join(rij_html(x) for x in lijst)}
        </ul>
      </section>''')
    groot = uitgelicht_html(uit, filter_attr(uit)) if uit else ""
    return f'''<div class="wrap archief-pagina">
  <div class="filter">
    {tabrij(items, actief)}
    {subfilter_html(leden)}
  </div>
  {groot}
  <div class="archief">
    <div class="maanden">
      {"".join(secties)}
      <p class="filter-leeg" hidden>Hier staat nog niets bij deze keuze. <button type="button" class="link-knop" data-wis>Toon alles</button></p>
    </div>
    {rail_html(leden)}
  </div>
</div>'''


def grote_keuze(leden, veld):
    """Het item dat groot bovenaan staat: de keuze van Frits (veld uitgelicht of uitgelicht_categorie), anders het nieuwste."""
    gekozen = [x for x in leden if getattr(x, veld)]
    return gekozen[0] if gekozen else (leden[0] if leden else None)


FILTER_JS = "/assets/filter.js"


def filters_html(items, actief=""):
    """De filters boven een overzicht (Fris licht, klus 1473): een rij Categorie met het aantal, als echte links
    naar de categoriepagina's (vindbaar, werkt zonder JavaScript). Een rij Auteur komt er pas bij als er meer dan
    één auteur is. Een categorie zonder artikelen krijgt geen filter."""
    if not STAAT["categorieen"]:
        return ""
    def fp(naam, url, n, aan, beeld=""):
        huidig = ' aria-current="page"' if aan else ""
        tel = f' <small>{n}</small>' if n is not None else ""
        return f'<a class="fp" href="{url}"{huidig}>{beeld}{esc(naam)}{tel}</a>'
    cats = [fp("Alles", "/leren/", len(leren_items(items)), not actief)]
    for slug, c in CATEGORIEEN.items():
        if slug in STAAT["categorieen"]:
            cats.append(fp(c.get("label", c["naam"]), f"/leren/{slug}/", len(STAAT["categorieen"][slug]), actief == slug))
    rijen = [f'<div class="frij"><span class="fl">Categorie</span>{"".join(cats)}</div>']
    if len(AUTEURS) > 1:
        auts = [fp(a["naam"], auteur_url(a), None, actief == a["slug"], portret_html(a, "portret mini"))
                for a in AUTEURS.values()]
        rijen.append(f'<div class="frij"><span class="fl">Auteur</span>{"".join(auts)}</div>')
    return f'<nav class="filters" aria-label="Filter op categorie">{"".join(rijen)}</nav>'


def paginakop(titel, lede="", terug=None):
    """De kop van een overzicht, Over, Apps of Tools: zware h1 op wit, met de inleiding eronder."""
    t_ = f'<a class="terug" href="{terug[1]}"><span aria-hidden="true">←</span> {esc(terug[0])}</a>' if terug else ""
    l_ = f'<p class="lede">{esc(lede)}</p>' if lede else ""
    return f"""<section class="lijst-kop" aria-labelledby="titel">
  {t_}
  <h1 id="titel">{esc(titel)}</h1>
  {l_}
</section>"""


def bouw_leren(items):
    """Leren (Fris licht, klus 1473): paginakop, filter Categorie, het aantal en gelijke tegels, nieuwste eerst.
    De lijst per maand, de rail en het filter op soort en voor wie vervallen (DESIGN.md)."""
    live = leren_items(items)
    n = len(live)
    inhoud = f"""{paginakop("Leren", SITE["leren"]["lede"])}
<div class="lijst">
  {filters_html(items)}
  <p class="telling">{n} {"artikel" if n == 1 else "artikelen"}, het nieuwste eerst</p>
  {raster(live, niveau=2)}
</div>"""
    pagina("/leren/", titel=SITE["leren"]["seotitel"], beschrijving=SITE["leren"]["beschrijving"], inhoud=inhoud,
           url="/leren/", menu="leren",
           schema=lijst_schema("Leren", "/leren/", SITE["leren"]["beschrijving"], live,
                               ("AI-leerlab", "/"), ("Leren", None)))


def bouw_tools(items):
    """/tools/ met alle live tools, alleen als er een is. De menulink Tools hangt aan dezelfde lijst."""
    if not STAAT["tools"]:
        return
    t = SITE["tools"]
    inhoud = f"""{paginakop("Tools", t["lede"])}
<div class="lijst">
  {raster(STAAT["tools"], niveau=2)}
</div>"""
    pagina("/tools/", titel=t["seotitel"], beschrijving=t["beschrijving"], inhoud=inhoud, url="/tools/", menu="tools",
           schema=lijst_schema("Tools", "/tools/", t["beschrijving"], STAAT["tools"],
                               ("AI-leerlab", "/"), ("Tools", None)))
    EXTRA.append(("/tools/", max(x.bijgewerkt for x in STAAT["tools"])))


def lijst_schema(naam, url, beschrijving, leden, *kruimels):
    return jsonld({"@type": "CollectionPage", "name": naam, "url": ADRES + url, "description": beschrijving,
                   "isPartOf": {"@id": f"{ADRES}/#site"},
                   "mainEntity": {"@type": "ItemList", "itemListElement": [
                       {"@type": "ListItem", "position": n + 1, "url": ADRES + x.url, "name": x.titel}
                       for n, x in enumerate(leden)]}},
                  WEBSITE, PERSOON, kruimelpad(*kruimels))


def bouw_categorieen(items):
    """Een pagina per categorie met artikelen: /leren/<categorie>/, met de tabrij."""
    for slug, leden in STAAT["categorieen"].items():
        c = CATEGORIEEN[slug]
        # Het item met 'uitgelicht: categorie' staat ook op de categoriepagina vooraan (Frits, 03-10-2026);
        # daarna de rest, nieuwste eerst.
        # Het item met 'uitgelicht: categorie' staat vooraan (Frits, 03-10-2026). Hier blijft het raster van kaarten
        # (DESIGN.md, klus 559: de lijst per maand is alleen voor Leren).
        leden = sorted(leden, key=lambda x: not x.uitgelicht_categorie)
        url = f"/leren/{slug}/"
        n = len(leden)
        inhoud = f"""{paginakop(c["naam"], c["lede"], ("Leren", "/leren/"))}
<div class="lijst">
  {filters_html(items, slug)}
  <p class="telling">{n} {"artikel" if n == 1 else "artikelen"} in {esc(c["naam"])}</p>
  {raster(leden, niveau=2)}
</div>"""
        pagina(url, titel=c["seotitel"], beschrijving=c["beschrijving"], inhoud=inhoud, url=url, menu="leren",
               schema=lijst_schema(c["naam"], url, c["beschrijving"], leden,
                                   ("AI-leerlab", "/"), ("Leren", "/leren/"), (c["naam"], None)))
        EXTRA.append((url, max(x.bijgewerkt for x in leden)))


def auteur_filter(leden):
    """Het categoriefilter op een auteurspagina (DESIGN.md, Auteurspagina): knoppen met aria-pressed die de tegels
    in de pagina filteren (auteurfilter.js). Alle tegels staan in de HTML; zonder JavaScript is de rij verborgen,
    want dan doen de knoppen niets. Een categorie zonder artikelen van deze auteur krijgt geen knop."""
    tel = {}
    for x in leden:
        if x.categorie in CATEGORIEEN:
            tel[x.categorie] = tel.get(x.categorie, 0) + 1
    if len(tel) < 2:
        return ""
    knoppen = [f'<button class="fp" type="button" aria-pressed="true" data-cat="">Alles <small>{len(leden)}</small></button>']
    for slug, c in CATEGORIEEN.items():
        if slug in tel:
            knoppen.append(f'<button class="fp" type="button" aria-pressed="false" data-cat="{slug}">'
                           f'{esc(c.get("label", c["naam"]))} <small>{tel[slug]}</small></button>')
    return (f'<div class="filters" data-filter hidden><div class="frij" role="group" aria-label="Filter op categorie">'
            f'<span class="fl" aria-hidden="true">Categorie</span>{"".join(knoppen)}</div></div>')


def bouw_auteurs(items):
    """Een pagina per auteur: /auteurs/<slug>/ (Fris licht, klus 1473). Lichtgroen vlak met groot portret, het
    woord Auteur, de naam als h1, functie, korte tekst en links; daaronder het aantal en de tegels zonder naam.
    Titel in Google: "Artikelen van <naam> over leren werken met AI" (Frits, 07-12-2026). ProfilePage."""
    live = leren_items(items)
    for a in AUTEURS.values():
        leden = [x for x in live if auteur_van(x)["slug"] == a["slug"]]
        url = auteur_url(a)
        n = len(leden)
        links = []
        if a.get("linkedin"):
            links.append(f'<a class="stil" href="{esc(a["linkedin"])}" rel="noopener">LinkedIn</a>')
        links.append('<a class="stil" href="/over/">Over AI-leerlab</a>')
        groot = (f'<img class="portret groot-xl" src="{esc(a["portret"])}" width="440" height="542" alt="Getekend portret van {esc(a["naam"])}">'
                 if a.get("portret") else portret_html(a, "portret groot-xl"))
        inhoud = f"""<section class="akop" aria-labelledby="titel">
  {groot}
  <div>
    <span class="etiket">Auteur</span>
    <h1 id="titel">{esc(a["naam"])}</h1>
    <p class="rol">{esc(a.get("functie", ""))}</p>
    <p class="bio">{esc(a.get("kort", ""))}</p>
    <p class="ab-links">{" ".join(links)}</p>
  </div>
</section>
<div class="lijst" data-auteurfilter>
  <p class="telling" aria-live="polite"><span data-telling>{n}</span> {"artikel" if n == 1 else "artikelen"} van {esc(a["naam"].split()[0])}, het nieuwste eerst</p>
  {auteur_filter(leden)}
  <ul class="rooster">
{chr(10).join(kaart(x, auteur=False, attr=f' data-cat="{esc(x.categorie or "")}"') for x in leden)}
  </ul>
</div>"""
        seotitel = a.get("seotitel") or f"Artikelen van {a['naam']} over leren werken met AI"
        beschrijving = a.get("beschrijving") or f"Alle artikelen en tutorials van {a['naam']} over werken met AI in het hoger onderwijs."
        schema = jsonld({"@type": "ProfilePage", "url": ADRES + url, "name": seotitel,
                         "mainEntity": {"@id": auteur_id(a)}, "isPartOf": {"@id": f"{ADRES}/#site"}},
                        persoon_schema(a), WEBSITE,
                        kruimelpad(("AI-leerlab", "/"), (a["naam"], None)))
        pagina(url, titel=seotitel, beschrijving=beschrijving, inhoud=inhoud, url=url, schema=schema,
               hoofd_titel=seotitel, ogtype="profile",
               extra_voet=f'<script src="/assets/auteurfilter.js?v={VERSIE}" defer></script>')
        EXTRA.append((url, max((x.bijgewerkt for x in leden), default=datetime.date.today())))


def bouw_onderwerpen():
    """/onderwerp/<tag>/, alleen voor onderwerpen met minstens ONDERWERP_DREMPEL artikelen."""
    for tag, leden in STAAT["onderwerpen"].items():
        url = f"/onderwerp/{tag}/"
        naam = tag[0].upper() + tag[1:]
        seotitel = f"{naam} en AI: artikelen en tutorials"
        beschrijving = (f"Alle artikelen en tutorials van AI-leerlab over {tag}, "
                        "voor studenten en docenten in het hoger onderwijs.")
        inhoud = f"""{paginakop(naam, f"Alles in het lab over {tag}. Het nieuwste staat bovenaan.", ("Leren", "/leren/"))}
<div class="lijst">
  {raster(leden, niveau=2)}
</div>"""
        pagina(url, titel=seotitel, beschrijving=beschrijving, inhoud=inhoud, url=url, menu="leren",
               schema=lijst_schema(naam, url, beschrijving, leden,
                                   ("AI-leerlab", "/"), ("Leren", "/leren/"), (naam, None)))
        EXTRA.append((url, max(x.bijgewerkt for x in leden)))


def serie_feiten(s):
    feiten = [f'<li>{icoon("tutorial")}{len(s.delen)} {"deel" if len(s.delen) == 1 else "delen"}</li>']
    sinds = f"Sinds {datum_nl(s.delen[0].datum)}"
    if s.lopend and (s.dag or s.ritme):
        sinds += f", elke {s.dag}" if s.dag else f", {s.ritme}"
    feiten.append(f'<li>{icoon("klok")}{esc(sinds)}</li>')
    c = CATEGORIEEN.get(s.categorie)
    if c:
        naam = (f'<a href="/leren/{c["slug"]}/">{esc(c["naam"])}</a>' if c["slug"] in STAAT["categorieen"]
                else esc(c["naam"]))
        feiten.append(f'<li>{icoon("uitleg")}{naam}</li>')
    return f'<ul class="feiten">{"".join(feiten)}</ul>'


def bouw_series():
    """/series/ en /series/<naam>/, alleen voor series met minstens één gepubliceerd deel."""
    if not STAAT["series"]:
        return
    for s in STAAT["series"].values():
        nieuwste = s.delen[-1]
        knoppen = f'<a class="knop knop-primair" href="{s.delen[0].url}">Begin bij deel 1{icoon("pijl")}</a>'
        if len(s.delen) > 1:
            knoppen += f'\n            <a class="tekstlink" href="#deel-{nieuwste.deel}">Lees het nieuwste deel</a>'
        rijen = []
        for x in s.delen:
            is_nieuwste = x is nieuwste and s.lopend and len(s.delen) > 1
            nieuw = NIEUWSTE_WOORD if is_nieuwste else (NIEUW_ICOON if is_nieuw(x) else "")
            rijen.append(f"""<li class="deel{' nieuwste' if is_nieuwste else ''}" id="deel-{x.deel}">
          <span class="nr" aria-hidden="true">{x.deel}</span>
          <h3><a href="{x.url}"><span class="sr">Deel {x.deel}: </span>{esc(x.titel)}</a></h3>
          <p>{esc(x.kaarttekst)}</p>
          <p class="wanneer"><time datetime="{x.datum.isoformat()}">{datum_nl(x.datum)}</time>{nieuw}</p>
        </li>""")
        if s.lopend and s.gepland:
            g = s.gepland[0]
            rijen.append(f"""<li class="deel gepland">
          <span class="nr" aria-hidden="true">{g.deel}</span>
          <h3>Deel {g.deel} verschijnt op {dag_nl(g.datum)}</h3>
        </li>""")
        over = ""
        if s.over:
            over = f"""<section class="serie-over" aria-labelledby="over-serie">
        <h2 id="over-serie">Over deze serie</h2>
        {markdown(s.over)}
      </section>"""
        a_ = avatar_img(s.avatar, "kop-fig")
        inhoud = f"""<section class="kopvlak serie-kop{' met-fig' if a_ else ''}" aria-labelledby="titel">
    <div class="kv-tekst">
      <a class="terug" href="/series/"><span aria-hidden="true">←</span> Series</a>
      <p class="meta"><span class="etiket">{esc(s.label)}</span></p>
      <h1 id="titel">{esc(s.titel)}</h1>
      <p class="lede">{esc(s.lede)}</p>
      {serie_feiten(s)}
      <div class="knoppen">
        {knoppen}
      </div>
    </div>
    {a_}
</section>
<div class="wrap lijst">
  <h2 class="sr">Alle delen</h2>
  <ol class="delen">
    {"".join(rijen)}
  </ol>
  {over}
</div>"""
        c_kop = c_voet = ""
        if s.cursus:
            # Een cursus (klus 402): dezelfde plek, een andere pagina. De gewone seriepagina hierboven vervalt.
            inhoud = cursus_pagina_inhoud(s)
            c_kop, c_voet = cursus_extra([s.slug])
        reeks = {"@type": "CreativeWorkSeries", "@id": f"{ADRES}{s.url}#serie", "name": s.titel, "url": ADRES + s.url,
                 "description": s.beschrijving, "inLanguage": "nl", "author": {"@id": f"{ADRES}/#frits"},
                 "isPartOf": {"@id": f"{ADRES}/#site"}, "startDate": s.delen[0].datum.isoformat(),
                 "hasPart": [{"@type": "Article", "headline": x.titel, "url": ADRES + x.url, "position": x.deel}
                             for x in s.delen]}
        if CATEGORIEEN.get(s.categorie):
            reeks["genre"] = CATEGORIEEN[s.categorie]["naam"]
        if s.cursus:
            reeks = cursus_schema(s)
        feed = f"{s.url}feed.xml"
        pagina(s.url, titel=s.seotitel, beschrijving=s.beschrijving, inhoud=inhoud, url=s.url, menu="series",
               schema=jsonld(reeks, PERSOON, WEBSITE,
                             kruimelpad(("AI-leerlab", "/"), ("Series", "/series/"), (s.titel, None))),
               extra_kop=f'<link rel="alternate" type="application/rss+xml" title="{esc(s.titel)}" href="{feed}">'
                         + (f"\n  {c_kop}" if c_kop else ""),
               extra_voet=c_voet)
        bouw_feed(s)
        EXTRA.append((s.url, max(x.bijgewerkt for x in s.delen)))

    # Het overzicht /series/
    alle = sorted(STAAT["series"].values(), key=lambda s: s.delen[-1].datum, reverse=True)
    # Een cursus staat hier als cursusrij, net als op de beginpagina (DESIGN.md, Cursusrij); de rest als kaart.
    cursussen = [s for s in alle if s.cursus]
    rijen = "\n".join(cursus_rij(s, kop=2) for s in cursussen)
    rijen = f'<div class="c-rijen">\n  {rijen}\n  </div>' if rijen else ""
    kaarten = "\n".join(f"""<li class="kaart">
  <p class="label">{icoon("serie")}{esc(s.label)}</p>
  <h2><a href="{s.url}">{esc(s.titel)}</a></h2>
  <p class="uitleg">{esc(s.lede)}</p>
  <p class="voor">{len(s.delen)} {"deel" if len(s.delen) == 1 else "delen"} · nieuwste {datum_kort(s.delen[-1].datum)}</p>
</li>""" for s in alle if not s.cursus)
    t = SITE.get("series", {})
    beschrijving = t.get("beschrijving", "")
    inhoud = f"""{paginakop("Series", t.get("lede", ""))}
<div class="lijst">
  {rijen}
  {f'<ul class="rooster">{chr(10)}{kaarten}{chr(10)}  </ul>' if kaarten else ""}
</div>{"".join(cursus_gegevens(s) for s in cursussen)}"""
    c_kop, c_voet = cursus_extra([s.slug for s in cursussen])
    schema = jsonld({"@type": "CollectionPage", "name": "Series", "url": f"{ADRES}/series/", "description": beschrijving,
                     "isPartOf": {"@id": f"{ADRES}/#site"},
                     "mainEntity": {"@type": "ItemList", "itemListElement": [
                         {"@type": "ListItem", "position": n + 1, "url": ADRES + s.url, "name": s.titel}
                         for n, s in enumerate(alle)]}},
                    WEBSITE, PERSOON, kruimelpad(("AI-leerlab", "/"), ("Series", None)))
    pagina("/series/", titel=t.get("seotitel", "Series"), beschrijving=beschrijving, inhoud=inhoud, url="/series/",
           menu="series", schema=schema, extra_kop=c_kop, extra_voet=c_voet)
    EXTRA.append(("/series/", max(s.delen[-1].bijgewerkt for s in alle)))


def rfc(d):
    """Datum als RFC 822 voor RSS (07:00 UTC, het tijdstip van de ochtendbouw)."""
    import email.utils
    return email.utils.format_datetime(datetime.datetime(d.year, d.month, d.day, 7, 0, tzinfo=datetime.timezone.utc))


FEED = "/feed.xml"   # de feed van de hele site; elke pagina verwijst ernaar in de kop en de voet


def bouw_site_feed(items):
    """RSS van de hele site: /feed.xml, alle gepubliceerde items (geen concepten, geen geplande), nieuwste bovenaan."""
    live = sorted([x for x in items if not x.concept], key=lambda x: (x.datum, x.titel), reverse=True)

    def regel(x):
        titel = f"Deel {x.deel}: {x.titel}" if x.is_deel else x.titel
        c = x.categorie_info
        cat = f"\n    <category>{esc(c['naam'])}</category>" if c else ""
        return f"""  <item>
    <title>{esc(titel)}</title>
    <link>{ADRES}{x.url}</link>
    <guid isPermaLink="true">{ADRES}{x.url}</guid>
    <pubDate>{rfc(x.datum)}</pubDate>
    <description>{esc(x.beschrijving)}</description>{cat}
  </item>"""

    laatste = max([x.bijgewerkt for x in live] or [datetime.date.today()])
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>{esc(SITE["naam"])}</title>
  <link>{ADRES}/</link>
  <atom:link href="{ADRES}{FEED}" rel="self" type="application/rss+xml"/>
  <description>{esc(SITE["home"]["beschrijving"])}</description>
  <language>nl</language>
  <lastBuildDate>{rfc(laatste)}</lastBuildDate>
{chr(10).join(regel(x) for x in live)}
</channel>
</rss>
"""
    with open(os.path.join(UIT, FEED.lstrip("/")), "w", encoding="utf-8") as f:
        f.write(xml)


def bouw_feed(s):
    """RSS per serie: /series/<naam>/feed.xml, nieuwste deel bovenaan."""
    items = "\n".join(f"""  <item>
    <title>Deel {x.deel}: {esc(x.titel)}</title>
    <link>{ADRES}{x.url}</link>
    <guid>{ADRES}{x.url}</guid>
    <pubDate>{rfc(x.datum)}</pubDate>
    <description>{esc(x.beschrijving)}</description>
  </item>""" for x in reversed(s.delen))
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>{esc(s.titel)} · {esc(SITE["naam"])}</title>
  <link>{ADRES}{s.url}</link>
  <atom:link href="{ADRES}{s.url}feed.xml" rel="self" type="application/rss+xml"/>
  <description>{esc(s.beschrijving)}</description>
  <language>nl</language>
  <lastBuildDate>{rfc(s.delen[-1].bijgewerkt)}</lastBuildDate>
{items}
</channel>
</rss>
"""
    with open(os.path.join(UIT, s.url.strip("/"), "feed.xml"), "w", encoding="utf-8") as f:
        f.write(xml)


ALS_BLOK = re.compile(r"<!-- als (\w+) -->\n?(.*?)<!-- /als -->\n?", re.S)


def alleen_als(tekst):
    """Stukken tussen <!-- als nieuwsbrief --> en <!-- /als --> komen alleen op de site als dat onderdeel aan staat
    (klus 1641: de privacyalinea over Brevo pas als er een Brevo-formulier is)."""
    aan = {"nieuwsbrief": lambda: bool(nieuwsbrief_formulier())}
    def kies(m):
        if m.group(1) not in aan:
            let_op(f"onbekend als-blok '{m.group(1)}' in een losse pagina; het stuk staat niet op de site")
            return ""
        return m.group(2) if aan[m.group(1)]() else ""
    return ALS_BLOK.sub(kies, tekst)


def bouw_losse_paginas(items):
    """Pagina's als over.md: Markdown met een kopje, in een eenvoudige opmaak."""
    for naam in sorted(os.listdir(INHOUD)):
        if not naam.endswith(".md"):
            continue
        meta, tekst = lees_bestand(os.path.join(INHOUD, naam))
        tekst = alleen_als(tekst)
        slug = meta.get("adres", os.path.splitext(naam)[0])
        url = f"/{slug}/"
        titel = meta.get("titel", slug)
        portret = ""
        if meta.get("portret", "").lower() == "ja":
            portret = '<img class="portret" src="/assets/img/frits-portret.webp" width="440" height="542" alt="Getekend portret van Frits Coers">'
        kop_avatar = f'<div class="kop-avatar">{avatar_img(meta["avatar"], "")}</div>' if meta.get("avatar") else ""
        # Fris licht (klus 1473): paginakop, de auteurs als witte kaarten, daarna de leeskolom. Het portret en
        # de figuur in de kop vervallen; het portret staat in de auteurskaart.
        auteurs = ""
        if portret:
            # Staat de korte tekst van een auteur al letterlijk in de pagina (Over: "Van Frits"), dan toont de
            # kaart de functie, zodat dezelfde tekst niet twee keer op de pagina staat (klus 1473).
            kaarten = "".join(auteursblok(None, wit=True, a=a, al_in_tekst=tekst) for a in AUTEURS.values())
            kop_wie = "Wie er schrijven" if len(AUTEURS) > 1 else "Wie er schrijft"
            auteurs = f'<section class="wie" aria-labelledby="wie-titel"><h2 id="wie-titel">{kop_wie}</h2><div class="auteurs">{kaarten}</div></section>'
        inhoud = f"""{paginakop(titel, meta.get("lede", ""))}
{auteurs}
<div class="wrap">
  <article class="artikel losse-pagina">
    {markdown(tekst)}
  </article>
</div>"""
        schema = ""
        if meta.get("schema") in ("ProfilePage", "AboutPage"):
            # De ProfilePage is sinds klus 1473 de auteurspagina; Over is een AboutPage over de site.
            schema = jsonld({"@type": "AboutPage", "url": ADRES + url, "about": {"@id": f"{ADRES}/#site"},
                             "isPartOf": {"@id": f"{ADRES}/#site"}}, PERSOON, WEBSITE)
        pagina(url, titel=meta.get("seotitel", titel), beschrijving=meta.get("beschrijving", ""), inhoud=inhoud,
               url=url, menu=meta.get("menu", ""), schema=schema)
        LOSSE.append((url, datetime.date.fromisoformat(meta.get("datum", str(datetime.date.today())))))


def bouw_404():
    """Onno in oeps, groter dan in een gewone kop en ook op mobiel zichtbaar: het vergrootglas valt, de pagina
    is zoek. Onze misser, niet die van de lezer (Bram en Frits, 03-10-2026)."""
    inhoud = f"""<section class="nf" aria-labelledby="titel">
  <div>
    <h1 id="titel">Deze pagina is zoek</h1>
    <p class="lede">Misschien is het adres veranderd, en dat ligt aan ons. Op de beginpagina vind je alles wat er in het lab staat.</p>
    <p class="rij"><a class="knop knop-primair" href="/">Naar de beginpagina</a><a class="stil" href="/leren/">Alle artikelen</a></p>
  </div>
  {avatar_img("onno-oeps", "nf-fig")}
</section>"""
    pagina("/404.html", titel="Pagina niet gevonden", beschrijving="Deze pagina bestaat niet (meer).", inhoud=inhoud,
           url="/404.html", noindex=True)


# ---------------------------------------------------------------- nieuws (/nieuws/, klus 1633)
# Het bestand komt uit de Productiviteit-app (Wouter, _nieuws_site.py): elke werkdag één keer, alleen deze velden.
# Bestaat het niet, dan geen pagina, geen menu-item en geen sitemapregel. Is het kapot, dan stopt de bouw:
# liever de vorige versie online dan een lege pagina. NIEUWS_JSON (omgeving) wijst naar een ander bestand,
# voor een proef met verzonnen berichten (proef/nieuws-voorbeeld.json).
NIEUWS_JSON = os.environ.get("NIEUWS_JSON") or os.path.join(INHOUD, "nieuws", "nieuws.json")
NIEUWS_JS = "/assets/nieuws.js"
NAARBOVEN_JS = "/assets/naarboven.js"   # knop Naar boven op de lange nieuwspagina's (wens Frits)
NIEUWS_VERSIE = 1
NIEUWS_OUD_WERKDAGEN = 4      # ouder dan zoveel werkdagen: rustige melding dat het nieuws even niet is bijgewerkt
NIEUWS_SCHEMA_MAX = 30        # zoveel berichten in de ItemList van schema.org; de pagina toont ze allemaal
NIEUWS_TREND_LAATSTE = 3      # zoveel berichten onder "De laatste berichten" bij een trend
TREND_KAART_MAX = 220         # tekens: past de tweede zin van de uitleg hier nog bij, dan staat hij ook op de kaart
NIEUWS = None                 # de gelezen en gecontroleerde data, of None


class NieuwsFout(Exception):
    pass


def _nieuws_tekst(x, veld, waar, leeg=False):
    v = x.get(veld)
    if not isinstance(v, str) or (not leeg and not v.strip()):
        raise NieuwsFout(f"{waar}: veld '{veld}' ontbreekt of is leeg")
    if "<" in v or ">" in v:
        raise NieuwsFout(f"{waar}: veld '{veld}' bevat < of >")
    return v.strip()


def _nieuws_getal(x, veld, waar, of_niets=False):
    v = x.get(veld)
    if v is None and of_niets:
        return None
    if not isinstance(v, int) or isinstance(v, bool) or v < 0:
        raise NieuwsFout(f"{waar}: veld '{veld}' is geen getal")
    return v


def lees_nieuws(pad=None):
    """Leest en controleert nieuws.json. None als het bestand er niet is; NieuwsFout als het kapot of
    onvolledig is. Alle tekst blijft platte tekst: esc() bij het schrijven, < en > worden geweigerd."""
    pad = pad or NIEUWS_JSON
    if not os.path.isfile(pad):
        return None
    try:
        with open(pad, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        raise NieuwsFout(f"kan het bestand niet lezen ({e})")
    if not isinstance(d, dict) or d.get("versie") != NIEUWS_VERSIE:
        raise NieuwsFout(f"versie is niet {NIEUWS_VERSIE}")
    try:
        gemaakt = datetime.datetime.fromisoformat(str(d.get("gemaakt_op", "")).replace("Z", "+00:00"))
    except ValueError:
        raise NieuwsFout("gemaakt_op is geen datum en tijd")
    ruw_b, ruw_t = d.get("berichten"), d.get("trends")
    if not isinstance(ruw_b, list) or not isinstance(ruw_t, list):
        raise NieuwsFout("berichten of trends is geen lijst")
    if not ruw_b:
        raise NieuwsFout("geen berichten (een lege pagina bouwen we niet)")
    trends, ids = [], set()
    for n, t in enumerate(ruw_t):
        if not isinstance(t, dict):
            raise NieuwsFout(f"trend {n + 1} is geen object")
        waar = f"trend {t.get('id', n + 1)}"
        tid = _nieuws_getal(t, "id", waar)
        if tid in ids:
            raise NieuwsFout(f"{waar}: dubbel id")
        ids.add(tid)
        trends.append({"id": tid, "vakgebied": _nieuws_tekst(t, "vakgebied", waar),
                       "titel": _nieuws_tekst(t, "titel", waar), "richting": _nieuws_tekst(t, "richting", waar),
                       "berichten": _nieuws_getal(t, "berichten", waar), "bronnen": _nieuws_getal(t, "bronnen", waar)})
    berichten, bids = [], set()
    for n, b in enumerate(ruw_b):
        if not isinstance(b, dict):
            raise NieuwsFout(f"bericht {n + 1} is geen object")
        waar = f"bericht {b.get('id', n + 1)}"
        bid = _nieuws_getal(b, "id", waar)
        if bid in bids:
            raise NieuwsFout(f"{waar}: dubbel id")
        bids.add(bid)
        try:
            dag = lees_datum(b.get("datum", ""))
        except ValueError:
            raise NieuwsFout(f"{waar}: datum is geen JJJJ-MM-DD")
        url = _nieuws_tekst(b, "url", waar)
        if not re.match(r"https?://[^\s\"'<>]+$", url):
            raise NieuwsFout(f"{waar}: url is geen webadres")
        trend = _nieuws_getal(b, "trend_id", waar, of_niets=True)
        if trend is not None and trend not in ids:
            raise NieuwsFout(f"{waar}: trend_id {trend} staat niet in trends")
        berichten.append({"id": bid, "datum": dag, "vakgebied": _nieuws_tekst(b, "vakgebied", waar),
                          "kop": _nieuws_tekst(b, "kop", waar),
                          "samenvatting": _nieuws_tekst(b, "samenvatting", waar, leeg=True),
                          "bron": _nieuws_tekst(b, "bron", waar), "url": url, "trend_id": trend})
    berichten.sort(key=lambda b: b["datum"], reverse=True)   # stabiel: binnen een dag de volgorde van de app
    return {"gemaakt": gemaakt, "berichten": berichten, "trends": trends,
            "trendpaginas": lees_trendpaginas(d.get("trendpaginas"), ids)}


TREND_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*$")
TREND_WEKEN = 12              # staafjes in "Hoe vaak het terugkomt": de laatste twaalf weken, oudste eerst
TREND_UITLEG_MAX = 4          # alinea's in de uitleg


def lees_trendpaginas(ruw, actief_ids):
    """Trendpagina's (klus 1633, mockup trendpagina van Bram, velden van Wouter in de bouwnotitie). Optioneel: zonder
    'trendpaginas' (of leeg) geen pagina's en blijft /nieuws/ zoals het was. Een stille trend (actief: false) houdt
    zijn pagina met een rustige melding. Kapot of onvolledig: NieuwsFout, net als de rest van het bestand.
    'berichten', 'bronnen', 'per_week' en 'bronnenlijst' gaan over de laatste twaalf weken (zelfde telling als de
    kaart op /nieuws/); 'gekoppeld' zijn alle berichten van de trend, ook ouder."""
    if not ruw:
        return []
    if not isinstance(ruw, list):
        raise NieuwsFout("trendpaginas is geen lijst")
    uit, ids, slugs = [], set(), set()
    for n, t in enumerate(ruw):
        if not isinstance(t, dict):
            raise NieuwsFout(f"trendpagina {n + 1} is geen object")
        waar = f"trendpagina {t.get('id', n + 1)}"
        tid = _nieuws_getal(t, "id", waar)
        slug = _nieuws_tekst(t, "slug", waar)
        if tid in ids or slug in slugs:
            raise NieuwsFout(f"{waar}: dubbel id of dubbele slug")
        if not TREND_SLUG.match(slug):
            raise NieuwsFout(f"{waar}: slug '{slug}' mag alleen kleine letters, cijfers en streepjes hebben")
        ids.add(tid)
        slugs.add(slug)
        if not isinstance(t.get("actief"), bool):
            raise NieuwsFout(f"{waar}: actief is geen true of false")
        if t["actief"] != (tid in actief_ids):
            let_op(f"{waar}: actief is {t['actief']}, maar de trend staat {'niet ' if tid not in actief_ids else ''}"
                   "in trends; de pagina volgt trends")
        alineas = t.get("uitleg") or []
        if not isinstance(alineas, list) or len(alineas) > TREND_UITLEG_MAX:
            raise NieuwsFout(f"{waar}: uitleg is geen lijst van hooguit {TREND_UITLEG_MAX} alinea's")
        uitleg = [_nieuws_tekst({"a": a}, "a", f"{waar}, uitleg") for a in alineas]
        u_dag = t.get("uitleg_datum")
        if uitleg or u_dag:
            try:
                u_dag = lees_datum(u_dag or "")
            except (ValueError, TypeError):
                raise NieuwsFout(f"{waar}: uitleg_datum is geen JJJJ-MM-DD")
        if not uitleg:
            u_dag = None
        weken = t.get("per_week")
        if not isinstance(weken, list) or len(weken) != TREND_WEKEN or not all(isinstance(w, dict) for w in weken):
            raise NieuwsFout(f"{waar}: per_week is geen lijst van {TREND_WEKEN} weken")
        per_week = []
        for w in weken:
            try:
                van = lees_datum(w.get("van", ""))
            except (ValueError, TypeError):
                raise NieuwsFout(f"{waar}: per_week, van is geen JJJJ-MM-DD")
            per_week.append({"van": van, "berichten": _nieuws_getal(w, "berichten", f"{waar}, per_week")})
        ruw_bl = t.get("bronnenlijst")
        if not isinstance(ruw_bl, list) or not all(isinstance(x, dict) for x in ruw_bl):
            raise NieuwsFout(f"{waar}: bronnenlijst is geen lijst")
        bronnenlijst = [_nieuws_tekst(x, "naam", f"{waar}, bronnenlijst") for x in ruw_bl]
        ruw_b = t.get("gekoppeld")
        if not isinstance(ruw_b, list):
            raise NieuwsFout(f"{waar}: gekoppeld is geen lijst")
        berichten, bids = [], set()
        for m, b in enumerate(ruw_b):
            if not isinstance(b, dict):
                raise NieuwsFout(f"{waar}, bericht {m + 1} is geen object")
            bw = f"{waar}, bericht {b.get('id', m + 1)}"
            bid = _nieuws_getal(b, "id", bw)
            if bid in bids:
                raise NieuwsFout(f"{bw}: dubbel id")
            bids.add(bid)
            try:
                dag = lees_datum(b.get("datum", ""))
            except (ValueError, TypeError):
                raise NieuwsFout(f"{bw}: datum is geen JJJJ-MM-DD")
            url = _nieuws_tekst(b, "url", bw)
            if not re.match(r"https?://[^\s\"'<>]+$", url):
                raise NieuwsFout(f"{bw}: url is geen webadres")
            berichten.append({"id": bid, "datum": dag, "kop": _nieuws_tekst(b, "kop", bw),
                              "samenvatting": _nieuws_tekst(b, "samenvatting", bw, leeg=True),
                              "bron": _nieuws_tekst(b, "bron", bw), "url": url})
        if not berichten:
            let_op(f"{waar}: geen gekoppelde berichten, dus geen pagina")
            continue
        berichten.sort(key=lambda b: b["datum"], reverse=True)
        uit.append({"id": tid, "slug": slug, "titel": _nieuws_tekst(t, "titel", waar),
                    "vakgebied": _nieuws_tekst(t, "vakgebied", waar), "richting": _nieuws_tekst(t, "richting", waar),
                    "uitleg": uitleg, "uitleg_datum": u_dag, "per_week": per_week, "berichten": berichten,
                    "n_berichten": _nieuws_getal(t, "berichten", waar), "n_bronnen": _nieuws_getal(t, "bronnen", waar),
                    "bronnenlijst": bronnenlijst, "actief": tid in actief_ids})
    zonder = actief_ids - {t["id"] for t in uit}
    if uit and zonder:
        let_op(f"trends zonder trendpagina: {sorted(zonder)}; die blijven op /nieuws/ zonder link")
    return uit


def naar_boven_script():
    return f'<script src="{NAARBOVEN_JS}?v={VERSIE}" defer></script>'


def nieuws_url():
    """/nieuws/ als de pagina live staat, /test/nieuws/ zolang site.json "status": "concept" zegt, None zonder data."""
    if not NIEUWS:
        return None
    concept = SITE.get("nieuws", {}).get("status", "live").lower() == "concept"
    return "/test/nieuws/" if concept else "/nieuws/"


def nieuws_live():
    return nieuws_url() == "/nieuws/"


# ---------------------------------------------------------------- nieuwsbrief (klus 1641, mockup van Bram)
NIEUWSBRIEF_JS = "/assets/nieuwsbrief.js"
NIEUWSBRIEF_BEDANKT = "/nieuws/aangemeld/"
# Het adres van het Brevo-formulier (Brevo, Formulieren, Delen, HTML-code: de action van het formulier).
BREVO_FORMULIER = re.compile(r"^https://[a-z0-9-]+\.sibforms\.com/serve/[A-Za-z0-9+/=_-]+$")
NB_BRIEF = ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect x="3" y="5" width="18" height="14" rx="3"/>'
            '<path d="M4 7l8 6 8-6"/></svg>')


def nieuwsbrief_formulier():
    """Het Brevo-adres uit site.json ("nieuwsbrief": {"formulier": "https://….sibforms.com/serve/…"}), of None.
    Leeg of geen nieuwspagina: geen aanmeldblok en geen bedankpagina. Zo gaat het blok van de site door het adres
    leeg te maken (terugdraaien, bouwnotitie). Een adres dat niet van Brevo is, komt er niet in."""
    adres = (SITE.get("nieuwsbrief") or {}).get("formulier", "").strip()
    if not adres or not nieuws_live():
        return None
    if not BREVO_FORMULIER.match(adres):
        let_op("site.json nieuwsbrief.formulier is geen Brevo-formulieradres; het aanmeldblok staat niet op de site")
        return None
    return adres


def aanmeldblok():
    """Het aanmeldblok (Bram, klus 1641): een gewoon formulier dat rechtstreeks naar Brevo post, met dubbele
    bevestiging bij Brevo. Zonder JavaScript leidt Brevo terug naar /nieuws/aangemeld/#mail; met JavaScript
    (nieuwsbrief.js) blijft de lezer op de pagina en ziet hij de standen bezig, fout en Check je mail. Het adres
    gaat van de browser naar Brevo, langs geen server van ons. Het lokveld hoort bij Brevo: mensen laten het leeg."""
    adres = nieuwsbrief_formulier()
    if not adres:
        return ""
    return f"""<section class="nb" aria-labelledby="nb-kop" data-staat="leeg">
  <div class="nb-binnen">
    <div>
      <h2 id="nb-kop">Elke vrijdag het nieuws in je mail</h2>
      <p class="nb-tekst">Om 7 uur negen berichten over AI, logistiek en operations, met een korte inleiding over de trend van de week.</p>
    </div>
    <form class="nb-form" action="{esc(adres)}" method="post" data-nieuwsbrief>
      <label class="nb-label" for="nb-mail">Je e-mailadres</label>
      <div class="nb-rij">
        <input id="nb-mail" type="email" name="EMAIL" autocomplete="email" inputmode="email" spellcheck="false" autocapitalize="off" required aria-describedby="nb-fout nb-klein">
        <button class="knop knop-primair" type="submit">Aanmelden</button>
      </div>
      <div class="nb-lok" aria-hidden="true"><label>Laat dit veld leeg <input type="text" name="email_address_check" value="" tabindex="-1" autocomplete="off"></label></div>
      <input type="hidden" name="locale" value="nl">
      <input type="hidden" name="html_type" value="simple">
      <p class="nb-fout" id="nb-fout"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="9.5"/><path d="M12 7.5v5.5M12 16.5v.01"/></svg><span>Dit is nog geen volledig e-mailadres. Kijk of er een @ en een punt in staan.</span></p>
      <p class="nb-klein" id="nb-klein">Je krijgt eerst een mail om je aanmelding te bevestigen. Afmelden kan onderaan elke nieuwsbrief. <a href="/over/#colofon">Privacy</a></p>
    </form>
  </div>
  <div class="nb-klaar" tabindex="-1" role="status">
    <span class="nb-teken" aria-hidden="true">{NB_BRIEF}</span>
    <div>
      <p class="nb-klaar-kop">Check je mail</p>
      <p>Er is een mail onderweg naar <b data-adres></b>. Klik op de knop in die mail, dan ben je aangemeld.</p>
      <p class="nb-klein">Niets binnen na een paar minuten? Kijk bij je ongewenste mail, of <a href="#nb-mail" data-opnieuw>vul je adres opnieuw in</a>.</p>
    </div>
  </div>
</section>"""


def aanmeldblok_opvouw():
    """Variant A bovenaan /nieuws (Bram, advies, Frits: het blok was te groot): één regel die het blok uitklapt.
    details/summary, dus zonder JavaScript te openen. Openen en sluiten bewegen via nieuwsbrief.js met een gemeten
    hoogte (.nbk-in), omdat Safari interpolate-size niet kent (Kurt, ronde 1)."""
    blok = aanmeldblok()
    if not blok:
        return ""
    return f"""
<details class="nbk">
<summary>{NB_BRIEF}<span>Elke vrijdag in je mail</span><svg class="nbk-pijl" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M6 9l6 6 6-6"/></svg></summary>
<div class="nbk-in">
{blok}
</div>
</details>"""


def nieuwsbrief_script():
    return f'<script src="{NIEUWSBRIEF_JS}?v={VERSIE}" defer></script>' if nieuwsbrief_formulier() else ""


def bouw_nieuwsbrief_bedankt():
    """/nieuws/aangemeld/ (Bram, klus 1641), noindex en niet in de sitemap. Twee standen zonder JavaScript:
    Brevo leidt na het formulier naar #mail (nog bevestigen) en na de klik in de bevestigingsmail naar de pagina
    zelf (aangemeld). De stand #mail wordt met :target getoond."""
    if not nieuwsbrief_formulier():
        return
    inhoud = f"""<section class="nf nf-nb" aria-label="Aanmelding nieuwsbrief">
  <div class="nf-mail" id="mail">
    <h1>Nog één stap: <mark>check je mail</mark></h1>
    <p class="lede">Er is een mail onderweg. Klik op de knop in die mail, dan ben je aangemeld. Niets binnen na een paar minuten? Kijk bij je ongewenste mail.</p>
    <p class="rij"><a class="knop knop-primair" href="/nieuws/">Naar het nieuws</a><a class="stil" href="/leren/">Alle artikelen</a></p>
  </div>
  <div class="nf-klaar">
    <h1>Je bent <mark>aangemeld</mark></h1>
    <p class="lede">Vanaf vrijdag krijg je om 7 uur het nieuws van de week in je mail: negen berichten en een korte inleiding over de trend van de week. Afmelden kan onderaan elke mail.</p>
    <p class="rij"><a class="knop knop-primair" href="/nieuws/">Naar het nieuws</a><a class="stil" href="/leren/">Alle artikelen</a></p>
  </div>
  {avatar_img("noortje-overdragen", "nf-fig")}
</section>"""
    pagina(NIEUWSBRIEF_BEDANKT, titel="Aanmelding nieuwsbrief",
           beschrijving="Je aanmelding voor de nieuwsbrief van AI-leerlab.", inhoud=inhoud,
           url=NIEUWSBRIEF_BEDANKT, menu="nieuws", noindex=True)


def werkdagen_sinds(d, vandaag=None):
    """Werkdagen na d tot en met vandaag (zaterdag en zondag tellen niet)."""
    vandaag = vandaag or datetime.date.today()
    n, x = 0, d
    while x < vandaag:
        x += datetime.timedelta(days=1)
        n += x.weekday() < 5
    return n


def nieuws_vakken(berichten, trends):
    """Vakgebieden in de volgorde van site.json; een onbekend vakgebied uit de app komt er achteraan bij."""
    vast = list(SITE.get("nieuws", {}).get("vakgebieden", []))
    for x in berichten + trends:
        if x["vakgebied"] not in vast:
            vast.append(x["vakgebied"])
    return [(v, slugify(v)) for v in vast]


PIJL_UIT = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M7 17 17 7M9 7h8v8"/></svg>'
PIJL_OPEN = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m6 9 6 6 6-6"/></svg>'
PIJL_IN = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M5 12h14M13 6l6 6-6 6"/></svg>'


def trend_url(tid):
    """Adres van de eigen pagina van een trend, of None als die er niet is (dan blijft het anker op /nieuws/)."""
    t = next((x for x in (NIEUWS or {}).get("trendpaginas", []) if x["id"] == tid), None)
    return f"{nieuws_url()}trends/{t['slug']}/" if t else None


def nieuws_bericht(b, trends):
    t = trends.get(b["trend_id"])
    trend = (f'\n      <a class="nw-trend" href="{trend_url(t["id"]) or "#trend-" + str(t["id"])}">'
             f'<span>Hoort bij de trend {esc(t["titel"])}</span></a>' if t else "")
    sam = f'\n      <p class="nw-sam">{esc(b["samenvatting"])}</p>' if b["samenvatting"] else ""
    return f"""    <li class="nw-item" data-vak="{slugify(b["vakgebied"])}">
      <p class="nw-meta"><b>{esc(b["vakgebied"])}</b> · {esc(b["bron"])}</p>
      <a class="nw-kop" href="{esc(b["url"])}" rel="noopener"><span>{esc(b["kop"])}</span>{PIJL_UIT}</a>{sam}{trend}
    </li>"""


def nieuws_dagen(berichten, trends):
    uit, dag = [], None
    for b in berichten:
        if b["datum"] != dag:
            if dag is not None:
                uit.append("  </ul>\n</div>")
            dag = b["datum"]
            kop = dag_nl(dag)
            uit.append(f'<div class="nw-dag" data-dag>\n  <h3><time datetime="{dag.isoformat()}">'
                       f'{esc(kop[0].upper() + kop[1:])}</time></h3>\n  <ul class="nw-lijst">')
        uit.append(nieuws_bericht(b, trends))
    if dag is not None:
        uit.append("  </ul>\n</div>")
    return "\n".join(uit)


# Afkortingen waarna een punt geen zinseinde is, ook als er een hoofdletter of cijfer volgt ("o.a. Amazon", "ca. 30").
ZIN_AFKORTING = re.compile(r"(?:^|[\s(\"'“‘])(?:(?:[^\W\d_]\.)+|(?:bijv|bv|ca|circa|nr|nrs|art|dr|drs|ir|ing|mr|mw|dhr|prof|st|vs|"
                           r"incl|excl|resp|max|min|mln|mld|jan|feb|mrt|apr|jun|jul|aug|sep|sept|okt|nov|dec)\.)$", re.I)


def zinnen(tekst):
    """Splitst lopende tekst in hele zinnen. Een einde is . ! of ? (plus sluitteken), een spatie en dan een hoofdletter,
    cijfer of aanhalingsteken; een punt in een getal (3.500) of na een afkorting telt niet. Bij twijfel niet
    splitsen: liever een zin te lang dan een halve zin."""
    uit, begin = [], 0
    for m in re.finditer(r"[.!?…]+[\"'”’)]*\s+(?=[\"'“‘(]*(?:[^\W\d_]|\d))", tekst):
        volgend = re.sub(r"^[\"'“‘(]+", "", tekst[m.end():])[:1]
        if volgend.islower() or ZIN_AFKORTING.search(tekst[begin:m.end()].rstrip()):
            continue
        uit.append(tekst[begin:m.end()].strip())
        begin = m.end()
    return uit + [tekst[begin:].strip()] if tekst[begin:].strip() else uit


def trend_kort(tid):
    """Waar de trend over gaat, voor de kaart op /nieuws/: de eerste zin van de uitleg op de trendpagina, en de tweede
    erbij als die in dezelfde alinea staat en het samen kort blijft. Zo lopen kaart en pagina elke vrijdag gelijk.
    Zonder uitleg leeg: dan staat er alleen het vakgebied en de titel op de kaart (klus 1792)."""
    t = next((x for x in NIEUWS["trendpaginas"] if x["id"] == tid), None)
    if not t or not t["uitleg"]:
        return ""
    eerste, *rest = zinnen(t["uitleg"][0])
    return f"{eerste} {rest[0]}" if rest and len(eerste) + 1 + len(rest[0]) <= TREND_KAART_MAX else eerste


def nieuws_trend(t, berichten):
    """Een trendkaart op /nieuws/. Heeft de trend een eigen pagina, dan is de titel de link (pijl naar rechts: je
    blijft op de site) en vervalt "De laatste berichten"; die staan allemaal op de trendpagina (mockup Bram)."""
    eigen = trend_url(t["id"])
    leden = [] if eigen else [b for b in berichten if b["trend_id"] == t["id"]][:NIEUWS_TREND_LAATSTE]
    titel = f'<a href="{eigen}">{titel_pijl(t["titel"])}</a>' if eigen else esc(t["titel"])
    laatste = ""
    if leden:
        regels = "".join(f'<li>{esc(b["kop"])} <span>· {esc(b["bron"])}</span></li>' for b in leden)
        laatste = f"""
      <details>
        <summary>De laatste berichten {PIJL_OPEN}</summary>
        <ul>{regels}</ul>
      </details>"""
    kort = trend_kort(t["id"])
    over = f"\n      <p>{esc(kort)}</p>" if kort else ""
    return f"""    <li class="tr" id="trend-{t["id"]}" data-vak="{slugify(t["vakgebied"])}">
      <span class="etiket">{esc(t["vakgebied"])}</span>
      <h3>{titel}</h3>{over}{laatste}
    </li>"""


def bouw_nieuws():
    """De pagina /nieuws/ (klus 1633, mockup van Bram). Twee kolommen: links het laatste nieuws per dag, rechts
    de trends op een lichtgroen vlak; onder 960px onder elkaar. Alle inhoud staat als gewone HTML in de pagina;
    het filter (nieuws.js) verbergt alleen. Zonder JavaScript geen knoppen en is alles zichtbaar."""
    url = nieuws_url()
    if not url:
        return
    c = SITE["nieuws"]
    berichten, trends = NIEUWS["berichten"], NIEUWS["trends"]
    per_trend = {t["id"]: t for t in trends}
    gemaakt = NIEUWS["gemaakt"].date()
    vakken = nieuws_vakken(berichten, trends)
    tel = {v: sum(b["vakgebied"] == v for b in berichten) for v, _ in vakken}
    knoppen = [f'<button class="fp" type="button" aria-pressed="true" data-vak="">Alles <small>{len(berichten)}</small></button>']
    knoppen += [f'<button class="fp" type="button" aria-pressed="false" data-vak="{s}">{esc(v)} <small>{tel[v]}</small></button>'
                for v, s in vakken if tel[v]]
    naar_trends = '\n    <a class="naar-trends" href="#trends">Naar de trends</a>' if trends else ""

    # De laatste dagen open; de rest van de twee weken achter "Eerder nieuws" (staat ook gewoon in de HTML).
    dagen = sorted({b["datum"] for b in berichten}, reverse=True)
    recent = set(dagen[:max(1, int(c.get("recent_dagen", 3)))])
    nu_b = [b for b in berichten if b["datum"] in recent]
    eerder_b = [b for b in berichten if b["datum"] not in recent]
    eerder = ""
    if eerder_b:
        eerder = f"""
    <details class="nw-eerder">
      <summary class="knop knop-secundair">Eerder nieuws <small>{len(eerder_b)}</small> {PIJL_OPEN}</summary>
{nieuws_dagen(eerder_b, per_trend)}
    </details>"""

    stand = f'Bijgewerkt op <time datetime="{gemaakt.isoformat()}">{esc(dag_nl(gemaakt))}</time>'
    oud = ""
    if werkdagen_sinds(gemaakt) > NIEUWS_OUD_WERKDAGEN:
        oud = (f'\n  <p class="nw-oud" role="note">Het nieuws is sinds {esc(dag_nl(gemaakt))} niet bijgewerkt. '
               "De berichten hieronder zijn van toen; nieuwere berichten volgen zodra het overzicht weer loopt.</p>")

    if trends:
        trend_inhoud = f"""<ul class="tr-lijst">
{chr(10).join(nieuws_trend(t, berichten) for t in trends)}
      </ul>
      <p class="tr-geen" hidden>In dit vakgebied staat nu geen trend.</p>"""
    else:
        trend_inhoud = ('<p class="tr-leeg">Er staat nu nog geen trend. Zodra over een onderwerp genoeg berichten '
                        "uit verschillende bronnen zijn verschenen, vatten we hier samen waar het heen gaat.</p>")
    # Onderaan het vlak één link naar alle trends, zodat een trend die even stil is vindbaar blijft.
    if NIEUWS["trendpaginas"]:
        trend_inhoud += f'\n      <a class="tr-alle" href="{url}trends/">Alle trends, ook eerdere</a>'

    # Bronnen per vakgebied: wat er de afgelopen twee weken echt in het overzicht stond, het vaakst genoemd eerst.
    bronnen = []
    for v, _ in vakken:
        teller = {}
        for b in berichten:
            if b["vakgebied"] == v:
                teller[b["bron"]] = teller.get(b["bron"], 0) + 1
        if teller:
            namen = sorted(teller, key=lambda x: (-teller[x], x.lower()))
            bronnen.append(f"<dt>{esc(v)}</dt><dd>{esc(', '.join(namen))}</dd>")
    n_bronnen = len({b["bron"] for b in berichten})

    kop = f'{esc(c["kop"])} <mark>{esc(c["kop_mark"])}</mark>' if c.get("kop_mark") else esc(c["kop"])
    inhoud = f"""<section class="lijst-kop nw-kop-vlak" aria-labelledby="titel">
  <h1 id="titel">{kop}</h1>
  <p class="lede">{esc(c["lede"])}</p>
  <p class="nw-stand">{stand}</p>{oud}{aanmeldblok_opvouw()}
</section>

<div class="nw-wrap" data-nieuws>
  <div class="nw-filter">
    <div class="nw-knoppen" role="group" aria-label="Kies een vakgebied" hidden>
      {chr(10).join("      " + k if i else k for i, k in enumerate(knoppen))}
    </div>{naar_trends}
  </div>

  <div class="nw-raster">
    <section aria-labelledby="nieuws-kop">
      <h2 id="nieuws-kop">Laatste nieuws</h2>
      <p class="nw-sub">Elk bericht in een paar zinnen, met een link naar het origineel.</p>
{nieuws_dagen(nu_b, per_trend)}
      <p class="nw-leeg" hidden>Geen recent nieuws in dit vakgebied. Hieronder staat het nieuws van eerder.</p>{eerder}
    </section>

    <section class="tr-vlak" id="trends" aria-labelledby="trends-kop">
      <h2 id="trends-kop">Waar het heen gaat</h2>
      <p class="nw-sub">De trends achter het nieuws, elke vrijdag opnieuw samengevat.</p>
      {trend_inhoud}
      <p class="tr-noot">{esc(c["trend_noot"])}</p>
    </section>
  </div>
</div>

<section class="nw-over" aria-labelledby="over-kop">
  <h2 id="over-kop">Hoe dit overzicht ontstaat</h2>
  <p>Elke werkdag verzamelen we berichten uit vakbronnen, van Nieuwsblad Transport tot Quality Digest en de NOS. Een AI-model kiest de berichten die passen bij AI, logistiek en operations, en vat ze samen in een paar zinnen. Elk bericht linkt naar het origineel: lees daar verder voordat je het ergens gebruikt.</p>
  <details>
    <summary>De {n_bronnen} bronnen van de afgelopen twee weken {PIJL_OPEN}</summary>
    <dl>{"".join(bronnen)}</dl>
  </details>
  <p class="ai-noot">Transparantie GenAI: de berichten op deze pagina worden automatisch met AI geselecteerd, samengevat en aan trends gekoppeld, en zonder controle vooraf geplaatst. De uitleg bij een trend schrijft AI elke vrijdag uit die berichten. Frits Coers kiest de onderwerpen en de bronnen. Human-AI Agency Label: <a href="{LABELS_URL}">AI Truster</a>.</p>
</section>"""

    beschrijving = c["beschrijving"]
    lijst = {"@type": "ItemList", "itemListOrder": "https://schema.org/ItemListOrderDescending",
             "numberOfItems": min(len(berichten), NIEUWS_SCHEMA_MAX),
             "itemListElement": [{"@type": "ListItem", "position": n + 1, "url": b["url"], "name": b["kop"]}
                                 for n, b in enumerate(berichten[:NIEUWS_SCHEMA_MAX])]}
    schema = jsonld({"@type": "CollectionPage", "@id": f"{ADRES}{url}#pagina", "name": f'{c["kop"]} {c.get("kop_mark", "")}'.strip(),
                     "url": ADRES + url, "description": beschrijving, "inLanguage": "nl",
                     "dateModified": gemaakt.isoformat(), "isPartOf": {"@id": f"{ADRES}/#site"},
                     "audience": {"@type": "EducationalAudience", "educationalRole": ["student", "teacher"]},
                     "mainEntity": lijst},
                    WEBSITE, PERSOON, kruimelpad(("AI-leerlab", "/"), ("Nieuws", None)))
    pagina(url, titel=c["seotitel"], beschrijving=beschrijving, inhoud=inhoud, url=url, menu="nieuws",
           deel=deelbeeld("nieuws"), schema=schema, noindex=not nieuws_live(),
           extra_voet="\n  ".join(x for x in (f'<script src="{NIEUWS_JS}?v={VERSIE}" defer></script>',
                                              naar_boven_script(), nieuwsbrief_script()) if x))
    if nieuws_live():
        EXTRA.append(("/nieuws/", gemaakt))
    bouw_trendpaginas()


# ---------------------------------------------------------------- trendpagina's (/nieuws/trends/, klus 1633)
TREND_ANDERE_MAX = 8          # zoveel andere trends in de zijkolom; de rest staat op /nieuws/trends/
TREND_RECENT_DAGEN = 28       # "De laatste vier weken" open, de rest achter "Eerdere berichten"
TREND_BRONNEN_NAMEN = 5       # zoveel bronnamen voluit, daarna "en zes andere"
GETAL_WOORD = ("nul", "één", "twee", "drie", "vier", "vijf", "zes", "zeven", "acht", "negen", "tien", "elf", "twaalf")
ICOON_AI = ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 3v3M12 18v3M3 12h3M18 12h3M6 6l2 2'
            'M16 16l2 2M6 18l2-2M16 8l2-2"/><circle cx="12" cy="12" r="3"/></svg>')


def getal_woord(n):
    return GETAL_WOORD[n] if 0 <= n < len(GETAL_WOORD) else str(n)


def lijst_nl(delen):
    return delen[0] if len(delen) == 1 else ", ".join(delen[:-1]) + " en " + delen[-1]


def in_zin(titel):
    """'Toezicht op AI' midden in een zin: 'toezicht op AI'. Een afkorting vooraan ('AI op de werkvloer') blijft."""
    return titel if len(titel) > 1 and titel[1].isupper() else titel[:1].lower() + titel[1:]


def telling(nb, nr):
    return f'{nb} {"bericht" if nb == 1 else "berichten"} uit {nr} {"bron" if nr == 1 else "bronnen"}'


def trend_item(b):
    sam = f'\n        <p class="nw-sam">{esc(b["samenvatting"])}</p>' if b["samenvatting"] else ""
    return f"""      <li class="nw-item">
        <p class="nw-meta"><time datetime="{b["datum"].isoformat()}">{esc(datum_nl(b["datum"]))}</time> · {esc(b["bron"])}</p>
        <a class="nw-kop" href="{esc(b["url"])}" rel="noopener"><span>{esc(b["kop"])}</span>{PIJL_UIT}</a>{sam}
      </li>"""


def week_van(d):
    return f"week van {d.day} {MAANDEN[d.month - 1]}"


def trend_weken(per_week):
    """Twaalf staafjes, oudste eerst; de laatste eindigt op het weekmoment (vrijdag 00.00), dus is niet de lopende week.
    Daarom heet ook het laatste staafje naar zijn begindag. Voor schermlezers staat de telling erbij."""
    hoogste = max(w["berichten"] for w in per_week) or 1
    staven = []
    for i, w in enumerate(per_week):
        n = w["berichten"]
        wanneer = week_van(w["van"])
        nul = ' class="nul"' if not n else ""
        staven.append(f'<li style="--h:{n / hoogste:.3f}"{nul}>'
                      f'<span class="sr">{wanneer}: {n}</span></li>')
    return (f'<ol class="tp-weken" aria-label="Berichten per week">{"".join(staven)}</ol>\n'
            f'        <p class="tp-as" aria-hidden="true"><span>{esc(week_van(per_week[0]["van"]))}</span><span>{esc(week_van(per_week[-1]["van"]))}</span></p>')


def titel_pijl(titel):
    """Titel als link met pijl naar rechts; het laatste woord en de pijl breken niet los van elkaar af."""
    rest, _, laatste = titel.rpartition(" ")
    voor = f"<span>{esc(rest)} </span>" if rest else ""
    return f'{voor}<span class="tp-nw"><span>{esc(laatste)}</span>{PIJL_IN}</span>'


def trend_rij(t, extra=""):
    """De hele witte rij is de link (klikvlak minstens 44px, focusring om de rij); het vakgebied staat erin."""
    return (f'<li><a href="{trend_url(t["id"])}">{titel_pijl(t["titel"])}'
            f'<small>{esc(t["vakgebied"])}{extra}</small></a></li>')


def trend_actief_volgorde():
    """Actieve trendpagina's in de volgorde van het trendvlak op /nieuws/."""
    per_id = {t["id"]: t for t in NIEUWS["trendpaginas"]}
    return [per_id[t["id"]] for t in NIEUWS["trends"] if t["id"] in per_id]


def trend_stil_volgorde():
    stil = [t for t in NIEUWS["trendpaginas"] if not t["actief"]]
    return sorted(stil, key=lambda t: t["berichten"][0]["datum"], reverse=True)


def trend_bijgewerkt(t):
    return t["uitleg_datum"] or t["berichten"][0]["datum"]


def bouw_trendpagina(t, basis, gemaakt):
    url = f"{basis}trends/{t['slug']}/"
    berichten = t["berichten"]
    bronnen = t["bronnenlijst"]
    tel = (f'{telling(t["n_berichten"], t["n_bronnen"])} in de laatste {getal_woord(TREND_WEKEN)} weken'
           if t["n_berichten"] else f"geen berichten in de laatste {getal_woord(TREND_WEKEN)} weken")
    dag = trend_bijgewerkt(t)
    dag_t = f'<time datetime="{dag.isoformat()}">{esc(dag_nl(dag))}</time>'
    if t["uitleg_datum"]:
        stand = f'{"Uitleg bijgewerkt op" if t["actief"] else "Uitleg van"} {dag_t} · {tel}'
    else:
        stand = f"Laatste bericht van {dag_t} · {tel}"
    melding = ""
    if not t["actief"]:
        wat = "De uitleg en de berichten hieronder zijn" if t["uitleg_datum"] else "De berichten hieronder zijn"
        melding = (f'\n  <p class="nw-oud" role="note">Deze trend staat deze week niet tussen de trends op de nieuwspagina. '
                   f'{wat} van {esc(dag_nl(dag))}. Komt het onderwerp terug, dan gaat deze pagina gewoon verder.</p>')

    # De uitleg: door AI geschreven op vrijdag. Is die er (nog) niet, dan de zin bij de trend, die uit een telling komt.
    if t["uitleg"]:
        alineas = "\n".join(f"        <p>{esc(a)}</p>" for a in t["uitleg"])
        wie = "AI schrijft deze uitleg elke vrijdag opnieuw uit de berichten hieronder. Lees de bronnen voordat je iets overneemt."
        rekenzin = f'\n        <p>{esc(t["richting"])}</p>'
    else:
        alineas = f'        <p>{esc(t["richting"])}</p>'
        wie = ("Deze zin komt uit een telling van de berichten hieronder, zonder AI. Een uitleg volgt op vrijdag. "
               "Lees de bronnen voordat je iets overneemt.")
        rekenzin = ""

    grens = gemaakt - datetime.timedelta(days=TREND_RECENT_DAGEN)
    recent = [b for b in berichten if b["datum"] > grens]
    ouder = [b for b in berichten if b["datum"] <= grens]
    if recent:
        lijst = f"""        <div class="nw-dag">
          <h3>De laatste vier weken · {len(recent)}</h3>
          <ul class="nw-lijst">
{chr(10).join(trend_item(b) for b in recent)}
          </ul>
        </div>"""
        if ouder:
            lijst += f"""
        <details class="nw-eerder">
          <summary class="knop knop-secundair">Eerdere berichten <small>{len(ouder)}</small> {PIJL_OPEN}</summary>
          <div class="nw-dag">
            <ul class="nw-lijst">
{chr(10).join(trend_item(b) for b in ouder)}
            </ul>
          </div>
        </details>"""
    else:
        lijst = f"""        <div class="nw-dag">
          <h3>Eerder · {len(ouder)}</h3>
          <ul class="nw-lijst">
{chr(10).join(trend_item(b) for b in ouder)}
          </ul>
        </div>"""

    if not bronnen:
        bron_tekst = ""
    elif len(bronnen) <= TREND_BRONNEN_NAMEN + 1:
        bron_tekst = lijst_nl(bronnen)
    else:
        rest = len(bronnen) - TREND_BRONNEN_NAMEN
        bron_tekst = f'{", ".join(bronnen[:TREND_BRONNEN_NAMEN])} en {getal_woord(rest)} andere'

    bron_blok = (f'        <h3>{t["n_bronnen"]} {"bron" if t["n_bronnen"] == 1 else "bronnen"}</h3>\n'
                 f'        <p class="tp-bronnen">{esc(bron_tekst)}</p>') if bron_tekst else ""
    andere = [x for x in trend_actief_volgorde() if x["id"] != t["id"]][:TREND_ANDERE_MAX]
    andere_rijen = "".join(trend_rij(x) for x in andere)
    andere_lijst = f"\n        <ul>{andere_rijen}</ul>" if andere else ""

    inhoud = f"""<section class="lijst-kop nw-kop-vlak tp-kop" aria-labelledby="titel">
  {kruimel_html(("Nieuws", basis), ("Trends", f"{basis}trends/"))}
  <span class="etiket">{esc(t["vakgebied"])}</span>
  <h1 id="titel">{esc(t["titel"])}</h1>
  <p class="nw-stand">{stand}</p>{melding}
</section>

<div class="nw-wrap">
  <div class="nw-raster tp-raster">
    <div class="tp-links">
      <section class="tp-uitleg" aria-labelledby="uitleg-kop">
        <h2 id="uitleg-kop">Wat er speelt</h2>
{alineas}
        <p class="tp-wie">{ICOON_AI}<span>{wie}</span></p>
      </section>

      <section class="tp-bewijs" aria-labelledby="bewijs-kop">
        <h2 id="bewijs-kop">De berichten</h2>
        <p class="nw-sub">Alles wat ons nieuwsoverzicht over deze trend vond, nieuwste eerst. Elk bericht linkt naar het origineel.</p>
{lijst}
      </section>
    </div>

    <div class="tp-zij">
      <section class="tr-vlak tp-cijfers" aria-labelledby="cijfers-kop">
        <h2 id="cijfers-kop">Hoe vaak het terugkomt</h2>
        <p class="nw-sub">Berichten per week, de laatste {getal_woord(TREND_WEKEN)} weken.</p>
        {trend_weken(t["per_week"])}{rekenzin}
{bron_blok}
      </section>

      <section class="tp-andere" aria-labelledby="andere-kop">
        <h2 id="andere-kop">{"Andere trends" if andere else "Trends"}</h2>{andere_lijst}
        <a class="tp-alle" href="{basis}trends/">Alle trends, ook eerdere</a>
      </section>
    </div>
  </div>
</div>

<section class="nw-over" aria-labelledby="over-kop">
  <h2 id="over-kop">Hoe deze pagina ontstaat</h2>
  <p>Elke werkdag kiest een AI-model uit vakbronnen de berichten over AI, logistiek en operations en koppelt ze aan een trend. Elke vrijdag schrijft AI de uitleg bovenaan opnieuw, alleen uit de berichten op deze pagina. De lijst met berichten groeit mee; er verdwijnt niets.</p>
  <p class="ai-noot">Transparantie GenAI: de berichten worden automatisch met AI geselecteerd, samengevat en aan deze trend gekoppeld, en de uitleg wordt elke vrijdag met AI geschreven uit die berichten. Beide verschijnen zonder controle vooraf. De zin onder "Hoe vaak het terugkomt" komt uit een telling, zonder AI. Frits Coers kiest de onderwerpen en de bronnen. Human-AI Agency Label: <a href="{LABELS_URL}">AI Truster</a>.</p>
</section>"""

    titel = f'{t["titel"]}: wat er speelt en wat het betekent'
    beschrijving = (f'Wat is er aan de hand met {in_zin(t["titel"])}, waarom speelt het nu en wat betekent het voor jou? '
                    "Korte uitleg met alle berichten en bronnen, elke vrijdag bijgewerkt.")
    lijst_schema = {"@type": "ItemList", "itemListOrder": "https://schema.org/ItemListOrderDescending",
                    "numberOfItems": min(len(berichten), NIEUWS_SCHEMA_MAX),
                    "itemListElement": [{"@type": "ListItem", "position": n + 1, "url": b["url"], "name": b["kop"]}
                                        for n, b in enumerate(berichten[:NIEUWS_SCHEMA_MAX])]}
    schema = jsonld({"@type": "CollectionPage", "@id": f"{ADRES}{url}#pagina", "name": t["titel"], "headline": titel,
                     "url": ADRES + url, "description": beschrijving, "inLanguage": "nl",
                     "dateModified": dag.isoformat(), "isPartOf": {"@id": f"{ADRES}/#site"},
                     "about": {"@type": "Thing", "name": t["titel"]},
                     "audience": {"@type": "EducationalAudience", "educationalRole": ["student", "teacher"]},
                     "mainEntity": lijst_schema},
                    WEBSITE, PERSOON,
                    kruimelpad(("AI-leerlab", "/"), ("Nieuws", basis), ("Trends", f"{basis}trends/"), (t["titel"], None)))
    pagina(url, titel=titel, hoofd_titel=f"{titel} | {SITE['naam']}", beschrijving=beschrijving, inhoud=inhoud,
           url=url, menu="nieuws", deel=deelbeeld("nieuws"), schema=schema, noindex=not nieuws_live(),
           extra_voet=naar_boven_script())
    if nieuws_live():
        EXTRA.append((url, dag))


def bouw_trend_index(basis, gemaakt):
    """/nieuws/trends/: kale index met de trends van deze week en de eerdere (mockup Bram, ronde 2)."""
    url = f"{basis}trends/"
    actief, stil = trend_actief_volgorde(), trend_stil_volgorde()

    def rij(t):
        return trend_rij(t, f' · {telling(t["n_berichten"], t["n_bronnen"])} in twaalf weken')
    blokken = []
    if actief:
        blokken.append(f"""  <section class="tp-andere" aria-labelledby="deze-week">
    <h2 id="deze-week">Deze week</h2>
    <ul>{"".join(rij(t) for t in actief)}</ul>
  </section>""")
    if stil:
        blokken.append(f"""  <section class="tp-andere" aria-labelledby="eerder">
    <h2 id="eerder">Eerder</h2>
    <p class="nw-sub">Trends die deze week niet op de nieuwspagina staan. Hun pagina blijft, met de laatste uitleg.</p>
    <ul>{"".join(rij(t) for t in stil)}</ul>
  </section>""")
    inhoud = f"""<section class="lijst-kop nw-kop-vlak tp-kop" aria-labelledby="titel">
  {kruimel_html(("Nieuws", basis))}
  <h1 id="titel">Trends</h1>
  <p class="lede">De onderwerpen die steeds terugkomen in ons nieuwsoverzicht over AI, logistiek en operations. Per trend een korte uitleg, alle berichten en de bronnen.</p>
</section>

<div class="tp-index">
{chr(10).join(blokken)}
</div>"""
    alle = actief + stil
    bijgewerkt = max([trend_bijgewerkt(t) for t in alle] + [gemaakt])
    titel = "Trends in AI, logistiek en operations"
    beschrijving = ("Alle trends uit het nieuwsoverzicht van AI-leerlab: per onderwerp een korte uitleg, de berichten "
                    "en de bronnen. Elke vrijdag bijgewerkt.")
    schema = jsonld({"@type": "CollectionPage", "@id": f"{ADRES}{url}#pagina", "name": titel, "url": ADRES + url,
                     "description": beschrijving, "inLanguage": "nl", "dateModified": bijgewerkt.isoformat(),
                     "isPartOf": {"@id": f"{ADRES}/#site"},
                     "mainEntity": {"@type": "ItemList", "numberOfItems": len(alle), "itemListElement": [
                         {"@type": "ListItem", "position": n + 1, "url": ADRES + trend_url(t["id"]), "name": t["titel"]}
                         for n, t in enumerate(alle)]}},
                    WEBSITE, PERSOON, kruimelpad(("AI-leerlab", "/"), ("Nieuws", basis), ("Trends", None)))
    pagina(url, titel=titel, beschrijving=beschrijving, inhoud=inhoud, url=url, menu="nieuws",
           deel=deelbeeld("nieuws"), schema=schema, noindex=not nieuws_live(),
           extra_voet=naar_boven_script())
    if nieuws_live():
        EXTRA.append((url, bijgewerkt))


def bouw_trendpaginas():
    basis = nieuws_url()
    if not basis or not NIEUWS["trendpaginas"]:
        return
    gemaakt = NIEUWS["gemaakt"].date()
    for t in NIEUWS["trendpaginas"]:
        bouw_trendpagina(t, basis, gemaakt)
    bouw_trend_index(basis, gemaakt)


# ---------------------------------------------------------------- vacatures (/vacatures/, klus 1634)
# Het bestand komt uit de Productiviteit-app (Wouter): elke werkdag één keer, alleen titel, werkgever, plaats, sector,
# soort, link en de datum uit de bron. Bestaat het niet, dan geen pagina, geen menu-item en geen sitemapregel. Is het
# kapot, dan stopt de bouw vóórdat public/ wordt leeggemaakt (de app zet de export dan terug). VACATURES_JSON
# (omgeving) wijst naar een ander bestand, voor een proef met verzonnen vacatures (proef/vacatures-voorbeeld.json).
VACATURES_JSON = os.environ.get("VACATURES_JSON") or os.path.join(INHOUD, "vacatures", "vacatures.json")
VACATURES_JS = "/assets/vacatures.js"
VACATURES_VERSIE = 1
VACATURES_OUD_WERKDAGEN = 3    # ouder dan zoveel werkdagen: melding boven de lijst (bouwnotitie, Als het misgaat)
VACATURES_WEG_WERKDAGEN = 10   # ouder dan zoveel werkdagen: de lijst gaat weg (vacatures.js rekent dit in de browser)
VACATURES_SCHEMA_MAX = 30      # zoveel vacatures in de ItemList van schema.org; de pagina toont ze allemaal
VACATURE_SOORTEN = {"stage": ("Stage", "stage", "stages"), "afstuderen": ("Afstuderen", "afstudeeropdracht", "afstudeeropdrachten"),
                    "werk": ("Werk", "baan", "banen")}
VACATURE_ID = re.compile(r"v-[0-9a-f]{10}$")
VACATURES = None               # de gelezen en gecontroleerde data, of None


class VacatureFout(Exception):
    pass


def _vac_tekst(x, veld, waar, of_niets=False):
    v = x.get(veld)
    if of_niets and (v is None or (isinstance(v, str) and not v.strip())):
        return None
    if not isinstance(v, str) or not v.strip():
        raise VacatureFout(f"{waar}: veld '{veld}' ontbreekt of is leeg")
    if "<" in v or ">" in v:
        raise VacatureFout(f"{waar}: veld '{veld}' bevat < of >")
    return " ".join(v.split())


def _vac_datum(x, veld, waar):
    """JJJJ-MM-DD, of een volledige ISO-tijd (JobPosting datePosted): dan telt de dag. Leeg of null: None."""
    v = x.get(veld)
    if v is None or v == "":
        return None
    try:
        return lees_datum(str(v)[:10])
    except ValueError:
        raise VacatureFout(f"{waar}: {veld} is geen JJJJ-MM-DD")


def lees_vacatures(pad=None):
    """Leest en controleert vacatures.json (formaat: bouwnotitie vacatures, § Export). None als het bestand er niet is;
    VacatureFout als het kapot of onvolledig is. Een lege lijst is geen fout: dan staat er een lege staat op de pagina
    (de app publiceert nul vacatures niet, zie de helft-regel). Tekst blijft platte tekst: esc() bij het schrijven."""
    pad = pad or VACATURES_JSON
    if not os.path.isfile(pad):
        return None
    try:
        with open(pad, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        raise VacatureFout(f"kan het bestand niet lezen ({e})")
    if not isinstance(d, dict) or d.get("versie") != VACATURES_VERSIE:
        raise VacatureFout(f"versie is niet {VACATURES_VERSIE}")
    try:
        gemaakt = datetime.datetime.fromisoformat(str(d.get("gemaakt_op", "")).replace("Z", "+00:00"))
    except ValueError:
        raise VacatureFout("gemaakt_op is geen datum en tijd")
    if gemaakt.tzinfo is None:
        raise VacatureFout("gemaakt_op heeft geen tijdzone")
    ruw = d.get("vacatures")
    if not isinstance(ruw, list):
        raise VacatureFout("vacatures is geen lijst")
    if not ruw:
        let_op("vacatures.json heeft geen vacatures; /vacatures/ toont een lege staat")
    sectoren = [s.lower() for s in SITE.get("vacatures", {}).get("sectoren", [])]
    uit, ids = [], set()
    for n, v in enumerate(ruw):
        if not isinstance(v, dict):
            raise VacatureFout(f"vacature {n + 1} is geen object")
        vid = v.get("id")
        waar = f"vacature {vid or n + 1}"
        if not isinstance(vid, str) or not VACATURE_ID.match(vid):
            raise VacatureFout(f"{waar}: id is niet v- plus tien tekens")
        if vid in ids:
            raise VacatureFout(f"{waar}: dubbel id")
        ids.add(vid)
        link = _vac_tekst(v, "link", waar)
        if not re.match(r"https?://[^\s\"'<>]+$", link):
            raise VacatureFout(f"{waar}: link begint niet met http:// of https://")
        soort = v.get("soort")
        if soort is not None and soort not in VACATURE_SOORTEN:
            let_op(f"{waar}: onbekende soort '{soort}', op de pagina als 'Soort niet vermeld'")
            soort = None
        sector = _vac_tekst(v, "sector", waar, of_niets=True)
        sector = sector.lower() if sector else None
        if sector not in sectoren:
            let_op(f"{waar}: sector '{sector or 'leeg'}' staat niet in site.json (vacatures.sectoren); komt onder Overig")
            sector = None
        uit.append({"id": vid, "titel": _vac_tekst(v, "titel", waar), "werkgever": _vac_tekst(v, "werkgever", waar),
                    "plaats": _vac_tekst(v, "plaats", waar, of_niets=True), "sector": sector, "soort": soort,
                    "link": link, "geplaatst": _vac_datum(v, "geplaatst", waar),
                    "eerst_gezien": _vac_datum(v, "eerst_gezien", waar)})
    # Eerst de vacatures met een datum uit de bron, nieuwste bovenaan; daarna die zonder datum, op de dag dat ze voor
    # het eerst gezien zijn (niet getoond), nieuwste eerst (klus 1776). Stabiel: bij gelijke datum de volgorde van de export.
    uit.sort(key=lambda x: (x["geplaatst"] is not None, x["geplaatst"] or x["eerst_gezien"] or datetime.date.min), reverse=True)
    # Optioneel: copyrightregels die een werkgever als voorwaarde stelt (klus 1776), zoals "© 2026 Abbott".
    vermeldingen = d.get("vermeldingen", [])
    if not isinstance(vermeldingen, list) or not all(isinstance(t, str) and t.strip() for t in vermeldingen):
        raise VacatureFout("vermeldingen is geen lijst met tekst")
    return {"gemaakt": gemaakt, "vacatures": uit, "vermeldingen": vermeldingen}


def vacatures_url():
    """/vacatures/ als de pagina live staat, /test/vacatures/ zolang site.json "status": "concept" zegt (of de
    status ontbreekt), None zonder data."""
    if VACATURES is None:
        return None
    live = SITE.get("vacatures", {}).get("status", "concept").lower() == "live"
    return "/vacatures/" if live else "/test/vacatures/"


def vacatures_live():
    return vacatures_url() == "/vacatures/"


def sector_label(s):
    return s[:1].upper() + s[1:]


def vacature_rij(v):
    titel = titel_pijl_uit(v["titel"])
    soort = (f'<b>{VACATURE_SOORTEN[v["soort"]][0]}</b>' if v["soort"]
             else '<i class="onbekend">Soort niet vermeld</i>')
    plaats = esc(v["plaats"]) if v["plaats"] else '<span class="geen">Plaats niet vermeld</span>'
    d = v["geplaatst"]
    datum = f'<time datetime="{d.isoformat()}">{esc(datum_dag(d))}</time>' if d else ""
    return f"""    <li class="vc-item" data-soort="{v["soort"] or ""}" data-sector="{slugify(v["sector"]) if v["sector"] else "overig"}" data-plaats="{esc((v["plaats"] or "").lower())}">
      <div class="vc-links"><p class="vc-meta">{soort} · {esc(v["werkgever"])}</p>
      <a class="nw-kop" href="{esc(v["link"])}" rel="noopener">{titel}</a></div>
      <div class="vc-plaats">{plaats}</div>
      <div class="vc-datum">{datum}</div>
    </li>"""


def titel_pijl_uit(titel):
    """Titel met de pijl naar buiten; het laatste woord en de pijl breken niet los van elkaar af (mockup Bram)."""
    rest, _, laatste = titel.rpartition(" ")
    voor = f"<span>{esc(rest)} </span>" if rest else ""
    return f'{voor}<span class="slot"><span>{esc(laatste)}</span>{PIJL_UIT}</span>'


def vacature_knoppen(groep, label, keuzes, totaal):
    knoppen = [f'<button class="fp" type="button" aria-pressed="true" data-waarde="">Alles <small>{totaal}</small></button>']
    knoppen += [f'<button class="fp" type="button" aria-pressed="false" data-waarde="{w}">{esc(t)} <small>{n}</small></button>'
                for w, t, n in keuzes if n]
    return f"""    <div class="vc-rij">
      <span class="fl" id="l-{groep}">{label}</span>
      <div class="vc-chips" role="group" aria-labelledby="l-{groep}" data-groep="{groep}">
        {(chr(10) + "        ").join(knoppen)}
      </div>
    </div>"""


def bouw_vacatures():
    """De pagina /vacatures/ (klus 1634, mockup Vacaturepagina.html van Bram, bouwnotitie van Wouter). Alle vacatures
    staan als gewone HTML in de pagina; vacatures.js filtert alleen (soort, sector, plaats) en rekent uit hoe oud
    de lijst is. Zonder JavaScript geen filter en blijft de lijst staan, met de datum erboven."""
    url = vacatures_url()
    if not url:
        return
    c = SITE["vacatures"]
    lijst = VACATURES["vacatures"]
    gemaakt = VACATURES["gemaakt"]
    dag = gemaakt.date()
    n = len(lijst)

    soorten = [(s, VACATURE_SOORTEN[s][0], sum(v["soort"] == s for v in lijst)) for s in VACATURE_SOORTEN]
    sectoren = [(slugify(s), sector_label(s), sum(v["sector"] == s.lower() for v in lijst))
                for s in c.get("sectoren", [])]
    sectoren.append(("overig", "Overig", sum(v["sector"] is None for v in lijst)))
    plaatsen = sorted({v["plaats"] for v in lijst if v["plaats"]}, key=str.lower)
    opties = "".join(f'<option value="{esc(p)}">' for p in plaatsen)

    stand = f'Bijgewerkt op <time datetime="{dag.isoformat()}">{esc(dag_nl(dag))}</time>'
    # Beide meldingen staan in de HTML; vacatures.js toont ze naar de leeftijd van de lijst. Is de lijst bij het
    # bouwen al te oud, dan staat de eerste melding ook zonder JavaScript open.
    oud_nu = werkdagen_sinds(dag) > VACATURES_OUD_WERKDAGEN
    meldingen = (f'\n  <p class="nw-oud vc-oud" role="note"{"" if oud_nu else " hidden"}>De vacatures zijn sinds '
                 f'{esc(dag_nl(dag))} niet bijgewerkt. Kijk bij de werkgever of een vacature nog open staat.</p>'
                 '\n  <p class="nw-oud vc-weg" role="note" hidden>De vacatures zijn tijdelijk niet beschikbaar. '
                 "Zodra het overzicht weer is bijgewerkt, staan ze hier weer.</p>")

    if n:
        wat = "vacature" if n == 1 else "vacatures"
        telling = f'{n} {wat}{", het nieuwste eerst" if n > 1 else ""}'
        lijst_html = f"""    <div class="vc-stand">
      <p class="telling" aria-live="polite">{telling}</p>
      <button class="vc-wisalles" type="button" hidden>Wis alle filters</button>
      <p class="vc-noot" hidden></p>
    </div>
    <div class="vc-kolommen" aria-hidden="true"><span>Vacature</span><span>Plaats</span><span>Geplaatst</span></div>
    <ul class="vc-lijst">
{chr(10).join(vacature_rij(v) for v in lijst)}
    </ul>
    <div class="leeg-staat vc-leeg" hidden>
      <p><b>Geen vacatures die hierbij passen.</b></p>
      <p class="vc-leeg-tekst"></p>
      <button class="knop knop-secundair vc-wisalles-groot" type="button">Wis alle filters</button>
    </div>"""
        filter_html = f"""  <form class="vc-filter" role="search" aria-label="Vacatures filteren" hidden>
{vacature_knoppen("soort", "Soort", soorten, n)}
{vacature_knoppen("sector", "Sector", sectoren, n)}
    <div class="vc-rij">
      <label class="fl" for="plaats">Plaats</label>
      <div class="vc-veld">
        <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 21s-7-6.1-7-11.5a7 7 0 0 1 14 0C19 14.9 12 21 12 21Z"/><circle cx="12" cy="9.5" r="2.5"/></svg>
        <input id="plaats" type="search" placeholder="Bijvoorbeeld Zwolle" autocomplete="off" list="plaatsen" enterkeyhint="search">
        <button class="vc-wis" type="button" aria-label="Plaats wissen" hidden><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M6 6l12 12M18 6 6 18"/></svg></button>
        <datalist id="plaatsen">{opties}</datalist>
      </div>
    </div>
  </form>
"""
    else:
        lijst_html = """    <div class="leeg-staat vc-leeg">
      <p><b>Er staan nu geen vacatures.</b></p>
      <p>Er komen elke werkdag vacatures bij. Kijk later nog eens.</p>
    </div>"""
        filter_html = ""

    onbekend = ""
    if any(v["soort"] is None for v in lijst):
        onbekend = ("\n  <p>Noemt de werkgever niet of het om een stage, een afstudeeropdracht of een baan gaat, dan staat er "
                    "<i>soort niet vermeld</i>. Zo'n vacature zie je onder Alles.</p>")

    vermelding = ""
    if n and VACATURES["vermeldingen"]:
        vermelding = f'\n  <p>Voor overgenomen titels geldt: {esc(", ".join(VACATURES["vermeldingen"]))}.</p>'

    kop = f'{esc(c["kop"])} <mark>{esc(c["kop_mark"])}</mark>' if c.get("kop_mark") else esc(c["kop"])
    inhoud = f"""<section class="lijst-kop nw-kop-vlak" aria-labelledby="titel">
  <h1 id="titel">{kop}</h1>
  <p class="lede">{esc(c["lede"])}</p>
  <p class="nw-stand">{stand}</p>{meldingen}
</section>

<div class="nw-wrap" data-vacatures data-gemaakt="{dag.isoformat()}" data-oud="{VACATURES_OUD_WERKDAGEN}" data-weg="{VACATURES_WEG_WERKDAGEN}">
{filter_html}
  <section class="vc-sectie" aria-labelledby="lijst-kop">
    <h2 id="lijst-kop" class="sr">Vacatures</h2>
{lijst_html}
  </section>
</div>

<section class="nw-over" aria-labelledby="over-kop">
  <h2 id="over-kop">Hoe dit overzicht ontstaat</h2>
  <p>Elke werkdag lezen we de vacaturepagina's van werkgevers in techniek en logistiek. We nemen alleen stages, afstudeeropdrachten en werk op hbo-niveau over, passend bij Technische Bedrijfskunde of Logistics Engineering, met de titel, de plaats en een link. De vacature zelf staat bij de werkgever: lees daar wat er gevraagd wordt en solliciteer daar.</p>{onbekend}{vermelding}
  <p class="ai-noot">Transparantie GenAI: de vacatures worden elke werkdag automatisch verzameld. Een vaste regel deelt ze in op de titel (stage, afstuderen of werk, en of het hbo-niveau is), aan de hand van een woordenlijst van het team. Er beoordeelt geen AI-model per vacature. De regel en deze pagina zijn samen met GenAI gemaakt; Frits Coers kiest de werkgevers en de woorden. Human-AI Agency Label: <a href="{LABELS_URL}">Co-Creator</a>.</p>
</section>"""

    beschrijving = c["beschrijving"]
    leden = {"@type": "ItemList", "itemListOrder": "https://schema.org/ItemListOrderDescending",
             "numberOfItems": min(n, VACATURES_SCHEMA_MAX),
             "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": v["link"],
                                  "name": f'{v["titel"]}, {v["werkgever"]}'}
                                 for i, v in enumerate(lijst[:VACATURES_SCHEMA_MAX])]}
    schema = jsonld({"@type": "CollectionPage", "@id": f"{ADRES}{url}#pagina",
                     "name": f'{c["kop"]} {c.get("kop_mark", "")}'.strip(), "url": ADRES + url,
                     "description": beschrijving, "inLanguage": "nl", "dateModified": dag.isoformat(),
                     "isPartOf": {"@id": f"{ADRES}/#site"},
                     "audience": {"@type": "EducationalAudience", "educationalRole": "student"},
                     "mainEntity": leden},
                    WEBSITE, PERSOON, kruimelpad(("AI-leerlab", "/"), ("Vacatures", None)))
    pagina(url, titel=c["seotitel"], beschrijving=beschrijving, inhoud=inhoud, url=url, menu="vacatures",
           deel=deelbeeld("vacatures"), schema=schema, noindex=not vacatures_live(),
           extra_voet=f'<script src="{VACATURES_JS}?v={VERSIE}" defer></script>\n  {naar_boven_script()}')
    if vacatures_live():
        EXTRA.append(("/vacatures/", dag))


def bouw_sitemap(items):
    regels = []
    live = [x for x in items if not x.concept]
    laatste = max([x.bijgewerkt for x in live] or [datetime.date.today()])
    # EXTRA: categorie-, serie- en onderwerppagina's, alleen de pagina's die er echt zijn.
    lijst = [("/", laatste), ("/leren/", laatste)] + EXTRA + LOSSE + [(x.url, x.bijgewerkt) for x in live]
    for url, d in lijst:
        regels.append(f"  <url><loc>{ADRES}{url}</loc><lastmod>{d.isoformat()}</lastmod></url>")
    with open(os.path.join(UIT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(regels) + "\n</urlset>\n")
    with open(os.path.join(UIT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\n\n"
                "# Pagina's onder /test/ staan op noindex. Ze blijven toegankelijk, zodat zoekmachines die noindex kunnen lezen.\n\n"
                f"Sitemap: {ADRES}/sitemap.xml\n"
                # Taaloefenen maakt zijn eigen sitemap uit de database (thema's en grammatica); leeg zolang
                # TO_INDEXEREN in lib/kern.php false is (klus 952).
                + (f"Sitemap: {ADRES}/apps/taaloefenen/sitemap.xml\n"
                   if os.path.isfile(os.path.join(APPS, "taaloefenen", "sitemap.php")) else ""))


# ---------------------------------------------------------------- apps (/apps/<naam>/)
APPS = os.path.join(INHOUD, "apps")
APP_TEKST = (".html", ".php", ".css", ".js", ".xml")


def lees_apps():
    """Elke map in inhoud/apps/ met een app.json is een app. app.json: titel, kaarttekst, zichtbaar (true/false),
    artikel (optioneel, bv. /leren/<naam>/), lesapp (true: noindex, niet in de sitemap, geen Analytics)."""
    apps = []
    if not os.path.isdir(APPS):
        return apps
    for naam in sorted(os.listdir(APPS)):
        pad = os.path.join(APPS, naam, "app.json")
        if not os.path.isfile(pad):
            continue
        with open(pad, encoding="utf-8") as f:
            meta = json.load(f)
        if naam != slugify(naam):
            let_op(f"apps/{naam}: gebruik kleine letters en streepjes in de mapnaam")
        meta["naam"] = naam
        meta["url"] = f"/apps/{naam}/"
        if meta.get("zichtbaar") and meta.get("lesapp"):
            let_op(f"apps/{naam}: een les-app staat op zichtbaar; hij komt op /apps/, maar blijft zelf op noindex")
        apps.append(meta)
    return apps


def kopieer_apps(apps):
    """Kopieert elke app naar public/apps/<naam>/. In tekstbestanden wordt {{versie}} het versienummer van de
    bouw, zodat een nieuwe css of js meteen geladen wordt (die blijven anders een jaar in de browser)."""
    for app in apps:
        bron = os.path.join(APPS, app["naam"])
        doel = os.path.join(UIT, "apps", app["naam"])
        shutil.copytree(bron, doel, ignore=shutil.ignore_patterns("app.json", ".DS_Store", "*.local.*"))
        for wortel, _, bestanden in os.walk(doel):
            for b in bestanden:
                if b.endswith(APP_TEKST):
                    p = os.path.join(wortel, b)
                    with open(p, encoding="utf-8") as f:
                        t = f.read()
                    if "{{versie}}" in t:
                        with open(p, "w", encoding="utf-8") as f:
                            f.write(t.replace("{{versie}}", VERSIE))
        if app.get("artikel") and not os.path.exists(os.path.join(UIT, app["artikel"].strip("/"), "index.html")):
            let_op(f"apps/{app['naam']}: het artikel {app['artikel']} bestaat (nog) niet")


def bouw_apps(apps):
    """/apps/ met een kaart per zichtbare app. Zonder zichtbare app bestaat de pagina wel, maar op noindex,
    niet in de sitemap en niet in het menu."""
    t = SITE.get("apps", {})
    zichtbaar = [a for a in apps if a.get("zichtbaar")]
    kaarten = []
    for a in zichtbaar:
        links = [f'<a href="{esc(a["url"])}">Open de app{icoon("pijl")}</a>']
        if a.get("artikel"):
            links.append(f'<a href="{esc(a["artikel"])}">Lees het artikel</a>')
        kaarten.append(f"""<li class="app-kaart">
      <h2>{esc(a["titel"])}</h2>
      <p>{esc(a.get("kaarttekst", ""))}</p>
      <p class="app-links">{"".join(links)}</p>
    </li>""")
    lijst = (f'<ul class="app-kaarten">\n    ' + "\n    ".join(kaarten) + "\n  </ul>") if kaarten else \
        f'<div class="leeg-staat"><p>{esc(t.get("leeg", "Hier komen kleine apps die je in je les of studie gebruikt."))}</p></div>'
    # Fris licht (klus 1473): de GenAI-vermelding staat alleen onder een artikel, niet op Apps (DESIGN.md,
    # GenAI-vermelding). Elke app heeft zijn eigen verklaring; site.json apps.transparantie blijft als bron staan.
    gemaakt = ""
    if False and t.get("transparantie"):
        gemaakt = transparantie_html(types.SimpleNamespace(transparantie=t["transparantie"], url="/apps/",
                                                           pad="site.json (apps)"))
        gemaakt = gemaakt.replace("Geschreven met hulp van AI", "Gebouwd met hulp van AI")
    inhoud = f"""{paginakop("Apps", t.get("lede", ""))}
<div class="lijst">
  {lijst}
  {gemaakt}
</div>"""
    schema = jsonld({"@type": "CollectionPage", "name": "Apps", "url": f"{ADRES}/apps/",
                     "description": t.get("beschrijving", ""), "isPartOf": {"@id": f"{ADRES}/#site"},
                     "mainEntity": {"@type": "ItemList", "itemListElement": [
                         {"@type": "ListItem", "position": n + 1, "item": {
                             "@type": "WebApplication", "name": a["titel"], "url": ADRES + a["url"],
                             "description": a.get("kaarttekst", ""), "applicationCategory": "EducationalApplication",
                             "operatingSystem": "Alle (in de browser)", "inLanguage": "nl",
                             "author": {"@id": f"{ADRES}/#frits"}}}
                         for n, a in enumerate(zichtbaar)]}},
                    WEBSITE, PERSOON, kruimelpad(("AI-leerlab", "/"), ("Apps", None)))
    pagina("/apps/", titel=t.get("seotitel", "Apps"), beschrijving=t.get("beschrijving", ""), inhoud=inhoud,
           url="/apps/", menu="apps", schema=schema, noindex=not zichtbaar)
    if zichtbaar:
        EXTRA.append(("/apps/", datetime.date.today()))


# ---------------------------------------------------------------- bouwen
LOSSE = []
EXTRA = []
VERSIE = datetime.datetime.now().strftime("%Y%m%d%H%M")


def bouw():
    # Eerst het nieuws lezen: is dat bestand kapot, dan stopt de bouw vóórdat public/ wordt leeggemaakt.
    global NIEUWS
    try:
        NIEUWS = lees_nieuws()
    except NieuwsFout as e:
        sys.exit(f"Fout in {os.path.relpath(NIEUWS_JSON, HIER)}: {e}. De bouw is gestopt; public/ is niet aangeraakt.")
    global VACATURES
    try:
        VACATURES = lees_vacatures()
    except VacatureFout as e:
        sys.exit(f"Fout in {os.path.relpath(VACATURES_JSON, HIER)}: {e}. De bouw is gestopt; public/ is niet aangeraakt.")
    # De coverbeelden van de vorige bouw bewaren: wat niet veranderde, gaat ongewijzigd mee (maak_coverbeelden).
    tijdelijk = tempfile.mkdtemp(prefix="covers-")
    oud = os.path.join(tijdelijk, "c")
    if os.path.isdir(os.path.join(UIT, COVER_MAP)):
        shutil.copytree(os.path.join(UIT, COVER_MAP), oud)
    if os.path.isdir(UIT):
        shutil.rmtree(UIT)
    shutil.copytree(STATISCH, UIT)
    items = lees_items()
    # Ook geplande artikelen, zodat de ochtendbouw (zonder Pillow) hun beelden al vindt op de dag dat ze uitkomen.
    maak_coverbeelden(items + GEPLAND + lees_serie_covers(), oud if os.path.isdir(oud) else None)
    shutil.rmtree(tijdelijk, ignore_errors=True)
    urls = [x.url for x in items]
    if len(urls) != len(set(urls)):
        let_op("twee items hebben hetzelfde adres")
    for item in items + GEPLAND:
        controleer_kopje(item)
    # Wat zichtbaar is: series met een gepubliceerd deel, categorieën met artikelen, onderwerpen vanaf de drempel.
    STAAT["series"] = lees_series(items)
    live = leren_items(items)
    STAAT["categorieen"] = {c: [x for x in live if x.categorie == c] for c in CATEGORIEEN
                            if any(x.categorie == c for x in live)}
    STAAT["tools"] = [x for x in live if x.map == "tools"]
    apps = lees_apps()
    STAAT["apps"] = [a for a in apps if a.get("zichtbaar")]
    kopieer_apps(apps)
    STAAT["onderwerpen"] = {t: [x for x in live if t in x.tags] for t in ONDERWERPEN
                            if sum(t in x.tags for x in live) >= ONDERWERP_DREMPEL}
    for item in items:
        (bouw_artikel if item.vorm == "md" else bouw_html_item)(item, items)
    bouw_home(items)
    bouw_tools(items)
    bouw_apps(apps)
    bouw_leren(items)
    bouw_categorieen(items)
    bouw_auteurs(items)
    bouw_series()
    bouw_onderwerpen()
    bouw_losse_paginas(items)
    bouw_nieuws()
    bouw_vacatures()
    bouw_nieuwsbrief_bedankt()
    bouw_404()
    bouw_sitemap(items)
    bouw_site_feed(items)
    # Controle: interne links die nergens heen gaan.
    for wortel, _, bestanden in os.walk(UIT):
        for b in bestanden:
            if not b.endswith(".html"):
                continue
            with open(os.path.join(wortel, b), encoding="utf-8") as f:
                t = f.read()
            for href in re.findall(r'(?:href|src)="(/[^"#?]*)', t):
                doel = os.path.join(UIT, href.lstrip("/").replace("%20", " "))
                if not (os.path.exists(doel) or os.path.exists(os.path.join(doel, "index.html"))):
                    let_op(f"{os.path.relpath(os.path.join(wortel, b), UIT)}: link naar {href} gaat nergens heen")
    n = sum(1 for x in items if not x.concept)
    print(f"Klaar: {n} items, {len(LOSSE)} losse pagina's, in public/.")
    for w in sorted(set(WAARSCHUWINGEN)):
        print("  Let op:", w)


def bekijk():
    import functools
    import http.server
    import webbrowser

    class Handler(http.server.SimpleHTTPRequestHandler):
        def send_error(self, code, message=None, explain=None):
            if code == 404 and os.path.exists(os.path.join(UIT, "404.html")):
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                with open(os.path.join(UIT, "404.html"), "rb") as f:
                    self.wfile.write(f.read())
                return
            super().send_error(code, message, explain)

    poort = 8000
    server = http.server.ThreadingHTTPServer(("127.0.0.1", poort), functools.partial(Handler, directory=UIT))
    print(f"De site draait op http://localhost:{poort}/  (stoppen met Ctrl+C)")
    webbrowser.open(f"http://localhost:{poort}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nGestopt.")


if __name__ == "__main__":
    bouw()
    if "--bekijk" in sys.argv:
        bekijk()
