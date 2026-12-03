#!/usr/bin/env python3
"""Garde-fou du site AELIOS : vérifie le site construit AVANT publication.

Usage : AELIOS_PASSWORD=... python3 scripts/verify.py <site construit> <manifeste.json>

Bloque la publication (code de sortie 1) si :
  - le mot de passe apparaît dans un fichier du site ;
  - une page de contenu n'est pas chiffrée ;
  - un extrait de note (titre, phrase, texte de canvas) est lisible en clair, où que ce soit ;
  - l'adresse d'une page chiffrée est listée dans un fichier public (index de recherche, autre page…) ;
  - un fichier .md, .canvas, .base ou une image du coffre est publié.
Bibliothèque standard de Python uniquement.
"""

from __future__ import annotations

import html
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

ENCRYPTED_ATTR = re.compile(r'data-encrypted="[^"]*"')
REDIRECT = re.compile(r'<meta[^>]+http-equiv="refresh"', re.I)
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".avif", ".heic", ".pdf"}


def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().lower()


def visible(raw: str) -> str:
    """Texte lisible sans mot de passe : tout, sauf la donnée chiffrée elle-même."""
    raw = ENCRYPTED_ATTR.sub("", raw)
    return fold(html.unescape(raw))


def main(site: Path, manifest_path: Path) -> int:
    password = os.environ.get("AELIOS_PASSWORD", "")
    if not password:
        print("ERREUR : AELIOS_PASSWORD manquant pour la vérification.")
        return 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    root = site.resolve()
    files = [p for p in root.rglob("*") if p.is_file()]
    problems: list[str] = []
    pw_bytes = password.encode("utf-8")

    encrypted, plain_pages, redirects = [], [], []
    for p in files:
        rel = p.relative_to(root).as_posix()
        ext = p.suffix.lower()
        if pw_bytes in p.read_bytes():
            problems.append(f"MOT DE PASSE présent dans : {rel}")
        if ext in {".md", ".canvas", ".base"}:
            problems.append(f"Fichier source publié : {rel}")
        if ext in IMAGE_EXT and not rel.startswith("static/"):
            problems.append(f"Image publiée : {rel}")
        if ext == ".html":
            raw = p.read_text(encoding="utf-8", errors="replace")
            if REDIRECT.search(raw):
                redirects.append(p)
            elif "data-encrypted=" in raw:
                encrypted.append(p)
            else:
                plain_pages.append(p)

    # 1. Chaque note publiée + les 3 pages générées doit donner une page chiffrée
    expected = len(manifest["published"]) + 3
    if len(encrypted) < expected:
        problems.append(f"Seulement {len(encrypted)} pages chiffrées pour {expected} attendues (une page serait en clair).")
    for p in plain_pages:
        rel = p.relative_to(root).as_posix()
        allowed = rel == "404.html" or rel.endswith("/index.html") or rel.startswith("tags/")
        if not allowed:
            problems.append(f"Page NON chiffrée : {rel}")

    # 2. Aucun extrait de note lisible en clair
    # au moins 2 mots et 12 caractères (un mot seul comme « architecture » apparaît aussi dans le code de Quartz)
    fragments = sorted({fold(f) for f in manifest["watched_fragments"] + manifest["removed_private_snippets"]
                        if len(fold(f)) >= 12 and " " in fold(f)})
    texts = {}
    for p in files:
        if p.suffix.lower() in {".html", ".json", ".xml", ".js", ".css", ".txt"} and p not in redirects:
            texts[p] = visible(p.read_text(encoding="utf-8", errors="replace"))
    for p, t in texts.items():
        for f in fragments:
            if f in t:
                problems.append(f"Texte en clair dans {p.relative_to(root).as_posix()} : « {f[:60]} »")

    # 3. Les adresses des pages chiffrées ne sont listées nulle part ailleurs
    stems = {p: fold(p.stem) for p in encrypted if len(p.stem) >= 15}
    for p, t in texts.items():
        for page, stem in stems.items():
            if page != p and stem in t:
                problems.append(f"Adresse de « {page.relative_to(root).as_posix()} » visible dans {p.relative_to(root).as_posix()}")

    print(f"Vérifié : {len(files)} fichiers, {len(encrypted)} pages chiffrées, {len(plain_pages)} pages publiques "
          f"(404, dossiers), {len(redirects)} redirections, {len(fragments)} extraits surveillés.")
    if problems:
        uniq = sorted(set(problems))
        print(f"\n❌ {len(uniq)} problème(s) — publication bloquée :")
        for line in uniq[:80]:
            print("  - " + line)
        return 1
    print("✅ Tout est chiffré : aucun texte en clair, aucun mot de passe, aucune adresse listée.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
