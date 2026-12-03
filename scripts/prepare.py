#!/usr/bin/env python3
"""Prépare le contenu CHIFFRÉ du site AELIOS à partir du coffre.

Usage : AELIOS_PASSWORD=... python3 scripts/prepare.py <racine du coffre> <dossier content/> <manifeste.json>

Bibliothèque standard de Python uniquement. Le script :
  1. copie seulement les dossiers autorisés (voir SOURCES), en les renommant pour des adresses courtes ;
  2. retire ce qui est privé (publier: false, sections « Privé » / « Mes résultats », commentaires <!--SR:-->) ;
  3. remplace les liens vers des notes non publiées par du texte simple ;
  4. ajoute à CHAQUE page le mot de passe (propriété `password`) : le module encrypted-pages de Quartz
     chiffre alors la page (AES-256-GCM) ; sans mot de passe, rien n'est lisible ;
  5. génère l'accueil (centre de contrôle), la Chronologie du journal et la page Décisions ;
  6. écrit un manifeste (fragments de texte à surveiller) pour scripts/verify.py.
Le mot de passe n'est JAMAIS écrit dans le manifeste ni affiché.
Conventions : voir CLAUDE.md.
"""

from __future__ import annotations

import fnmatch
import html
import json
import os
import re
import shutil
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

# ---------------------------------------------------------------------------
# Ce qui est publié : (motif dans le coffre, dossier dans le site). Le premier motif qui correspond gagne.
# Un motif qui finit par « / » est un dossier (avec ses sous-dossiers) ; sinon c'est un motif de fichier.
# ---------------------------------------------------------------------------
SOURCES = [
    ("10_Projets/AELIOS/Journal/", "Journal"),
    ("10_Projets/AELIOS/", "AELIOS"),
    ("90_Memoire/", "Mémoire"),
    ("40_Archives/", "Archives"),
    ("30_Ressources/AELIOS_GEMINI_QA_*.md", "Audits"),
    ("99_Systeme/AGENTS.md", "Système"),
]
EXCLUDED_DIRS = {"_fit", "Modèles", "Bases", "Pièces jointes", "Templates", "Inventaires"}
PRIVATE_HEADINGS = ("mes resultats", "prive")
FALSE_VALUES = {"false", "non", "no", "faux", "0"}

TYPE_LABELS = {  # type -> (libellé, classe CSS)
    "decision": ("Décision", "decision"),
    "progress": ("Avancée", "progress"),
    "evidence": ("Preuve", "evidence"),
    "idea": ("Idée", "idea"),
    "insight": ("Constat", "insight"),
    "question": ("Question", "question"),
    "observed": ("Observation", "observed"),
    "closeout": ("Clôture", "closeout"),
    "reference": ("Référence", "reference"),
    "audit": ("Audit", "audit"),
    "navigation": ("Navigation", "navigation"),
}
GENERATED = {"index": "Centre de contrôle", "Chronologie": "Chronologie", "Decisions": "Décisions"}
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]

SR_COMMENT = re.compile(r"[ \t]*(?<!`)<!--\s*SR:.*?-->", re.DOTALL)
WIKILINK = re.compile(r"(!?)\[\[([^\]\|#]*)(#[^\]\|]*)?(?:\|([^\]]*))?\]\]")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
JOURNAL_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:_(\d{2})(\d{2}))?__([A-Za-z]+)__(.+?)__([A-Z]+)$")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().lower()


@dataclass
class Note:
    src_rel: str  # chemin dans le coffre
    dest_rel: str  # chemin dans content/
    frontmatter: str
    body: str
    props: dict = field(default_factory=dict)
    title: str = ""
    date: str = ""  # AAAA-MM-JJ
    time: str = ""  # HHMM
    project: str = ""
    removed: list = field(default_factory=list)

    @property
    def name(self) -> str:
        return PurePosixPath(self.dest_rel).stem

    @property
    def type(self) -> str:
        return str(self.props.get("type", "")).strip().lower()


def split_frontmatter(text: str) -> tuple[str, str]:
    text = text.lstrip("﻿")
    m = re.match(r"^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(\r?\n|$)", text, re.DOTALL)
    return (m.group(1), text[m.end():]) if m else ("", text)


def parse_props(fm: str) -> dict:
    props = {}
    for line in fm.splitlines():
        m = re.match(r"^([^\s:#][^:]*):\s*(.*)$", line)
        if m:
            v = m.group(2).strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            props[m.group(1).strip()] = v
    return props


def set_prop(fm: str, key: str, value: str) -> str:
    line = f"{key}: {json.dumps(value, ensure_ascii=False)}"
    if re.search(rf"^{re.escape(key)}:", fm, re.MULTILINE):
        return re.sub(rf"^{re.escape(key)}:.*$", lambda _: line, fm, count=1, flags=re.MULTILINE)
    return f"{line}\n{fm}" if fm else line


def destination(rel: str) -> str | None:
    parts = rel.split("/")
    if any(p.startswith(".") or p in EXCLUDED_DIRS for p in parts):
        return None
    for pattern, dest in SOURCES:
        if pattern.endswith("/"):
            if rel.startswith(pattern):
                return f"{dest}/{rel[len(pattern):]}"
        elif fnmatch.fnmatchcase(rel, pattern):
            return f"{dest}/{parts[-1]}"
    return None


# ---------------------------------------------------------------------------
# Lecture
# ---------------------------------------------------------------------------


def load(root: Path):
    notes, canvases, excluded, ignored = [], [], [], []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or ".git" in path.relative_to(root).parts:
            continue
        rel = path.relative_to(root).as_posix()
        dest = destination(rel)
        if dest is None:
            continue  # hors du périmètre AELIOS : jamais lu
        ext = path.suffix.lower()
        if ext == ".canvas":
            try:
                data = json.loads(path.read_text(encoding="utf-8") or "{}")
            except json.JSONDecodeError:
                data = {}
            if data.get("nodes"):
                canvases.append((rel, dest, data))
            else:
                ignored.append(rel + " (canvas vide)")
            continue
        if ext != ".md":
            ignored.append(rel)
            continue
        fm, body = split_frontmatter(path.read_text(encoding="utf-8"))
        props = parse_props(fm)
        if str(props.get("publier", "")).strip().lower() in FALSE_VALUES:
            excluded.append(rel)
            continue
        notes.append(Note(rel, dest, fm, body, props))
    return notes, canvases, excluded, ignored


# ---------------------------------------------------------------------------
# Transformations
# ---------------------------------------------------------------------------


def remove_private_sections(note: Note) -> None:
    out, skip = [], 0
    for line in note.body.split("\n"):
        m = HEADING.match(line)
        if m:
            level = len(m.group(1))
            if skip and level <= skip:
                skip = 0
            if not skip and norm(m.group(2)).startswith(PRIVATE_HEADINGS):
                skip = level
                continue
        if skip:
            if len(line.strip()) >= 8:
                note.removed.append(line.strip())
            continue
        out.append(line)
    note.body = "\n".join(out)


def describe(note: Note) -> None:
    """Titre, date, projet et type à partir du nom de fichier et du contenu."""
    m = JOURNAL_NAME.match(note.name)
    if m:
        note.date, note.time = m.group(1), (m.group(2) or "") + (m.group(3) or "")
        note.project = m.group(4).upper()
        if not note.type:
            note.props["type"] = m.group(6).lower()
    lines = note.body.split("\n")
    for i, line in enumerate(lines):  # premier titre de niveau 1 → titre de la page
        if not line.strip():
            continue
        h = HEADING.match(line)
        if h and len(h.group(1)) == 1:
            note.title = h.group(2).strip()
            del lines[i]
            note.body = "\n".join(lines)
        break
    for line in lines[:60]:  # les fiches « HELIOS BRAIN CARD » ont une ligne « Title: … »
        t = re.match(r"^\s*Title\s*:\s*(.+?)\s*$", line)
        if t:
            note.title = t.group(1)
            break
    if not note.title or note.title == note.name:
        note.title = m.group(5).replace("-", " ").strip().capitalize() if m else note.name.replace("_", " ")
    if not note.date:
        d = re.match(r"^(\d{4}-\d{2}-\d{2})", note.name)
        note.date = d.group(1) if d else str(note.props.get("imported", ""))[:10]
    if not note.project:
        note.project = "HELIOS" if "HELIOS" in note.name.upper() and "AELIOS" not in note.name.upper() else "AELIOS"


class LinkFixer:
    def __init__(self, notes: list[Note], canvas_names: list[str]):
        self.by_norm = {norm(n.name): n.name for n in notes}
        for c in canvas_names:
            self.by_norm[norm(c)] = c
            self.by_norm[norm(PurePosixPath(c).stem)] = c
        for fname, title in GENERATED.items():
            self.by_norm[norm(fname)] = fname
            self.by_norm[norm(title)] = fname
        self.dropped: set[str] = set()

    def resolve(self, target: str) -> str | None:
        base = target.strip().split("/")[-1]
        if base.lower().endswith(".md"):
            base = base[:-3]
        return self.by_norm.get(norm(base))

    def fix(self, text: str, plain: bool = False) -> str:
        def repl(m: re.Match) -> str:
            bang, target, anchor, alias = m.group(1), m.group(2), m.group(3) or "", m.group(4)
            sep = "|"
            if target.endswith("\\"):
                target, sep = target[:-1], "\\|"
            label = (alias or target.split("/")[-1]).strip()
            resolved = self.resolve(target) if target.strip() else None
            if resolved is None:
                if target.strip():
                    self.dropped.add(target.strip())
                return label if not bang else ""
            if plain:
                return label
            if bang:
                return f"![[{resolved}{anchor}]]"
            if alias is not None or resolved != target.strip():
                return f"[[{resolved}{anchor}{sep}{alias if alias is not None else target.strip()}]]"
            return f"[[{resolved}{anchor}]]"

        return WIKILINK.sub(repl, text)


def fix_canvas(data: dict, path_map: dict[str, str], dropped: set) -> dict:
    """Met à jour les chemins des notes dans le canvas ; une note non publiée devient une étiquette."""
    for node in data.get("nodes", []):
        if node.get("type") == "file":
            target = path_map.get(node.get("file", ""))
            if target:
                node["file"] = target
            else:
                dropped.add(node.get("file", ""))
                node["type"] = "text"
                node["text"] = "*(note non publiée)*"
                node.pop("file", None)
    return data


def badge_html(note: Note) -> str:
    label, cls = TYPE_LABELS.get(note.type, (note.type.capitalize() or "Note", "autre"))
    parts = [f'<span class="type-badge type-{cls}">{html.escape(label)}</span>']
    if note.project:
        parts.append(f'<span class="type-badge type-projet">{html.escape(note.project)}</span>')
    if note.date:
        parts.append(f'<span class="type-badge type-date">{html.escape(human_date(note))}</span>')
    return '<p class="type-badges">' + " ".join(parts) + "</p>\n\n"


def human_date(note: Note) -> str:
    try:
        y, mo, d = note.date.split("-")
        s = f"{int(d)} {MONTHS[int(mo) - 1]} {y}"
    except (ValueError, IndexError):
        return note.date
    if len(note.time) == 4:
        s += f" · {note.time[:2]} h {note.time[2:]}"
    return s


def summary(note: Note, limit: int = 260) -> str:
    lines = note.body.split("\n")
    para: list[str] = []
    for i, line in enumerate(lines):
        if line.strip().upper() in ("SUMMARY", "RÉSUMÉ", "RESUME", "## SUMMARY", "## RÉSUMÉ"):
            for nxt in lines[i + 1:]:
                if not nxt.strip():
                    if para:
                        break
                    continue
                para.append(nxt.strip())
            break
    if not para:
        for line in lines:
            s = line.strip()
            if not s or s.startswith((">", "#", "|", "<", "![", "Carte", "Source", "HELIOS BRAIN CARD", "ID:", "Project:", "Type:", "Origin:", "Title:")) or WIKILINK.fullmatch(s):
                if para:
                    break
                continue
            para.append(s)
    text = " ".join(para)
    text = WIKILINK.sub(lambda m: (m.group(4) or m.group(2).split("/")[-1]).strip(), text)
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " …"


def fragments(note: Note) -> list[str]:
    """Extraits de texte de la note que le garde-fou ne doit jamais trouver en clair dans le site."""
    out = [note.title] if len(note.title) >= 12 else []
    for line in note.body.split("\n"):
        s = re.sub(r"[*_`>#|\[\]]", " ", WIKILINK.sub(lambda m: m.group(4) or m.group(2), line))
        s = re.sub(r"\s+", " ", s).strip()
        if len(s) >= 40 and not s.startswith(("http", "<")):
            out.append(s[:80])
        if len(out) >= 8:
            break
    return out


def write_note(path: Path, fm: str, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{fm.strip()}\n---\n\n{body.lstrip()}", encoding="utf-8")


def link(note: Note) -> str:
    return f"[[{note.name}|{note.title}]]"


def badge_inline(note: Note) -> str:
    label, cls = TYPE_LABELS.get(note.type, (note.type.capitalize() or "Note", "autre"))
    return f'<span class="type-badge type-{cls}">{html.escape(label)}</span>'


# ---------------------------------------------------------------------------
# Programme principal
# ---------------------------------------------------------------------------


def main(root: Path, out: Path, manifest_path: Path) -> int:
    password = os.environ.get("AELIOS_PASSWORD", "")
    if len(password) < 12:
        print("ERREUR : variable AELIOS_PASSWORD absente ou trop courte (12 caractères minimum).", file=sys.stderr)
        return 1
    notes, canvases, excluded, ignored = load(root)
    if not notes:
        print("ERREUR : aucune note AELIOS trouvée (mauvais dossier source ?).", file=sys.stderr)
        return 1
    fixer = LinkFixer(notes, [PurePosixPath(d).name for _, d, _ in canvases])
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    removed, watched = [], []
    for n in notes:
        n.body = SR_COMMENT.sub("", n.body)
        remove_private_sections(n)
        removed += n.removed
        describe(n)
        n.body = fixer.fix(n.body)
        n.frontmatter = fixer.fix(n.frontmatter, plain=True)
        watched += fragments(n)

    def fm_for(n: Note) -> str:
        fm = set_prop(n.frontmatter, "title", n.title)
        if n.date and not re.search(r"^date:", fm, re.MULTILINE):
            fm = set_prop(fm, "date", n.date)
        return set_prop(fm, "password", password)

    for n in notes:  # le titre est DANS la zone chiffrée (le module « article-title » est désactivé)
        write_note(out / n.dest_rel, fm_for(n), f"# {n.title}\n\n" + badge_html(n) + n.body)

    path_map = {src: dest for src, dest in ((n.src_rel, n.dest_rel) for n in notes)}
    for rel, dest, data in canvases:
        target = out / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(fix_canvas(data, path_map, fixer.dropped), ensure_ascii=False, indent=1), encoding="utf-8")
        for node in data["nodes"]:
            for key in ("text", "label"):
                if len(str(node.get(key, ""))) >= 12:
                    watched.append(str(node[key])[:80])

    journal = sorted((n for n in notes if n.dest_rel.startswith("Journal/") and n.date), key=lambda n: (n.date, n.time), reverse=True)
    decisions = [n for n in journal if n.type == "decision"] + [n for n in notes if n.type == "decision" and n not in journal]
    current = sorted((n for n in notes if "CURRENT" in n.name.upper()), key=lambda n: n.title.lower())
    gen_fm = lambda title: f'title: {json.dumps(title, ensure_ascii=False)}\npassword: {json.dumps(password, ensure_ascii=False)}'

    # --- Accueil : centre de contrôle ---
    counts: dict[str, int] = {}
    for n in notes:
        counts[n.type] = counts.get(n.type, 0) + 1
    tiles = "".join(
        f'<div class="stat-tile type-{TYPE_LABELS.get(t, (t, "autre"))[1]}"><span class="stat-num">{c}</span>'
        f'<span class="stat-label">{html.escape(TYPE_LABELS.get(t, (t.capitalize() or "Autre", ""))[0])}</span></div>'
        for t, c in sorted(counts.items(), key=lambda kv: -kv[1])
    )
    last = journal[0] if journal else None
    home = [
        f'<div class="stat-head"><p><strong>{len(notes)}</strong> notes · <strong>{len(journal)}</strong> entrées de journal'
        + (f" · dernière entrée : <strong>{html.escape(human_date(last))}</strong>" if last else "")
        + "</p></div>",
        f'<div class="stat-grid">{tiles}</div>',
        "",
        "## Dernières entrées du journal",
        "",
    ]
    home += [f"- {badge_inline(n)} **{human_date(n)}** · {link(n)}" for n in journal[:8]]
    home += ["", "→ Tout le journal : [[Chronologie]] · Toutes les décisions : [[Decisions|Décisions]]", ""]
    if current:
        home += ["## États actuels", ""] + [f"- {link(n)}" for n in current] + [""]
    maps = [n for n in notes if n.dest_rel.startswith("AELIOS/") and (n.type == "navigation" or n.name in ("AELIOS", "Atlas documentaire - Sommaire"))]
    if canvases or maps:
        home += ["## Cartes et navigation", ""]
        home += [f"- 🗺️ [[{PurePosixPath(d).name}|{PurePosixPath(d).stem}]] (carte interactive)" for _, d, _ in canvases]
        home += [f"- {link(n)}" for n in sorted(maps, key=lambda n: (n.name != "AELIOS", n.title.lower()))]
        home.append("")
    write_note(out / "index.md", gen_fm("Centre de contrôle AELIOS"), "# Centre de contrôle AELIOS\n\n" + "\n".join(home))

    # --- Chronologie ---
    chrono = [f"Les **{len(journal)} entrées** du journal, de la plus récente à la plus ancienne.", ""]
    month = None
    for n in journal:
        y, mo, _ = n.date.split("-")
        key = f"{MONTHS[int(mo) - 1].capitalize()} {y}"
        if key != month:
            month = key
            chrono += ["", f"## {key}", ""]
        chrono.append(f"- {badge_inline(n)} **{human_date(n)}** · {link(n)}  \n  <span class=\"entry-summary\">{html.escape(summary(n, 180))}</span>")
    write_note(out / "Chronologie.md", gen_fm("Chronologie du journal"), "# Chronologie du journal\n\n" + '<div class="timeline">\n\n' + "\n".join(chrono) + "\n\n</div>\n")

    # --- Décisions ---
    dec = [f"Les **{len(decisions)} décisions** enregistrées, de la plus récente à la plus ancienne.", ""]
    for n in decisions:
        dec += [f"### {link(n)}", f'<p class="entry-meta">{html.escape(human_date(n))} · {html.escape(n.project)}</p>', "", summary(n), ""]
    write_note(out / "Decisions.md", gen_fm("Décisions"), "# Décisions\n\n" + "\n".join(dec))

    manifest = {
        "published": sorted(n.dest_rel for n in notes) + sorted(d for _, d, _ in canvases),
        "excluded_notes": sorted(excluded),
        "ignored_files": sorted(ignored),
        "dropped_link_targets": sorted(t for t in fixer.dropped if t),
        "removed_private_snippets": removed,
        "watched_fragments": watched,
        "counts": counts,
        "journal_entries": len(journal),
        "decisions": len(decisions),
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Notes publiées (chiffrées) : {len(notes)} | canvas : {len(canvases)} | exclues : {len(excluded)} | ignorés : {len(ignored)}")
    print(f"Journal : {len(journal)} entrées | décisions : {len(decisions)} | fragments surveillés : {len(watched)}")
    if fixer.dropped:
        print("Liens vers des notes non publiées transformés en texte : " + ", ".join(sorted(t for t in fixer.dropped if t)))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])))
