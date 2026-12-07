#!/usr/bin/env python3
"""Résultats attendus du test sur les notes d'EXEMPLE (tests/exemple).
Usage : python3 tests/check_exemple.py <site construit> <manifeste.json> <dossier content>
"""
import json
import sys
from pathlib import Path

site, manifest_path, content = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
m = json.loads(manifest_path.read_text(encoding="utf-8"))
errors = []

expected = {
    "AELIOS/AELIOS.md", "AELIOS/Carte exemple.canvas",
    "Journal/2026-01-03__AELIOS__premier-essai-exemple__PROGRESS.md",
    "Journal/2026-01-05_0930__AELIOS__choix-moteur-exemple__DECISION.md",
    "Mémoire/ETAT_EXEMPLE_CURRENT.md", "Archives/Ancienne note exemple.md",
    "Audits/AELIOS_GEMINI_QA_exemple.md", "Système/AGENTS.md",
}
if set(m["published"]) != expected:
    errors.append(f"Notes publiées inattendues : {sorted(set(m['published']) ^ expected)}")
if m["journal_entries"] != 2 or m["decisions"] != 1:
    errors.append(f"Journal/décisions : {m['journal_entries']}/{m['decisions']} au lieu de 2/1")

# Rien d'exclu ni de privé dans le contenu préparé (avant même le chiffrement)
forbidden = ["Cette phrase exclue", "Liste inventée", "Idée brute", "Gabarit vide",
             "Passage personnel inventé", "<!--SR:", "[[Note brouillon inbox", "00_Inbox"]
for f in content.rglob("*"):
    if f.is_file():
        text = f.read_text(encoding="utf-8", errors="replace")
        for w in forbidden:
            if w in text:
                errors.append(f"« {w} » trouvé dans {f.relative_to(content)}")
for gen in ("index.md", "Chronologie.md", "Decisions.md"):
    if not (content / gen).exists():
        errors.append(f"Page générée absente : {gen}")
home = (content / "index.md").read_text(encoding="utf-8")
if "ETAT_EXEMPLE_CURRENT" not in home or "Carte exemple.canvas" not in home:
    errors.append("Accueil : état actuel ou carte manquant")
if "Zephyrin est retenu" not in (content / "Decisions.md").read_text(encoding="utf-8"):
    errors.append("Décisions : résumé (bloc SUMMARY) manquant")

# Site construit : tout chiffré, phrase témoin illisible, écran de mot de passe en français
all_text = "".join(p.read_text(encoding="utf-8", errors="replace") for p in site.rglob("*") if p.suffix in {".html", ".js", ".json"})
if "perroquet turquoise" in all_text:
    errors.append("Phrase témoin lisible en clair dans le site")
if "Saisis le mot de passe" not in all_text or "This page is encrypted" in all_text:
    errors.append("Écran de mot de passe non traduit")
if ('"encrypted-pages:decryptedShadowEntries:site-aelios"' not in all_text
        or '"encrypted-pages:decryptedShadowEntries"' in all_text):
    errors.append("Mémoire du module de mot de passe partagée avec les autres sites (risque d'erreurs 404)")
enc = sum(1 for p in site.rglob("*.html") if "data-encrypted=" in p.read_text(encoding="utf-8", errors="replace"))
if enc < 11:
    errors.append(f"{enc} pages chiffrées au lieu d'au moins 11")

if errors:
    print("❌ Test sur les notes d'exemple : échec")
    for e in errors:
        print("  - " + e)
    sys.exit(1)
print(f"✅ Test sur les notes d'exemple réussi ({enc} pages chiffrées, 8 éléments publiés, exclusions respectées).")
