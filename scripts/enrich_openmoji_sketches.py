"""Enrich public/word-sketches.json with OpenMoji line-art sketches (CC BY-SA 4.0)
mapped to German words via Unicode CLDR German annotations + Langrad's dictionary.json.

Only extracts pure outline strokes from each OpenMoji black SVG's <g id="line"> layer,
converts primitives (line/rect/circle/ellipse/polyline/polygon/path) into normalized
viewBox 0 0 120 100 strokes, and applies a gentle deterministic hand-drawn wobble so
every sketch matches the Paint doodle aesthetic.
"""
import argparse
import hashlib
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

OPENMOJI_META_URL = "https://cdn.jsdelivr.net/gh/hfg-gmuend/openmoji@master/data/openmoji.json"
OPENMOJI_SVG_BASE = "https://cdn.jsdelivr.net/gh/hfg-gmuend/openmoji@master/black/svg/"
CLDR_DE_URL = "https://cdn.jsdelivr.net/npm/cldr-annotations-full/annotations/de/annotations.json"
USER_AGENT = "LangradSketches/1.0 (https://github.com/ElzoMone/Langrad)"

ALLOWED_GROUPS = {
    "animals-nature",
    "food-drink",
    "travel-places",
    "activities",
    "objects",
    "people-body",
    "smileys-emotion",
    "symbols",
}

SKIP_SUBGROUPS = {
    "country-flag",
    "subdivision-flag",
    "keycap",
    "alphanum",
    "zodiac",
    "geometric",
    "religion",
    "other-symbol",
    "av-symbol",
    "gender",
    "math",
    "punctuation",
    "currency",
    "arrow",
    "time",
    "person-symbol",
    "family",
    "person-resting",
    "person-gesture",
    "hand-fingers-open",
    "hand-fingers-partial",
    "hand-single-finger",
    "hand-fingers-closed",
    "hands",
    "hand-prop",
    "face-smiling",
    "face-affection",
    "face-tongue",
    "face-hand",
    "face-neutral-skeptical",
    "face-sleepy",
    "face-unwell",
    "face-hat",
    "face-glasses",
    "face-concerned",
    "face-negative",
    "cat-face",
    "monkey-face",
}

# Words too abstract/grammatical or ambiguous for standalone icon matching
STOPWORDS = {
    "mann", "frau", "mensch", "person", "kind", "leute", "tag", "nacht",
    "zeit", "jahr", "welt", "leben", "ding", "sache", "teil", "art",
    "form", "punkt", "seite", "platz", "stelle", "grund", "ziel", "ende",
    "anfang", "mitte", "wert", "zahl", "name", "wort", "text", "sprache",
    "frage", "antwort", "idee", "sinn", "kraft", "macht", "recht", "gesetz",
    "farbe", "rot", "blau", "gruen", "gelb", "schwarz", "weiss", "braun",
    "orange", "lila", "rosa", "grau", "gold", "silber", "neu", "alt",
    "gut", "schlecht", "gross", "klein", "hoch", "tief", "lang", "kurz",
    "schnell", "langsam", "voll", "leer", "offen", "geschlossen", "warm",
    "kalt", "hell", "dunkel", "heiss", "stark", "schwach", "reich", "arm",
    "fest", "weich", "hart", "frei", "leer", "nah", "fern", "links", "rechts",
    "oben", "unten", "vorne", "hinten", "ja", "nein", "ok", "stopp", "halt",
    "achtung", "gefahr", "hilfe", "danke", "bitte", "hallo", "tschuess",
    "liebe", "hass", "angst", "wut", "freude", "trauer", "glueck", "pech",
    "arbeit", "spiel", "sport", "kunst", "kultur", "natur", "wetter",
    "essen", "trinken", "kleidung", "tier", "pflanze", "frucht", "obst",
    "gemuese", "getraenk", "fahrzeug", "gebaeude", "werkzeug", "instrument",
    "musik", "ton", "klang", "bild", "foto", "film", "video", "zeichen",
    "symbol", "nummer", "buchstabe", "pfeil", "linie", "kreis", "quadrat",
    "dreieck", "stern", "herz", "kreuz", "punkt", "haken", "eins", "zwei",
    "drei", "vier", "fuenf", "sechs", "sieben", "acht", "neun", "zehn",
    "null", "hundert", "tausend", "plus", "minus", "mal", "durch",
    "ueber", "unter", "zwischen", "in", "aus", "auf", "neben", "vor",
    "hinter", "um", "entlang", "an", "gegen", "bis", "ohne",
    "gehen", "laufen", "kommen", "machen", "tun", "sein", "haben", "werden",
    "geben", "nehmen", "steigen", "fallen", "oeffnen", "schliessen", "schlafen",
    "sehen", "hoeren", "sagen", "sprechen", "denken", "wissen", "wollen",
    "koennen", "muessen", "sollen", "duerfen", "moegen", "bleiben", "lassen",
    "bringen", "finden", "halten", "stellen", "setzen", "legen", "ziehen",
    "tragen", "fahren", "fliegen", "schwimmen", "springen", "tanzen", "singen",
    "lachen", "weinen", "laecheln", "kuesse", "kuss", "umarmung",
}

GENDER_ARTICLE = {"masc": "der", "fem": "die", "neut": "das"}


def normalize_key(raw: str) -> str:
    s = re.sub(r"^(?:der|die|das|ein|eine)\s+", "", str(raw).strip(), flags=re.I)
    s = re.sub(r"[^a-zA-ZäöüÄÖÜß0-9_-]", "", s).lower()
    return (
        s.replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )


def fetch_bytes(url: str, timeout: int = 25) -> bytes:
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=timeout) as resp:
        return resp.read()


def det_jitter(seed: str, idx: int, amp: float = 0.65) -> float:
    h = hashlib.md5(f"{seed}:{idx}".encode("utf-8")).digest()
    val = (h[0] / 255.0) * 2.0 - 1.0
    return val * amp


def pts_to_wobbly_path(pts, seed: str, stroke_idx: int, close: bool = False):
    if len(pts) < 2:
        return None
    out = [pts[0]]
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        dist = math.hypot(x1 - x0, y1 - y0)
        if dist > 18.0:
            # Subdivide long straight lines with a gentle Paint-like nudge
            mx = (x0 + x1) / 2.0 + det_jitter(seed, stroke_idx * 31 + i, 0.75)
            my = (y0 + y1) / 2.0 + det_jitter(seed, stroke_idx * 31 + i + 100, 0.75)
            out.append((mx, my))
        out.append((x1, y1))
    segs = [f"M {round(out[0][0], 1):g} {round(out[0][1], 1):g}"]
    for x, y in out[1:]:
        segs.append(f"L {round(x, 1):g} {round(y, 1):g}")
    if close:
        segs.append("Z")
    return " ".join(segs)


def transform_path_d(d: str, scale: float, ox: float, oy: float) -> str:
    """Scale and translate an SVG path 'd' attribute (absolute & relative commands)."""
    tokens = re.findall(r"[A-Za-z]|[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?", d)
    if not tokens:
        return ""
    out = []
    i = 0
    cmd = ""
    while i < len(tokens):
        t = tokens[i]
        if re.fullmatch(r"[A-Za-z]", t):
            cmd = t
            out.append(cmd)
            i += 1
            continue
        if not cmd:
            break
        uc = cmd.upper()
        is_rel = cmd != uc
        try:
            if uc in ("M", "L", "T"):
                x, y = float(tokens[i]), float(tokens[i + 1])
                i += 2
                nx = x * scale + (0.0 if is_rel else ox)
                ny = y * scale + (0.0 if is_rel else oy)
                out.append(f"{round(nx, 1):g} {round(ny, 1):g}")
            elif uc == "H":
                x = float(tokens[i])
                i += 1
                nx = x * scale + (0.0 if is_rel else ox)
                out.append(f"{round(nx, 1):g}")
            elif uc == "V":
                y = float(tokens[i])
                i += 1
                ny = y * scale + (0.0 if is_rel else oy)
                out.append(f"{round(ny, 1):g}")
            elif uc == "C":
                vals = [float(tokens[i + k]) for k in range(6)]
                i += 6
                pair = []
                for k in range(0, 6, 2):
                    nx = vals[k] * scale + (0.0 if is_rel else ox)
                    ny = vals[k + 1] * scale + (0.0 if is_rel else oy)
                    pair.append(f"{round(nx, 1):g} {round(ny, 1):g}")
                out.append(" ".join(pair))
            elif uc in ("S", "Q"):
                vals = [float(tokens[i + k]) for k in range(4)]
                i += 4
                pair = []
                for k in range(0, 4, 2):
                    nx = vals[k] * scale + (0.0 if is_rel else ox)
                    ny = vals[k + 1] * scale + (0.0 if is_rel else oy)
                    pair.append(f"{round(nx, 1):g} {round(ny, 1):g}")
                out.append(" ".join(pair))
            elif uc == "A":
                rx, ry = float(tokens[i]) * scale, float(tokens[i + 1]) * scale
                rot = float(tokens[i + 2])
                large, sweep = int(float(tokens[i + 3])), int(float(tokens[i + 4]))
                x, y = float(tokens[i + 5]), float(tokens[i + 6])
                i += 7
                nx = x * scale + (0.0 if is_rel else ox)
                ny = y * scale + (0.0 if is_rel else oy)
                out.append(f"{round(rx, 1):g} {round(ry, 1):g} {round(rot, 1):g} {large} {sweep} {round(nx, 1):g} {round(ny, 1):g}")
            elif uc == "Z":
                i += 1
            else:
                return ""
        except (IndexError, ValueError):
            return ""
    return " ".join(out)


def extract_openmoji_strokes(svg_bytes: bytes, seed: str):
    """Extract pure outline strokes from OpenMoji's <g id='line'> layer into 120x100."""
    try:
        root = ET.fromstring(svg_bytes)
    except ET.ParseError:
        return None

    # Find <g id="line">
    line_group = None
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag == "g" and elem.attrib.get("id") == "line":
            line_group = elem
            break
    if line_group is None:
        return None

    # OpenMoji canvas is 72x72 with artwork roughly in [10..62] -> map cleanly to 120x100
    scale = 1.28
    ox = 60.0 - 36.0 * scale
    oy = 50.0 - 36.0 * scale

    strokes = []
    idx = 0
    for elem in line_group.iter():
        tag = elem.tag.split("}")[-1]
        if tag == "g":
            if elem.attrib.get("transform"):
                return None  # Skip transformed nested groups to avoid mispositioned strokes
            continue
        if elem.attrib.get("transform"):
            return None

        fill = elem.attrib.get("fill", "none").strip().lower()
        stroke = elem.attrib.get("stroke", "").strip().lower()
        # Skip solid filled dots/shapes that have no stroke (except tiny eyes)
        if tag == "circle":
            cx = float(elem.attrib.get("cx", "0")) * scale + ox
            cy = float(elem.attrib.get("cy", "0")) * scale + oy
            r = float(elem.attrib.get("r", "0")) * scale
            if r <= 0.2:
                continue
            if r < 2.2 and fill != "none":
                # Small eye dot -> tiny stroke
                strokes.append(f"M {round(cx - 0.5, 1):g} {round(cy, 1):g} L {round(cx + 0.5, 1):g} {round(cy, 1):g}")
            else:
                # Slightly hand-drawn 12-segment polygon/curve approximation
                pts = []
                steps = 12 if r > 5 else 8
                for k in range(steps + 1):
                    ang = 2 * math.pi * k / steps
                    jr = r + (0.0 if k in (0, steps) else det_jitter(seed, idx * 17 + k, min(0.55, r * 0.06)))
                    pts.append((cx + math.cos(ang) * jr, cy + math.sin(ang) * jr))
                p = pts_to_wobbly_path(pts, seed, idx, close=True)
                if p:
                    strokes.append(p)
            idx += 1
        elif tag == "ellipse":
            cx = float(elem.attrib.get("cx", "0")) * scale + ox
            cy = float(elem.attrib.get("cy", "0")) * scale + oy
            rx = float(elem.attrib.get("rx", "0")) * scale
            ry = float(elem.attrib.get("ry", "0")) * scale
            if rx <= 0.2 or ry <= 0.2:
                continue
            pts = []
            for k in range(13):
                ang = 2 * math.pi * k / 12
                pts.append((cx + math.cos(ang) * rx, cy + math.sin(ang) * ry))
            p = pts_to_wobbly_path(pts, seed, idx, close=True)
            if p:
                strokes.append(p)
            idx += 1
        elif tag == "line":
            x1 = float(elem.attrib.get("x1", "0")) * scale + ox
            y1 = float(elem.attrib.get("y1", "0")) * scale + oy
            x2 = float(elem.attrib.get("x2", "0")) * scale + ox
            y2 = float(elem.attrib.get("y2", "0")) * scale + oy
            p = pts_to_wobbly_path([(x1, y1), (x2, y2)], seed, idx, close=False)
            if p:
                strokes.append(p)
            idx += 1
        elif tag == "rect":
            x = float(elem.attrib.get("x", "0")) * scale + ox
            y = float(elem.attrib.get("y", "0")) * scale + oy
            w = float(elem.attrib.get("width", "0")) * scale
            h = float(elem.attrib.get("height", "0")) * scale
            if w <= 0.2 or h <= 0.2:
                continue
            pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
            p = pts_to_wobbly_path(pts, seed, idx, close=True)
            if p:
                strokes.append(p)
            idx += 1
        elif tag in ("polyline", "polygon"):
            raw_pts = re.findall(r"[-+]?(?:\d*\.\d+|\d+)", elem.attrib.get("points", ""))
            if len(raw_pts) < 4:
                continue
            pts = [
                (float(raw_pts[k]) * scale + ox, float(raw_pts[k + 1]) * scale + oy)
                for k in range(0, len(raw_pts) - 1, 2)
            ]
            p = pts_to_wobbly_path(pts, seed, idx, close=(tag == "polygon"))
            if p:
                strokes.append(p)
            idx += 1
        elif tag == "path":
            d = elem.attrib.get("d", "").strip()
            if not d:
                continue
            if fill != "none" and not stroke:
                continue
            td = transform_path_d(d, scale, ox, oy)
            if td:
                strokes.append(td)
            idx += 1

    # Filter out too-empty or overly complex drawings
    if not (2 <= len(strokes) <= 22):
        return None
    total_len = sum(len(s) for s in strokes)
    if total_len > 1900:
        return None
    return strokes


def build_dict_index(dict_path: Path):
    raw = json.loads(dict_path.read_text(encoding="utf-8"))
    by_norm = {}
    for k, v in raw.items():
        if not isinstance(v, list) or len(v) < 4:
            continue
        pos = v[1]
        gender = v[2]
        display = v[3]
        norm = normalize_key(k)
        if not norm or len(norm) < 3:
            continue
        # Prefer nouns when multiple entries normalize identically
        if norm not in by_norm or (pos == "n" and by_norm[norm]["pos"] != "n"):
            by_norm[norm] = {"pos": pos, "gender": gender, "display": display}
    return by_norm


def format_label(info):
    if info["pos"] == "n" and info["gender"] in GENDER_ARTICLE:
        return f"{GENDER_ARTICLE[info['gender']]} {info['display']}"
    return info["display"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-new", type=int, default=900)
    parser.add_argument("--workers", type=int, default=16)
    args = parser.parse_args()

    repo = Path(__file__).resolve().parents[1]
    pack_path = repo / "public" / "word-sketches.json"
    root_pack = repo / "word-sketches.json"
    dict_path = repo / "dictionary.json"

    pack = json.loads(pack_path.read_text(encoding="utf-8"))
    sketches = pack.get("sketches", {})
    aliases = pack.get("aliases", {})

    # Read built-in keys/aliases from word-sketch.js so we never duplicate them
    js_text = (repo / "word-sketch.js").read_text(encoding="utf-8")
    builtin_keys = set(re.findall(r"^\s{4}([a-z0-9_]+):\s*\{", js_text, flags=re.M))
    existing_keys = set(sketches.keys()) | builtin_keys

    print("Loading dictionary.json...", flush=True)
    dict_index = build_dict_index(dict_path)

    print("Fetching OpenMoji metadata & CLDR German annotations...", flush=True)
    openmoji_list = json.loads(fetch_bytes(OPENMOJI_META_URL).decode("utf-8"))
    cldr_raw = json.loads(fetch_bytes(CLDR_DE_URL).decode("utf-8"))
    cldr = cldr_raw["annotations"]["annotations"]

    # Map candidate German dictionary words -> best OpenMoji hexcode
    candidates = {}  # norm_key -> (hexcode, info, extra_aliases, priority)
    for item in openmoji_list:
        if item.get("skintone"):
            continue
        if item.get("group") not in ALLOWED_GROUPS:
            continue
        if item.get("subgroup") in SKIP_SUBGROUPS:
            continue
        hexcode = item.get("hexcode", "")
        if not hexcode or "-FE0F" in hexcode:
            # Prefer clean base emoji codes (still allow ZWJ/variants only if no base)
            pass
        emoji = item.get("emoji", "")
        if not emoji:
            continue
        ann = cldr.get(emoji) or cldr.get(emoji.replace("\ufe0f", ""))
        if not ann:
            continue

        tts_list = ann.get("tts") or []
        default_list = ann.get("default") or []
        tts = tts_list[0].strip() if tts_list else ""

        # Priority 1: Exact single-word German TTS name that is a noun in dictionary.json
        matched_key = None
        priority = 99
        if tts and " " not in tts and ":" not in tts and "-" not in tts:
            nk = normalize_key(tts)
            info = dict_index.get(nk)
            if info and info["pos"] == "n" and nk not in STOPWORDS and nk not in existing_keys:
                matched_key = nk
                priority = 1
        # Priority 2: Single-word hyphenated German noun in TTS (e.g. "U-Bahn", "T-Shirt")
        if not matched_key and tts and " " not in tts and ":" not in tts:
            nk = normalize_key(tts)
            info = dict_index.get(nk)
            if info and info["pos"] == "n" and nk not in STOPWORDS and nk not in existing_keys:
                matched_key = nk
                priority = 2
        # Priority 3: First concrete single-word noun keyword from CLDR default list
        if not matched_key:
            for kw in default_list:
                kw = kw.strip()
                if " " in kw or len(kw) < 4:
                    continue
                nk = normalize_key(kw)
                info = dict_index.get(nk)
                if info and info["pos"] == "n" and nk not in STOPWORDS and nk not in existing_keys:
                    # Only accept if the keyword also appears in TTS (high precision!)
                    if kw.lower() in tts.lower():
                        matched_key = nk
                        priority = 3
                        break

        if not matched_key:
            continue

        info = dict_index[matched_key]
        # Collect high-precision German aliases from CLDR keywords (nouns only)
        kw_aliases = []
        for kw in default_list:
            kw = kw.strip()
            if " " in kw or len(kw) < 4:
                continue
            ak = normalize_key(kw)
            ainfo = dict_index.get(ak)
            if (
                ak
                and ak != matched_key
                and ak not in STOPWORDS
                and ak not in existing_keys
                and ainfo
                and ainfo["pos"] == "n"
            ):
                kw_aliases.append(ak)

        prev = candidates.get(matched_key)
        if not prev or priority < prev[3]:
            candidates[matched_key] = (hexcode, info, kw_aliases[:3], priority)

    ordered = sorted(candidates.items(), key=lambda kv: (kv[1][3], kv[0]))[: args.max_new]
    print(f"Matched {len(ordered)} new concrete German nouns from OpenMoji + CLDR. Fetching SVGs...", flush=True)

    added = 0
    added_aliases = 0
    skipped = 0

    def fetch_and_extract(norm_key, hexcode):
        svg_bytes = fetch_bytes(f"{OPENMOJI_SVG_BASE}{hexcode}.svg", timeout=20)
        return norm_key, extract_openmoji_strokes(svg_bytes, norm_key)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {
            pool.submit(fetch_and_extract, nk, meta[0]): (nk, meta)
            for nk, meta in ordered
        }
        for fut in as_completed(futs):
            nk, (_, info, kw_aliases, _) = futs[fut]
            try:
                _, strokes = fut.result()
            except (HTTPError, URLError, TimeoutError, OSError):
                skipped += 1
                continue
            if not strokes:
                skipped += 1
                continue
            sketches[nk] = {
                "label": format_label(info),
                "kind": "object",
                "strokes": strokes,
            }
            added += 1
            # Add common regular plural aliases if present in dictionary or unambiguous
            disp = info["display"]
            plurals = []
            if disp.endswith("e"):
                plurals.append(disp + "n")
            elif disp.endswith(("er", "el", "en")):
                plurals.append(disp + "n")
            else:
                plurals.append(disp + "e")
                plurals.append(disp + "en")
            for pl in plurals:
                pk = normalize_key(pl)
                if pk and pk != nk and pk not in existing_keys and pk not in sketches and pk not in aliases and pk not in STOPWORDS:
                    if pk in dict_index or (len(pk) >= 5 and pk.startswith(nk)):
                        aliases[pk] = nk
                        added_aliases += 1
            for ak in kw_aliases:
                if ak not in existing_keys and ak not in sketches and ak not in aliases and ak not in candidates:
                    aliases[ak] = nk
                    added_aliases += 1

    # Final hygiene: never let an alias shadow a real sketch key
    for k in list(aliases.keys()):
        if k in sketches or k in builtin_keys:
            del aliases[k]

    pack["version"] = 2
    pack["source"] = "Google Quick, Draw! (CC BY 4.0) + OpenMoji (CC BY-SA 4.0)"
    pack["sketches"] = dict(sorted(sketches.items()))
    pack["aliases"] = dict(sorted(aliases.items()))

    encoded = json.dumps(pack, ensure_ascii=False, separators=(",", ":"))
    pack_path.write_text(encoded, encoding="utf-8")
    root_pack.write_text(encoded, encoding="utf-8")

    size_kb = pack_path.stat().st_size / 1024.0
    print(
        f"Enriched pack: +{added} OpenMoji sketches (skipped {skipped}), +{added_aliases} aliases. "
        f"Total in JSON: {len(sketches)} sketches + {len(aliases)} aliases = {len(sketches) + len(aliases)} German forms ({size_kb:.1f} KB)"
    )


if __name__ == "__main__":
    main()
