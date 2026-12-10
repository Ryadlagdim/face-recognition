# -*- coding: utf-8 -*-
"""Fonctions partagees par enroll.py et recognize.py.

Tout repose sur OpenCV uniquement :
  - detection des visages : cascade de Haar (livree avec OpenCV)
  - reconnaissance : LBPH (module cv2.face, livre avec opencv-contrib-python)

Pas de compilation, pas de GPU, pas de modele a telecharger : ca tourne sur un
PC portable. Plusieurs personnes peuvent etre reconnues dans la meme image.
"""

from __future__ import annotations

import json
import os
import sys
from collections import deque

import cv2
import numpy as np

TAILLE = (200, 200)
DOSSIER_MODELE = "modele"
FICHIER_MODELE = "modele.yml"
FICHIER_NOMS = "noms.json"
EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
SEUIL_DEFAUT = 70.0


def forcer_utf8():
    """Evite les erreurs d'encodage dans la console Windows (cp1252)."""
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            try:
                flux.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def charger_detecteur():
    """Charge la cascade de Haar fournie avec OpenCV."""
    chemin = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
    detecteur = cv2.CascadeClassifier(chemin)
    if detecteur.empty():
        raise RuntimeError("Cascade de Haar introuvable : " + chemin)
    return detecteur


def detecter_visages(detecteur, gris, echelle=1.1, voisins=5, taille_min=60):
    """Retourne TOUS les visages de l'image, pas un seul."""
    if taille_min < 20:
        taille_min = 20
    return detecteur.detectMultiScale(
        gris,
        scaleFactor=echelle,
        minNeighbors=voisins,
        minSize=(taille_min, taille_min),
    )


def nom_depuis_chemin(chemin, racine):
    """imgs/Personne1/01.jpg -> Personne1 ; imgs/Personne1_01.jpg -> Personne1 ; imgs/amine1.jpg -> amine."""
    relatif = os.path.relpath(chemin, racine)
    dossier = os.path.dirname(relatif)
    if dossier:
        return os.path.basename(dossier)
    base = os.path.splitext(os.path.basename(relatif))[0]
    for sep in ("_", "-", " ", "."):
        if sep in base:
            base = base.split(sep)[0]
            break
    base = base.rstrip("0123456789")
    return base or "inconnu"


def lister_images(racine):
    """Liste triee des images du dossier, sous-dossiers inclus."""
    trouvees = []
    for dossier, _sous, fichiers in os.walk(racine):
        for nom in fichiers:
            if nom.lower().endswith(EXTENSIONS):
                trouvees.append(os.path.join(dossier, nom))
    return sorted(trouvees)


def preparer_visage(gris_visage):
    """Recadre et normalise un visage avant de le donner au modele."""
    visage = cv2.resize(gris_visage, TAILLE, interpolation=cv2.INTER_AREA)
    return cv2.equalizeHist(visage)


def entrainer(echantillons, etiquettes):
    """Entraine un modele LBPH (leger, fait pour le CPU)."""
    if not hasattr(cv2, "face"):
        raise RuntimeError(
            "Le module cv2.face est absent. Installe opencv-contrib-python "
            "(et non opencv-python)."
        )
    modele = cv2.face.LBPHFaceRecognizer_create(radius=1, neighbors=8, grid_x=8, grid_y=8)
    modele.train(echantillons, np.array(etiquettes, dtype=np.int32))
    return modele


def sauver_modele(modele, noms, dossier=DOSSIER_MODELE):
    os.makedirs(dossier, exist_ok=True)
    modele.write(os.path.join(dossier, FICHIER_MODELE))
    with open(os.path.join(dossier, FICHIER_NOMS), "w", encoding="utf-8") as f:
        json.dump(noms, f, ensure_ascii=False, indent=2)


def charger_modele(dossier=DOSSIER_MODELE):
    chemin_modele = os.path.join(dossier, FICHIER_MODELE)
    chemin_noms = os.path.join(dossier, FICHIER_NOMS)
    if not (os.path.exists(chemin_modele) and os.path.exists(chemin_noms)):
        raise FileNotFoundError(
            "Modele absent dans '%s'. Lance d'abord : python enroll.py" % dossier
        )
    if not hasattr(cv2, "face"):
        raise RuntimeError(
            "Le module cv2.face est absent. Installe opencv-contrib-python "
            "(et non opencv-python)."
        )
    modele = cv2.face.LBPHFaceRecognizer_create()
    modele.read(chemin_modele)
    with open(chemin_noms, encoding="utf-8") as f:
        noms = json.load(f)
    return modele, noms


def couleur_pour(nom):
    """Une couleur stable par personne, pour retrouver chacun d'un coup d'oeil."""
    if nom == "Inconnu":
        return (0, 0, 255)  # rouge
    graine = sum(ord(c) for c in nom)
    teinte = (graine * 47) % 180
    hsv = np.uint8([[[teinte, 200, 235]]])
    b, g, r = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)[0][0]
    return int(b), int(g), int(r)


class SuiviNoms:
    """Stabilise le nom affiche : un visage garde son etiquette quelques images."""

    def __init__(self, taille=15, distance_max=120):
        self.taille = taille
        self.distance_max = distance_max
        self.pistes = []

    def mettre_a_jour(self, boites, resultats):
        """boites : [(x, y, w, h)], resultats : [(nom, distance)] dans le meme ordre."""
        restants = list(self.pistes)
        courants = []
        for boite, (nom, distance) in zip(boites, resultats):
            cx = boite[0] + boite[2] / 2.0
            cy = boite[1] + boite[3] / 2.0
            meilleure = None
            ecart = self.distance_max
            for piste in restants:
                dx = piste["centre"][0] - cx
                dy = piste["centre"][1] - cy
                d = (dx * dx + dy * dy) ** 0.5
                if d < ecart:
                    meilleure, ecart = piste, d
            if meilleure is None:
                meilleure = {"centre": (cx, cy), "noms": deque(maxlen=self.taille)}
            else:
                restants.remove(meilleure)
            meilleure["centre"] = (cx, cy)
            meilleure["noms"].append((nom, distance))
            courants.append((meilleure, nom, distance))
        self.pistes = [p for p, _n, _d in courants]

        sortie = []
        for piste, nom_brut, distance in courants:
            compte = {}
            for nom, _d in piste["noms"]:
                compte[nom] = compte.get(nom, 0) + 1
            nom_stable = max(compte, key=compte.get)
            distances = [d for n, d in piste["noms"] if n == nom_stable]
            sortie.append((nom_stable, sum(distances) / len(distances), compte[nom_stable]))
        return sortie
