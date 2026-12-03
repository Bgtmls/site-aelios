# Guide de Tom — le site protégé « AELIOS »

Adresse du site : **https://bgtmls.github.io/site-aelios/**

Comment ça marche, en une phrase : un **robot de GitHub** (une « GitHub Action » : un programme qui tourne tout seul
sur les ordinateurs de GitHub) lit les dossiers AELIOS de ton coffre privé, enlève ce qui doit rester privé,
**chiffre chaque page** avec ton mot de passe, vérifie que rien n'est lisible sans lui, puis publie le site.

**Chiffrer**, c'est transformer un texte en charabia illisible qu'on ne peut retransformer qu'avec la bonne clé.
Comme un coffre à combinaison posé sur la place publique : tout le monde peut voir le coffre, personne ne peut lire
ce qu'il y a dedans sans la combinaison.

> 💡 Sur tablette ou téléphone, certains menus de github.com n'apparaissent qu'en **version ordinateur** :
> dans le navigateur, menu **⋮** → coche **« Version pour ordinateur »** (Chrome) ou **« Site pour ordinateur »** (Samsung Internet).

---

## Mise en route (une seule fois)

### Étape 1 — Rendre public le dépôt **site-aelios** (et lui seul)
Pourquoi : GitHub Pages gratuit exige un dépôt public. Ce dépôt ne contient **que du code** et des notes inventées.
⚠️ Vérifie bien le nom en haut de la page : **site-aelios**. Ton **coffre** (`coffre-etude-magie`) doit rester **privé**.
1. Ouvre https://github.com/Bgtmls/site-aelios/settings
2. Tout en bas, zone rouge **Danger Zone** → **Change visibility** → **Change to public** → confirme.

✅ Attendu : « Public » à côté du nom **site-aelios**.

### Étape 2 — Jeton de lecture du coffre → secret `COFFRE_TOKEN`
Un **jeton** est un mot de passe spécial limité à ce qu'on lui autorise (ici : **lire** le coffre, rien d'autre).
Un **secret** est le coffre-fort de GitHub où le robot le prend sans que personne ne le voie.

**A. Créer le jeton**
1. Ouvre https://github.com/settings/personal-access-tokens/new
2. **Token name** : `site-aelios - lecture coffre`
3. **Expiration** : **Custom**, une date dans 1 an (note-la dans ton agenda).
4. **Repository access** : **Only select repositories** → **coffre-etude-magie**.
5. **Permissions** → **Repository permissions** → **Contents** → **Read-only**. Rien d'autre.
6. **Generate token** → **copie** le jeton (`github_pat_…`) : il ne sera plus jamais affiché.

**B. Le ranger**
1. Ouvre https://github.com/Bgtmls/site-aelios/settings/secrets/actions → **New repository secret**.
2. **Name** : `COFFRE_TOKEN` · **Secret** : colle le jeton → **Add secret**.

### Étape 3 — Choisir le mot de passe du site → secret `AELIOS_PASSWORD`
Utilise une **phrase de passe** : 5 mots pris **au hasard**, reliés par des tirets.
Exemple de forme (ne prends pas celui-ci) : `cerise-tunnel-orage-piano-lagune`.
Pourquoi 5 mots au hasard : facile à taper sur téléphone, très difficile à deviner, même par un ordinateur qui
essaierait des milliards de combinaisons. Astuce pour le hasard : ouvre un livre à 5 pages au hasard et prends
le premier nom de chaque page.
1. Enregistre-la d'abord dans ton gestionnaire de mots de passe (Samsung Pass ou Google).
2. Ouvre https://github.com/Bgtmls/site-aelios/settings/secrets/actions → **New repository secret**.
3. **Name** : `AELIOS_PASSWORD` · **Secret** : ta phrase de passe → **Add secret**.

✅ Attendu : `COFFRE_TOKEN` et `AELIOS_PASSWORD` dans la liste « Repository secrets ».

### Étape 4 — Activer GitHub Pages
1. Ouvre https://github.com/Bgtmls/site-aelios/settings/pages
2. **Build and deployment** → **Source** : **GitHub Actions**.

### Étape 5 — Première construction
1. Ouvre https://github.com/Bgtmls/site-aelios/actions
2. À gauche : **Construire et publier le site AELIOS** → **Run workflow** → **Run workflow** (vert).
3. Attends 2 à 4 minutes : **coche verte** ✅ = publié.
4. Ouvre https://bgtmls.github.io/site-aelios/ → écran « Contenu protégé » → tape ta phrase de passe → **Ouvrir**.

ℹ️ Une première ligne avec une **croix rouge** ❌ (lancée avant que les secrets existent) peut être ignorée.

### Étape bonus — Mise à jour immédiate après une synchro Fit
Tu as déjà le jeton **« coffre - déclencher le site »** (créé pour le Grimoire). On lui ajoute ce nouveau site :
1. Ouvre https://github.com/settings/personal-access-tokens → clique sur ce jeton → **Edit**.
2. **Repository access** → ajoute **site-aelios** (garde site-etude-magie).
3. Vérifie **Permissions** → **Actions** : **Read and write** → **Update**.
   (Le jeton garde la même valeur : rien à changer dans le coffre.)
4. Accepte la **demande de fusion** (« pull request » : proposition de modification) du robot
   `mettre-a-jour-site-aelios.yml` dans ton coffre (lien donné par Claude).

---

## Au quotidien
- Le site se met à jour **tout seul** : toutes les 6 h, et quelques minutes après une synchro Fit qui touche AELIOS
  (si l'étape bonus est faite). Bouton manuel : étape 5.
- Le mot de passe est demandé **une fois par onglet** ; il est oublié quand tu fermes l'onglet.
- La recherche, le graphe et le menu n'affichent les notes **qu'après** déverrouillage.

## Changer le mot de passe (oublié ou partagé par erreur)
1. https://github.com/Bgtmls/site-aelios/settings/secrets/actions → **AELIOS_PASSWORD** → ✏️ → nouvelle phrase → **Update secret**.
2. Relance la construction (étape 5). L'ancien mot de passe ne marche plus.

## Ce qui est protégé, et les limites honnêtes
- ✅ Tout le texte des notes, leurs titres, le journal, les décisions, la carte (canvas) : chiffrés.
- ✅ Avant chaque publication, un **garde-fou** vérifie qu'aucun extrait n'est lisible en clair. S'il trouve un
  problème, **rien n'est publié** (croix rouge) et l'ancien site reste en ligne.
- ⚠️ L'**adresse** d'une page contient le nom du fichier (ex. `…/journal/2026-11-23_…`). Elle n'est listée nulle part,
  mais si tu partages un lien, ce nom se voit (pas le contenu).
- ⚠️ La solidité dépend du mot de passe : une phrase de 5 mots au hasard est très solide ; un mot simple ne l'est pas.
- ❌ Jamais publiés : `00_Inbox`, `05_Triage`, `Templates`, `99_Systeme/Inventaires`, les autres ressources, `Etude magie`,
  les images, les sections « Privé ».

## En cas de croix rouge ❌
Ouvre la ligne rouge dans **Actions** → la première étape en rouge explique :
- « Jeton manquant » ou « Mot de passe manquant » → refais l'étape 2 ou 3 (nom exact, en majuscules).
- « Bad credentials » / « Not Found » à la récupération du coffre → jeton expiré ou mal réglé : refais l'étape 2.
- « publication bloquée » (garde-fou) → une nouvelle note contient quelque chose que le site ne sait pas encore
  protéger : demande à Claude en copiant le message.
