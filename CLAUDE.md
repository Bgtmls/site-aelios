# CLAUDE.md — site-aelios

Conventions pour les sessions qui travaillent sur ce dépôt. À lire avant toute modification.

## Contexte
- Propriétaire : Tom. Il utilise **uniquement** une tablette Android et un smartphone : pas d'ordinateur, pas de terminal.
  Tout doit fonctionner via GitHub (Actions, Pages) et l'interface web. Réponses en **français**, termes techniques expliqués simplement.
- Ce dépôt est **public** (obligatoire pour GitHub Pages gratuit). Il ne contient **aucune vraie note** :
  uniquement le code du site et des notes d'exemple inventées (`tests/exemple`).
- Les notes viennent du dépôt **privé** `Bgtmls/coffre-etude-magie` (coffre Obsidian synchronisé par l'extension Fit).
- Site publié : https://bgtmls.github.io/site-aelios/ — **chaque page est chiffrée** (AES-256-GCM) avec le mot de passe
  du secret `AELIOS_PASSWORD`. Sans lui, on ne voit qu'un écran « Contenu protégé ».
- Projet voisin, même principe sans chiffrement : `Bgtmls/site-etude-magie`.
  **Ne jamais le modifier (code, réglages, secrets, robot `mettre-a-jour-le-site.yml` du coffre) sans l'accord explicite de Tom.**

## Ce qui est publié (chiffré) — `SOURCES` dans scripts/prepare.py
| Dossier du coffre | Section du site |
|---|---|
| `10_Projets/AELIOS/Journal/` | Journal |
| `10_Projets/AELIOS/` (hubs, canvas) | AELIOS |
| `90_Memoire/` | Mémoire |
| `40_Archives/` | Archives |
| `30_Ressources/AELIOS_GEMINI_QA_*.md` | Audits |
| `99_Systeme/AGENTS.md` | Système |

**Jamais publié** : `99_Systeme/Inventaires/`, `Templates/`, `00_Inbox/`, `05_Triage/`, `Etude magie/`, le reste de
`30_Ressources/`, `.obsidian/`, `.github/`, tout dossier caché, `_fit/`, les images et fichiers `.base`, les notes
`publier: false`, les sections « Privé » / « Mes résultats », les commentaires `<!--SR:...-->`.
Un canvas vide (`{}`) est ignoré. Un lien vers une note non publiée devient du texte simple.

## Chaîne de construction — `.github/workflows/deploy.yml`
Déclenchée toutes les 6 h, par « Run workflow », à chaque push sur `main`, et par le robot
`mettre-a-jour-site-aelios.yml` du coffre (secret `SITE_DISPATCH_TOKEN` côté coffre).
1. Vérifie les secrets `COFFRE_TOKEN` (lecture seule du coffre) et `AELIOS_PASSWORD` (≥ 12 caractères).
2. Checkout « sparse » des 5 dossiers du coffre ; `scripts/prepare.py coffre content manifest.json` filtre,
   met le titre `# …` **dans** le corps (donc dans la zone chiffrée), ajoute `password:` à chaque note et génère
   `index.md` (centre de contrôle), `Chronologie.md`, `Decisions.md`.
3. `quartz-community/action@v1`, **Quartz 5.4.2** + module `encrypted-pages` (`unlistWhenEncrypted: true` :
   les pages chiffrées n'apparaissent ni dans la recherche, ni dans le graphe, ni dans l'explorateur avant déverrouillage).
4. `scripts/mask_titles.py` : remplace `<title>`/og:title/twitter:title par « Page protégée · AELIOS » et traduit
   l'écran de mot de passe (textes anglais écrits en dur dans le module) ; puis `node --check` sur les scripts.
5. `scripts/verify.py` (garde-fou) bloque la publication si : mot de passe présent dans un fichier, page de contenu
   non chiffrée, extrait de note lisible en clair (titres, phrases, textes de canvas), adresse d'une page chiffrée
   listée ailleurs, fichier source ou image publié.
6. Publication GitHub Pages.

## Choix techniques importants (ne pas défaire sans raison)
- Modules désactivés car ils écrivent le titre **hors** de la zone chiffrée : `article-title`, `breadcrumbs`,
  `table-of-contents`, `note-properties`, `og-image`, `folder-page` (listait les canvas). `tag-list` aussi.
- Le mot de passe n'est **jamais** écrit dans ce dépôt ni dans les journaux (GitHub masque les secrets) ;
  le dossier `content/` (notes en clair) est supprimé après le garde-fou et n'est jamais publié.
- Textes de traduction dans `mask_titles.py` : **pas d'apostrophe droite `'`** (elle casserait le script JS) →
  utiliser `’`. `node --check` le détecte.
- `enableSPA: true` : navigation sans rechargement ; le mot de passe reste en mémoire de l'onglet (sessionStorage)
  jusqu'à sa fermeture.
- `latex`, `cname` désactivés ; `analytics: null` ; `contentIndex` sans sitemap ni RSS.
- Construction locale **hors du dépôt** (Quartz ignore les fichiers du `.gitignore`).

## Structure
```
.github/workflows/deploy.yml   construction + chiffrement + publication (vraies notes)
.github/workflows/tester.yml   test sans publication sur tests/exemple (mot de passe de test PUBLIC)
tests/exemple/                 mini-coffre inventé (inclus, exclus, privé, canvas)
tests/check_exemple.py         résultats attendus du test
quartz.config.yaml             réglages Quartz (thème « centre de contrôle » bleu nuit / cyan)
quartz/styles/custom.scss      badges de type, tuiles, chronologie, écran de mot de passe
quartz/static/                 icône et image de partage (créations originales)
scripts/prepare.py             filtrage, titres, badges, pages générées, manifeste
scripts/mask_titles.py         finitions après construction
scripts/verify.py              garde-fou
scripts/build-local.sh         construction locale identique à l'Action
GUIDE-TOM.md                   mode d'emploi pour Tom
```

## Types (badges, classe CSS `type-…`)
`decision` Décision, `progress` Avancée, `evidence` Preuve, `idea` Idée, `insight` Constat, `question` Question,
`observed` Observation, `closeout` Clôture, `reference` Référence, `audit` Audit, `navigation` Navigation ; autre → neutre.
Entrées de journal : `AAAA-MM-JJ[_HHMM]__PROJET__sujet__TYPE.md` (date, heure, projet, type tirés du nom).
Résumé des décisions : bloc `SUMMARY`. Notes « état actuel » : nom contenant `CURRENT`.

## Ajouter un dossier ou une fonction
1. Nouveau dossier publié → `SOURCES` dans `prepare.py` + ligne `sparse-checkout` dans `deploy.yml` + cas dans
   `tests/exemple` et `tests/check_exemple.py` + tableau ci-dessus + GUIDE-TOM.md.
2. Tout nouveau module Quartz : vérifier qu'il n'écrit pas de texte de note hors de la zone chiffrée (le garde-fou le dira).
3. Tester : `AELIOS_PASSWORD=<mot de test> BUILD_DIR=<dossier hors dépôt> scripts/build-local.sh <Quartz 5.4.2 après npm ci> <racine du coffre>`
   → garde-fou ✅, puis navigateur à 390 px (clair/sombre) : verrou, mauvais mot de passe refusé, déverrouillage, navigation.

## Plusieurs sites protégés sur bgtmls.github.io
Les sites Grimoire, Luna et AELIOS partagent la même adresse de base, donc la même mémoire d’onglet du navigateur.
Le script de finitions renomme les clés `sessionStorage` du module encrypted-pages avec le suffixe `:site-aelios`
(sinon un site affiche les pages de l’autre → erreurs 404). Le test vérifie ce suffixe : ne pas le retirer.
