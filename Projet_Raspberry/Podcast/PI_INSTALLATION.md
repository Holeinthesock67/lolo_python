# Réinstaller le Raspberry Pi des podcasts (carte SD HS, nouveau Pi)

Ce fichier décrit tout ce qui n'est PAS dans le code : système, outils, environnements Python,
accès Drive, cron. Avec lui et ce dépôt, le Pi se refait en une heure.
Aucun secret ici : mots de passe, jetons et clés restent sur le Pi (ou dans ton gestionnaire de mots de passe).

## 1. Matériel et système

- Raspberry Pi 3, Raspberry Pi OS (Bookworm ou plus récent), utilisateur personnel (noté `<utilisateur>` dans ce document), nom d'hôte `coachpi`.
- Fuseau horaire Paris, indispensable car le cron raisonne en heure locale :
  `sudo timedatectl set-timezone Europe/Paris`
- Wifi : `sudo nmcli device wifi connect "NOM_DU_WIFI" password "MOT_DE_PASSE"` (ou l'interface graphique).
  Après un changement de mot de passe wifi, le Pi est injoignable : le brancher en Ethernet ou y mettre un écran.
- SSH activé : `sudo raspi-config` → Interface Options → SSH.

## 2. Paquets système

```bash
sudo apt update
sudo apt install -y git ffmpeg rclone python3-venv python3-pip util-linux
```
`flock` (verrou du cron) vient de `util-linux`. `ffmpeg` assemble les MP3.

## 3. Le code

Le dépôt est cloné dans `~/lolo_python` (copie en lecture seule : `update_code.sh` fait `git reset --hard origin/main`,
donc ne rien modifier à la main dans ce dossier).

```bash
cd ~
git clone https://github.com/Holeinthesock67/lolo_python.git
```
Le dépôt est privé : le Pi s'y connecte avec la méthode d'authentification GitHub déjà en place
(jeton personnel ou clé de déploiement en lecture seule). **À noter ici lors de la prochaine installation :**
laquelle, et où est stocké le jeton.

Déployer les programmes du podcast dans `~/veille` :
```bash
mkdir -p ~/veille
bash ~/lolo_python/Projet_Raspberry/update_code.sh
```
Le script teste chaque programme avant de le remplacer et ne touche jamais aux données.
`update_code.sh check` montre ce qui changerait sans rien modifier.

## 4. Environnements Python

Deux environnements séparés (les voix Piper et yt-dlp n'aiment pas cohabiter) :

```bash
python3 -m venv ~/veille-env
~/veille-env/bin/pip install feedparser beautifulsoup4 yt-dlp openpyxl

python3 -m venv ~/piper-env
~/piper-env/bin/pip install piper-tts edge-tts openpyxl
```
- `~/veille-env` : `veille.py` (collecte et compilation).
- `~/piper-env` : `podcast.py` (voix edge-tts, Piper en secours).

Voix Piper de secours dans `~/piper-voices/` : `fr_FR-siwis-medium` (voix A) et `fr_FR-tom-medium` (voix B),
chacune en deux fichiers `.onnx` et `.onnx.json`. Elles se téléchargent depuis le dépôt de voix Piper
(`python -m piper.download_voices <nom>` selon la version de piper-tts ; sinon télécharger les fichiers à la main).
Elles ne servent qu'après 3 passages ratés d'edge-tts.

## 5. Accès au Drive (rclone)

Deux « remotes » dans `~/.config/rclone/rclone.conf` :

| Remote | Usage | Réglages importants |
|---|---|---|
| `podcast:` | podcasts | type `drive`, `scope = drive`, `root_folder_id = 1K2xwn7U5MN-irF0ZSy3o6cTHKBkRhIOi` (dossier **Podcasts**) |
| `gdrive:` | synchro Garmin (sans rapport) | type `drive`, `scope = drive.file` |

Le Pi n'a pas de navigateur : pour autoriser un remote, lancer `rclone authorize "drive"` sur un PC
(Windows : `rclone` installé), se connecter à Google, puis coller le résultat dans `rclone config` sur le Pi.
Piège connu : ne pas lancer `rclone config update` sur le Pi (il relance l'autorisation) ; modifier le fichier
`rclone.conf` directement. Sauvegarde du fichier : le garder dans ton gestionnaire de mots de passe, il contient des jetons.

Test : `rclone lsd podcast:` doit lister `Podcast IA`, `Podcast Crypto`, `Episodes`…

## 6. Le cron (`crontab -e`)

Toutes les heures sont en heure de Paris.

```
15 7 * * * cd ~/garmin_coach && { .venv/bin/python coach.py sync; rclone copy export "gdrive:Coach - Garmin export" -v; } >> data/sync.log 2>&1
5 7 * * * bash ~/lolo_python/Projet_Raspberry/update_code.sh >> ~/update_code.log 2>&1
15 8 * * *  ~/veille-env/bin/python ~/veille/veille.py collect >> ~/podcast-data/veille.log 2>&1
15 9 * * *  ~/veille-env/bin/python ~/veille/veille.py build-week >> ~/podcast-data/veille.log 2>&1
35 9-21 * * *  ~/veille-env/bin/python ~/veille/veille.py upload >> ~/podcast-data/veille.log 2>&1
30 10-22 * * *  flock -n /tmp/podcast.lock timeout -k 30 3h ~/piper-env/bin/python ~/veille/podcast.py >> ~/podcast-data/podcast.log 2>&1
40 9-20 * * *  flock -n /tmp/ecriture.lock ~/veille-env/bin/python ~/veille/ecriture.py >> ~/podcast-data/ecriture.log 2>&1
45 10 * * 0  ~/veille-env/bin/pip install -q -U yt-dlp >> ~/podcast-data/veille.log 2>&1
```
Attention à `~/` (avec la barre) dans les redirections : `~podcast-data` sans barre ne marche pas.
La ligne `ecriture.py` n'est à ajouter que si l'écriture des scripts passe à Gemini (section 10).
La première ligne est la synchro Garmin (autre projet, dossier `Projet_Raspberry/Sport`).

Rôle de chaque ligne : voir `README.md` (chaîne de production). `timeout 3h` empêche un passage bloqué de garder le verrou.

## 7. Données

`~/podcast-data/<identifiant de l'émission>/` (créé automatiquement) : `daily/`, `weekly/`, `scripts/`, `episodes/`, `work/`.
Journaux : `~/podcast-data/veille.log` et `~/podcast-data/podcast.log`. État publié : `~/podcast-data/etat_du_pi.md`
(copie sur le Drive dans `Podcasts/etat_du_pi.md`).
Copie de secours du Sheet : `~/podcast-data/configuration.xlsx`.
Tout cela se reconstruit : le Drive garde les sources, les scripts et les MP3 ; seules les collectes quotidiennes
du Pi sont perdues (elles repartent à zéro, sans gravité).

## 8. Vérifier que tout marche

```bash
~/veille-env/bin/python ~/veille/veille.py check          # Sheet et toutes les sources
~/piper-env/bin/python ~/veille/podcast.py --test         # ouverture du dernier script seulement
cat ~/podcast-data/etat_du_pi.md                          # alertes du dernier passage
crontab -l                                                # les 7 lignes ci-dessus
```

## 9. Ce qui ne vit pas sur le Pi

- Le **Google Sheet « Configuration podcasts »** (`1ZyEsoMNFtplLW5rgMwDsVHTmUF54CESJ-WAhivaVz0U`) : émissions, sources, consignes.
- L'**écriture des scripts** : tâche planifiée Claude de 9 h 52 avec le skill `podcast-ecriture`
  (copie du skill : `SKILL_podcast-ecriture.md`). Le skill enregistré dans Claude fait foi.
- Les dossiers du **Drive** (`Podcasts/…`).

## 10. Écriture des scripts par Gemini (remplace la tâche planifiée Claude)

`ecriture.py` fait sur le Pi ce que faisait Claude à 9 h 52 : il envoie à l'API Gemini les consignes
(`PROMPT_ecriture.md`), les caractéristiques de l'émission du Sheet, le début des scripts précédents et la
source de la semaine, contrôle le script reçu (format, sections, longueur, règles d'écriture), demande
jusqu'à 2 corrections, puis le dépose sur le Drive.

1. Créer une clé sur <https://aistudio.google.com/apikey> (compte Google).
2. Sur le Pi, créer `~/.ecriture.env` (jamais sur GitHub) puis `chmod 600 ~/.ecriture.env` :
   ```
   GEMINI_API_KEY=AIza...
   GEMINI_MODEL=gemini-3.8-flash
   MODE=test
   AUDITEUR_PRENOM=...      # facultatif : prénom de l'auditeur, salué à l'ouverture
   ```
   Modèle : voir les noms à jour sur <https://ai.google.dev/gemini-api/docs/models>.
3. Essai à blanc (affiche le message sans appeler Gemini) :
   `~/veille-env/bin/python ~/veille/ecriture.py --emission crypto --dry-run`
4. Écriture réelle d'une émission : `~/veille-env/bin/python ~/veille/ecriture.py --emission crypto --force`
5. Le cron `40 9-20 * * *` (voir section 6) relance chaque heure : sans effet si le script de la semaine
   est déjà fait ; il se rattrape tout seul après un échec.

**Mode `test` (défaut)** : le script va dans `<dossier>/scripts_gemini` du Drive, que `podcast.py` ignore.
On le compare à celui de Claude (`scripts`) pendant une semaine.
**Mode `live`** : mettre `MODE=live` dans `~/.ecriture.env`. Le script va dans `<dossier>/scripts` et devient l'épisode ;
désactiver alors la tâche planifiée de Claude, sinon les deux écriraient (le Pi prend la dernière version).
Journal : `~/podcast-data/ecriture.log`. Alertes : `etat_du_pi.md`, rubrique `ecriture`.
Un script refusé après 3 essais n'est pas déposé : il est gardé dans `~/podcast-data/<id>/ecriture/<mode>/AAAA-Wss_rejete.txt`.
