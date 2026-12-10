# Reconnaissance faciale (Python, plusieurs personnes)

Un projet Python qui apprend les visages d'un dossier d'images, puis les reconnait
**en direct** : webcam, fichier video ou simple photo. Plusieurs personnes sont
detectees et nommees **en meme temps** dans la meme image.

Tout tourne sur le processeur, sans GPU, sans compilation, sans modele a telecharger :
seulement OpenCV.

Exemple de sortie de `enroll.py` :

```text
Lecture de 6 image(s) dans imgs

  [OK] Personne1/01.jpg                         -> Personne1
  [OK] Personne1/02.jpg                         -> Personne1
  [X]  Personne2/02.jpg                         aucun visage detecte
  [OK] Personne2/01.jpg                         -> Personne2

Modele ecrit dans modele/ (modele.yml et noms.json)
Personnes connues :
  1. Personne1            2 photo(s)
  2. Personne2            1 photo(s)  <- peu de photos, ajoute-en 5 a 10
```

## Ce que fait le projet

- `enroll.py` lit le dossier `imgs/`, detecte un visage par photo, et entraine un modele.
- `recognize.py` detecte **tous** les visages de l'image et donne un nom a chacun
  (`Inconnu` si la personne n'est pas dans `imgs/`).

Technique : detection par cascade de Haar (fournie avec OpenCV) et reconnaissance
par **LBPH** (`cv2.face`), un algorithme classique, leger et rapide sur CPU.

## Ce qu'il faut

- Windows 10/11, Python 3.9 a 3.12 (teste avec 3.10 et OpenCV 5)
- Une webcam, **ou** un fichier video, **ou** juste des photos
- Environ 250 Mo d'espace pour OpenCV

## Installation (2 minutes)

Dans un terminal, dans le dossier du projet :

```bat
py -m venv venv
venv\Scripts\activate
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
```

Sous PowerShell, si `venv\Scripts\activate` est bloque, lance une fois :

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## 1. Ranger les photos

Deux facons, au choix :

```
imgs/
  Personne1/          <- un sous-dossier par personne
    01.jpg
    02.jpg
  Personne2/
    01.jpg
    02.jpg
```

```
imgs/
  Personne1_01.jpg    <- a plat : le nom avant le premier _ ou -
  Personne2_01.jpg
```

5 a 10 photos par personne : visage de face, lumiere normale, sans lunettes de
soleil ni casquette, plusieurs expressions. Plusieurs personnes en meme temps
sur une photo ne genent pas : la plus grande est gardee.

Tes photos et le modele entraine restent sur ton disque : le `.gitignore` du
projet les exclut, pour ne jamais publier de visages ni de donnees biometriques.

## 2. Entrainer le modele

```bat
python enroll.py
```

Le script affiche photo par photo ce qu'il a trouve, ignore les images sans visage,
et ecrit le modele dans `modele/`. Relance cette commande chaque fois que tu ajoutes
une personne ou des photos.

## 3. Reconnaitre

```bat
python recognize.py                          :: webcam
python recognize.py --source video.mp4       :: une video
python recognize.py --source photo.jpg       :: une photo
python recognize.py --camera 1               :: deuxieme camera
```

Touches dans la fenetre : `Q` ou `Echap` pour quitter, `S` pour enregistrer une capture.

Options utiles :

| Option | Effet |
| --- | --- |
| `--seuil 70` | distance LBPH maximale pour accepter un nom. Plus bas = plus severe, plus haut = plus tolerant |
| `--largeur 960` | reduit l'image avant analyse : plus rapide si la webcam est en 1080p |
| `--taille-min 60` | ignore les visages plus petits que ca (en pixels) |
| `--score` | affiche aussi le pourcentage de certitude |
| `--inconnus` | enregistre la photo des visages non reconnus dans `sorties/` |
| `--enregistrer-video sortie.mp4` | ecrit la video annotee |
| `--sans-fenetre` | aucune fenetre (utile pour traiter une video en lot) |
| `--debug` | affiche les distances LBPH dans la console |

Exemple pour traiter une video et garder le resultat :

```bat
python recognize.py --source rue.mp4 --sans-fenetre --enregistrer-video resultat.mp4 --inconnus
```

## Regler quand ca se trompe

- **Il confond deux personnes** : baisse `--seuil` (par exemple 55), et ajoute des photos
  des deux personnes, surtout avec des expressions differentes.
- **Il dit `Inconnu` pour une personne connue** : monte `--seuil` (par exemple 85) et
  verifie que les photos d'enrolement ressemblent aux conditions reelles (lumiere, angle).
- **Aucun visage detecte** : la photo est trop sombre, de profil, ou le visage est petit.
  Essaie `--taille-min 40` et `--voisins 4`.
- **C'est lent** : ajoute `--largeur 800`. La detection coute cher en pleine resolution.

## Limites (a savoir)

- LBPH compare des motifs de texture : il est sensible a l'eclairage et a l'angle.
  C'est parfait pour un projet, pas pour de la securite reelle.
- Ce n'est pas un systeme de securite : une photo imprimee peut tromper le modele.
- Une personne doit avoir au moins une photo, mais 5 a 10 donnent de bien meilleurs resultats.
- Si tu veux plus de precision plus tard, la meme structure de code marche avec
  `face_recognition` (dlib) ou DeepFace, mais l'installation Windows est beaucoup plus lourde.

## Structure du projet

```
face-recognition/
  enroll.py          entrainement depuis imgs/
  recognize.py       reconnaissance webcam / video / photo
  lib_visage.py      fonctions partagees (detection, modele, suivi des noms)
  requirements.txt
  GUIDE.md           installation pas a pas, expliquee
  imgs/              tes photos (non versionne)
  modele/            modele entraine (cree par enroll.py, non versionne)
  sorties/           captures et videos annotees (non versionne)
```

## Depannage

- **`module cv2.face has no attribute ...`** : tu as installe `opencv-python`.
  Desinstalle-le et installe `opencv-contrib-python` (c'est dans `requirements.txt`).
- **La camera ne s'ouvre pas** : une autre application l'utilise (Teams, Zoom,
  navigateur). Ferme-la, ou essaie `--camera 1`.
- **`py` n'est pas reconnu** : utilise `python` a la place, ou reinstalle Python en
  cochant "Add Python to PATH".
