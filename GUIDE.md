# Guide d'installation, pas a pas

Objectif : faire tourner la reconnaissance faciale sur ton PC, de zero a la webcam.

## Etape 1 - Installer Python

1. Va sur <https://www.python.org/downloads/windows/> et prends Python 3.11 ou 3.12.
2. Lance l'installateur et **coche "Add python.exe to PATH"** en bas de la premiere fenetre.
3. Clique "Install Now", puis "Close".

Verification : ouvre l'invite de commandes (`Win + R`, tape `cmd`, Entree) et tape :

```bat
py --version
```

Tu dois voir `Python 3.11.x` (ou 3.12.x). Si Windows ouvre le Microsoft Store,
c'est que Python n'est pas installe : refais l'etape 1.

## Etape 2 - Ouvrir un terminal dans le dossier du projet

1. Ouvre le dossier `face-recognition` dans l'Explorateur.
2. Clique dans la barre d'adresse, efface le chemin, tape `cmd` et Entree.
   (Ou : `Shift + clic droit` dans le dossier, puis "Ouvrir PowerShell ici".)

## Etape 3 - Creer un environnement virtuel

```bat
py -m venv venv
venv\Scripts\activate
```

Le prompt affiche maintenant `(venv)` au debut. C'est normal : les paquets seront
installes dans le projet, pas dans tout Windows.

Sous PowerShell, si tu vois une erreur de strategie d'execution :

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

puis relance `venv\Scripts\activate`.

## Etape 4 - Installer les dependances

```bat
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
```

Compte 1 a 3 minutes. A la fin tu dois voir `Successfully installed numpy-... opencv-contrib-python-...`.

Verification rapide :

```bat
python -c "import cv2; print(cv2.__version__, hasattr(cv2, 'face'))"
```

Tu dois voir une version puis `True`. Si tu vois `False`, tu as installe
`opencv-python` au lieu de `opencv-contrib-python` :

```bat
py -m pip uninstall opencv-python
py -m pip install opencv-contrib-python
```

## Etape 5 - Mettre tes photos

Cree un sous-dossier par personne dans `imgs/` :

```
imgs\Personne1\01.jpg
imgs\Personne1\02.jpg
imgs\Personne2\01.jpg
imgs\Personne2\02.jpg
```

Le nom du sous-dossier est le nom affiche. Prends 5 a 10 photos par personne,
de face, avec une lumiere normale. Une photo de groupe ne sert a rien ici.

## Etape 6 - Entrainer

```bat
python enroll.py
```

Tu dois voir une ligne `[OK]` par photo, puis la liste des personnes connues.
Si une photo donne `aucun visage detecte`, change-la (plus claire, plus de face).

## Etape 7 - Lancer la webcam

```bat
python recognize.py
```

Une fenetre s'ouvre : chaque visage a un cadre colore et son nom. Les personnes
inconnues sont marquees `Inconnu`. `Q` pour quitter.

Si la fenetre ne s'ouvre pas, teste d'abord sur une photo :

```bat
python recognize.py --source imgs\Personne1\01.jpg
```

## Etape 8 - Tester sur une video

```bat
python recognize.py --source ma_video.mp4 --largeur 960
```

Pour garder le resultat :

```bat
python recognize.py --source ma_video.mp4 --sans-fenetre --enregistrer-video resultat.mp4 --inconnus
```

Les visages non reconnus sont enregistres dans `sorties\`.

## Etape 9 - Regler la precision

- Il te confond avec quelqu'un : baisse le seuil (`--seuil 55`) et ajoute des photos.
- Il te met `Inconnu` : monte le seuil (`--seuil 85`).
- C'est lent : `--largeur 800`.
- Il ne voit pas ton visage : plus de lumiere, `--taille-min 40`.

## Etape 10 - Ajouter une personne plus tard

1. Nouveau sous-dossier dans `imgs\` avec ses photos.
2. `python enroll.py` (il repart de toutes les photos, c'est normal et rapide).
3. `python recognize.py`.

## Si ca bloque

| Message | Cause | Solution |
| --- | --- | --- |
| `'py' n'est pas reconnu` | Python pas dans le PATH | reinstalle Python en cochant "Add to PATH", ou utilise `python` |
| `module cv2 has no attribute face` | mauvais paquet OpenCV | `pip uninstall opencv-python` puis `pip install opencv-contrib-python` |
| `Impossible d'ouvrir la camera 0` | camera occupee ou absence de camera | ferme Teams/Zoom/navigateur, ou `--camera 1` |
| `Modele absent dans 'modele'` | `enroll.py` pas encore lance | `python enroll.py` |
| `error: Microsoft Visual C++ 14.0 is required` | tu as installe un paquet qui compile | utilise `requirements.txt` : OpenCV s'installe sans compilation |
