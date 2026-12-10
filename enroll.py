# -*- coding: utf-8 -*-
"""Construit le modele a partir du dossier imgs/.

Deux facons de ranger les photos (au choix, on peut meme melanger) :

    imgs/Personne1/01.jpg        <- un sous-dossier par personne
    imgs/Personne1/02.jpg
    imgs/Personne2/01.jpg
    imgs/Personne2/02.jpg

    imgs/Personne1_01.jpg        <- a plat : le nom avant le premier _ ou -
    imgs/Personne2_01.jpg

Idees de photos : 5 a 10 par personne, visage de face, lumiere correcte,
sans lunettes de soleil ni casquette, plusieurs expressions.

Usage :
    python enroll.py
    python enroll.py --dossier-imgs imgs --min-visages 1
"""

from __future__ import annotations

import argparse
import os
import sys

import cv2

from lib_visage import (
    DOSSIER_MODELE,
    charger_detecteur,
    detecter_visages,
    entrainer,
    forcer_utf8,
    lister_images,
    nom_depuis_chemin,
    preparer_visage,
    sauver_modele,
)


def parse_args():
    p = argparse.ArgumentParser(description="Entraine le modele de reconnaissance faciale.")
    p.add_argument("--dossier-imgs", default="imgs", help="dossier des photos connues (defaut : imgs)")
    p.add_argument("--dossier-modele", default=DOSSIER_MODELE, help="ou ecrire le modele (defaut : modele)")
    p.add_argument("--min-visages", type=int, default=1, help="visages exiges par photo (defaut : 1)")
    p.add_argument("--sans-augmentation", action="store_true",
                   help="ne pas ajouter l'image miroir de chaque visage")
    return p.parse_args()


def main():
    forcer_utf8()
    args = parse_args()

    if not os.path.isdir(args.dossier_imgs):
        print("Dossier introuvable : %s" % args.dossier_imgs)
        print("Cree-le et mets-y tes photos, par exemple imgs/Personne1/01.jpg")
        return 2

    images = lister_images(args.dossier_imgs)
    if not images:
        print("Aucune image dans %s (formats : jpg, jpeg, png, bmp, webp)." % args.dossier_imgs)
        return 2

    detecteur = charger_detecteur()
    echantillons = []
    etiquettes = []
    identifiants = {}
    compte = {}
    ignorees = []

    print("Lecture de %d image(s) dans %s\n" % (len(images), args.dossier_imgs))

    for chemin in images:
        nom = nom_depuis_chemin(chemin, args.dossier_imgs)
        image = cv2.imread(chemin)
        if image is None:
            ignorees.append((chemin, "fichier illisible"))
            print("  [X] %-40s fichier illisible" % os.path.relpath(chemin, args.dossier_imgs))
            continue

        gris = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        gris = cv2.equalizeHist(gris)
        visages = detecter_visages(detecteur, gris)

        if len(visages) < args.min_visages:
            ignorees.append((chemin, "aucun visage detecte"))
            print("  [X] %-40s aucun visage detecte" % os.path.relpath(chemin, args.dossier_imgs))
            continue

        # S'il y a plusieurs visages sur une photo d'enrolement, on garde le plus grand :
        # une photo = une personne.
        x, y, w, h = max(visages, key=lambda v: v[2] * v[3])
        note = ""
        if len(visages) > 1:
            note = "  (%d visages, le plus grand est garde)" % len(visages)

        if nom not in identifiants:
            identifiants[nom] = len(identifiants)
            compte[nom] = 0

        visage = preparer_visage(gris[y:y + h, x:x + w])
        echantillons.append(visage)
        etiquettes.append(identifiants[nom])
        compte[nom] += 1

        if not args.sans_augmentation:
            echantillons.append(cv2.flip(visage, 1))
            etiquettes.append(identifiants[nom])

        print("  [OK] %-40s -> %s%s" % (os.path.relpath(chemin, args.dossier_imgs), nom, note))

    if not echantillons:
        print("\nAucun visage exploitable. Verifie que les photos sont nettes et de face.")
        return 1

    modele = entrainer(echantillons, etiquettes)
    noms = {str(i): n for n, i in identifiants.items()}
    sauver_modele(modele, noms, args.dossier_modele)

    print("\nModele ecrit dans %s/ (%s et %s)" % (args.dossier_modele, "modele.yml", "noms.json"))
    print("Echantillons utilises : %d" % len(echantillons))
    print("\nPersonnes connues :")
    for nom, i in sorted(identifiants.items(), key=lambda kv: kv[1]):
        photos = compte[nom]
        alerte = ""
        if photos < 3:
            alerte = "  <- peu de photos, ajoute-en 5 a 10 pour un meilleur resultat"
        print("  %d. %-20s %d photo(s)%s" % (i + 1, nom, photos, alerte))

    if ignorees:
        print("\n%d image(s) ignoree(s) :" % len(ignorees))
        for chemin, raison in ignorees:
            print("  - %s : %s" % (os.path.relpath(chemin, args.dossier_imgs), raison))

    print("\nEtape suivante : python recognize.py            (webcam)")
    print("                  python recognize.py --source video.mp4")
    return 0


if __name__ == "__main__":
    sys.exit(main())
