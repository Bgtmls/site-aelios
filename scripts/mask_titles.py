#!/usr/bin/env python3
"""Finitions après la construction du site AELIOS.

1. Remplace le titre des pages chiffrées dans l'onglet du navigateur et dans les balises de partage
   (<title>, og:title, twitter:title, og:image:alt) par « Page protégée · AELIOS ».
   Le vrai titre reste lisible APRÈS saisie du mot de passe (il est dans le contenu chiffré).
2. Traduit en français l'écran de mot de passe du module encrypted-pages (textes écrits en dur en anglais).

3. Isole la mémoire du module encrypted-pages : ses clés sessionStorage reçoivent le suffixe
   « :site-aelios ». Sans cela, les sites protégés hébergés sur bgtmls.github.io (Grimoire, Luna,
   AELIOS) partagent la même mémoire d'onglet et s'injectent mutuellement des pages → erreurs 404.

Usage : python3 scripts/mask_titles.py <dossier du site construit>
"""
import re
import sys
from pathlib import Path

MASK = "Page protégée · AELIOS"
FR = {
    "This page is encrypted. Enter the password to view its content.":
        "Contenu protégé. Saisis le mot de passe pour l’afficher.",
    'placeholder="Password"': 'placeholder="Mot de passe"',
    ">Unlock<": ">Ouvrir<",
    '"Unlock"': '"Ouvrir"',
    '"Decrypting\\u2026"': '"Déchiffrement\\u2026"',
    "Incorrect password. Please try again.": "Mot de passe incorrect. Réessaie.",
}

site = Path(sys.argv[1])
count = 0
for page in site.rglob("*.html"):
    text = page.read_text(encoding="utf-8")
    if "data-encrypted=" not in text:
        continue
    new = re.sub(r"<title>.*?</title>", f"<title>{MASK}</title>", text, count=1, flags=re.S)
    new = re.sub(r'(<meta (?:property="og:title"|name="twitter:title"|property="og:image:alt") content=")[^"]*(")', rf"\g<1>{MASK}\g<2>", new)
    if new != text:
        page.write_text(new, encoding="utf-8")
        count += 1
print(f"Titres masqués sur {count} pages chiffrées.")

translated = 0
for js in list(site.rglob("*.js")) + list(site.rglob("*.html")):
    text = js.read_text(encoding="utf-8", errors="replace")
    if "encrypted-page" not in text:
        continue
    new = text
    for en, fr in FR.items():
        new = new.replace(en, fr)
    if new != text:
        js.write_text(new, encoding="utf-8")
        translated += 1
if translated == 0:
    print("ATTENTION : écran de mot de passe non traduit (le module a peut-être changé).")
else:
    print(f"Écran de mot de passe traduit en français ({translated} fichier(s)).")

# Mémoire propre à ce site (voir point 3 plus haut). Les clés d'origine restent au site Grimoire.
STORAGE = {
    '"encrypted-pages-passwords"': '"encrypted-pages-passwords:site-aelios"',
    '"encrypted-pages:decryptedShadowEntries"': '"encrypted-pages:decryptedShadowEntries:site-aelios"',
}
isolated = 0
for f in site.rglob("*.js"):
    text = f.read_text(encoding="utf-8", errors="replace")
    new = text
    for old, mine in STORAGE.items():
        new = new.replace(old, mine)
    if new != text:
        f.write_text(new, encoding="utf-8")
    if all(mine in new for mine in STORAGE.values()):
        isolated += 1
if any("data-encrypted=" in p.read_text(encoding="utf-8") for p in site.rglob("*.html")) and not isolated:
    sys.exit("ERREUR : clés de mémoire du module encrypted-pages introuvables (module modifié ?). "
             "Sans isolement, les sites protégés se mélangent (erreurs 404).")
print(f"Mémoire du module de mot de passe isolée pour ce site ({isolated} fichier(s)).")
