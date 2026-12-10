# -*- coding: utf-8 -*-
"""Reconnait PLUSIEURS personnes dans la meme image : webcam, video ou photo.

Usage :
    python recognize.py                          # webcam (camera 0)
    python recognize.py --source video.mp4       # un fichier video
    python recognize.py --source photo.jpg       # une photo
    python recognize.py --camera 1               # deuxieme camera

Options utiles :
    --seuil 70            plus bas = plus severe (moins de faux noms)
    --largeur 960         reduit l'image avant analyse (plus rapide)
    --sans-fenetre        aucune fenetre (pour une video ou un test automatique)
    --enregistrer-video sortie.mp4
    --inconnus            enregistre la photo des visages non reconnus

Touches : Q ou Echap pour quitter, S pour enregistrer une capture.
"""

from __future__ import annotations

import argparse
import os
import sys
import time

import cv2

from lib_visage import (
    DOSSIER_MODELE,
    SEUIL_DEFAUT,
    SuiviNoms,
    charger_detecteur,
    charger_modele,
    couleur_pour,
    detecter_visages,
    forcer_utf8,
    preparer_visage,
)


def parse_args():
    p = argparse.ArgumentParser(description="Reconnaissance faciale de plusieurs personnes.")
    p.add_argument("--source", default=None,
                   help="0 pour la webcam, ou un chemin vers une video / une image (defaut : webcam)")
    p.add_argument("--camera", type=int, default=0, help="numero de la camera si --source est vide")
    p.add_argument("--modele", default=DOSSIER_MODELE, help="dossier du modele (defaut : modele)")
    p.add_argument("--seuil", type=float, default=SEUIL_DEFAUT,
                   help="distance LBPH maximale pour accepter un nom (defaut : %.0f)" % SEUIL_DEFAUT)
    p.add_argument("--largeur", type=int, default=0, help="redimensionne les images a cette largeur")
    p.add_argument("--taille-min", type=int, default=60, help="taille minimale d'un visage en pixels")
    p.add_argument("--echelle", type=float, default=1.1, help="echelle de la detection (defaut : 1.1)")
    p.add_argument("--voisins", type=int, default=5, help="voisins de la detection (defaut : 5)")
    p.add_argument("--sans-fenetre", action="store_true", help="ne pas ouvrir de fenetre")
    p.add_argument("--sortie", default="sorties", help="dossier des captures (defaut : sorties)")
    p.add_argument("--enregistrer-video", default=None, help="ecrit la video annotee dans ce fichier")
    p.add_argument("--inconnus", action="store_true", help="enregistre les visages non reconnus")
    p.add_argument("--debug", action="store_true", help="affiche les distances LBPH")
    p.add_argument("--score", action="store_true", help="affiche aussi le pourcentage de certitude")
    return p.parse_args()


def ouvrir_source(args):
    """Retourne (capture, est_image, chemin_image)."""
    source = args.source
    if source is None:
        source = str(args.camera)

    if source.isdigit():
        index = int(source)
        if os.name == "nt":
            # Sous Windows, CAP_DSHOW evite une attente de 10-20 s au demarrage.
            capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
            if not capture.isOpened():
                # Deuxieme essai avec le backend par defaut.
                capture = cv2.VideoCapture(index)
        else:
            capture = cv2.VideoCapture(index)
        if not capture.isOpened():
            raise RuntimeError(
                "Impossible d'ouvrir la camera %d. Verifie qu'aucune autre application "
                "ne l'utilise (Teams, Zoom, navigateur)." % index
            )
        return capture, False, None

    if not os.path.exists(source):
        raise RuntimeError("Fichier introuvable : %s" % source)

    image = cv2.imread(source)
    if image is not None:
        return None, True, source

    capture = cv2.VideoCapture(source)
    if not capture.isOpened():
        raise RuntimeError("Impossible d'ouvrir la video : %s" % source)
    return capture, False, None


def annoter(image, boites, resultats, fps=None, score=False):
    for (x, y, w, h), (nom, distance, votes) in zip(boites, resultats):
        couleur = couleur_pour(nom)
        cv2.rectangle(image, (x, y), (x + w, y + h), couleur, 2)
        if nom == "Inconnu":
            texte = "Inconnu"
        elif score:
            certitude = max(0.0, min(100.0, 100.0 - distance))
            texte = "%s %d%%" % (nom, int(round(certitude)))
        else:
            texte = nom
        taille = max(0.5, min(1.0, w / 220.0))
        (tw, th), _ = cv2.getTextSize(texte, cv2.FONT_HERSHEY_SIMPLEX, taille, 2)
        y_texte = y - 8 if y - 8 - th > 0 else y + h + th + 8
        cv2.rectangle(image, (x, y_texte - th - 4), (x + tw + 8, y_texte + 4), couleur, -1)
        cv2.putText(image, texte, (x + 4, y_texte), cv2.FONT_HERSHEY_SIMPLEX, taille,
                    (255, 255, 255), 2, cv2.LINE_AA)
    if fps:
        cv2.putText(image, "%.1f i/s" % fps, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                    (255, 255, 255), 2, cv2.LINE_AA)
    return image


def main():
    forcer_utf8()
    args = parse_args()

    try:
        modele, noms = charger_modele(args.modele)
        detecteur = charger_detecteur()
        capture, est_image, chemin_image = ouvrir_source(args)
    except (RuntimeError, FileNotFoundError) as erreur:
        print(erreur)
        return 1

    os.makedirs(args.sortie, exist_ok=True)
    suivi = SuiviNoms()
    ecrivain = None
    horodatage = time.strftime("%Y%m%d-%H%M%S")
    dernier_inconnu = {}
    images_traitees = 0
    total_visages = 0
    par_personne = {}
    debut = time.time()

    print("Modele : %s (%d personne(s) connue(s))" % (args.modele, len(noms)))
    print("Personnes : %s" % ", ".join(sorted(noms.values())))
    print("Source : %s" % ("webcam %d" % args.camera if args.source is None else args.source))
    print("Seuil : %.0f (plus bas = plus severe)" % args.seuil)
    print("Quitter : Q ou Echap\n")

    try:
        while True:
            if est_image:
                image = cv2.imread(chemin_image)
                if image is None:
                    print("Image illisible : %s" % chemin_image)
                    return 1
            else:
                ok, image = capture.read()
                if not ok or image is None:
                    break

            if args.largeur and image.shape[1] > args.largeur:
                facteur = args.largeur / float(image.shape[1])
                image = cv2.resize(image, (args.largeur, int(image.shape[0] * facteur)))

            gris = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            gris = cv2.equalizeHist(gris)
            boites = detecter_visages(detecteur, gris, args.echelle, args.voisins, args.taille_min)

            bruts = []
            for (x, y, w, h) in boites:
                visage = preparer_visage(gris[y:y + h, x:x + w])
                etiquette, distance = modele.predict(visage)
                nom = noms.get(str(etiquette), "Inconnu")
                if distance > args.seuil:
                    nom = "Inconnu"
                bruts.append((nom, float(distance)))

            resultats = suivi.mettre_a_jour([tuple(b) for b in boites], bruts)

            if args.debug:
                for boite, (nom, distance, votes) in zip(boites, resultats):
                    print("  visage %s -> %s (distance %.1f, %d votes)" % (tuple(int(v) for v in boite), nom, distance, votes))

            for (_nom, _distance, _votes) in resultats:
                total_visages += 1
            for (nom, _distance, _votes) in resultats:
                par_personne[nom] = par_personne.get(nom, 0) + 1

            if args.inconnus:
                for boite, (nom, _distance, _votes) in zip(boites, resultats):
                    if nom != "Inconnu":
                        continue
                    x, y, w, h = [int(v) for v in boite]
                    cle = (x // 120, y // 120)
                    maintenant = time.time()
                    if maintenant - dernier_inconnu.get(cle, 0) < 2.0:
                        continue
                    dernier_inconnu[cle] = maintenant
                    chemin = os.path.join(args.sortie, "inconnu_%s_%d.jpg" % (horodatage, len(dernier_inconnu)))
                    cv2.imwrite(chemin, image[max(0, y):y + h, max(0, x):x + w])
                    print("  visage inconnu enregistre : %s" % chemin)

            fps = None
            if not est_image:
                images_traitees += 1
                ecoule = time.time() - debut
                if ecoule > 0:
                    fps = images_traitees / ecoule

            annoter(image, boites, resultats, fps, args.score)

            if args.enregistrer_video:
                if ecrivain is None:
                    quatre = cv2.VideoWriter_fourcc(*"mp4v")
                    ecrivain = cv2.VideoWriter(args.enregistrer_video, quatre, 25.0,
                                               (image.shape[1], image.shape[0]))
                ecrivain.write(image)

            if est_image:
                chemin_sortie = os.path.join(args.sortie, "annote_" + os.path.basename(chemin_image))
                cv2.imwrite(chemin_sortie, image)
                print("Image annotee : %s" % chemin_sortie)
                print("%d visage(s) detecte(s) : %s" % (len(boites),
                      ", ".join("%s" % n for n, _d, _v in resultats) or "aucun"))
                break

            if not args.sans_fenetre:
                cv2.imshow("Reconnaissance faciale - Q pour quitter", image)
                touche = cv2.waitKey(1) & 0xFF
                if touche in (ord("q"), 27):
                    break
                if touche == ord("s"):
                    chemin = os.path.join(args.sortie, "capture_%s.jpg" % horodatage)
                    cv2.imwrite(chemin, image)
                    print("Capture : %s" % chemin)
    finally:
        if capture is not None:
            capture.release()
        if ecrivain is not None:
            ecrivain.release()
        if not args.sans_fenetre and not est_image:
            cv2.destroyAllWindows()

    duree = max(0.001, time.time() - debut)
    print("\nTermine.")
    print("Images analysees : %d en %.1f s" % (images_traitees, duree))
    print("Visages reconnus (cumul sur les images) : %d" % total_visages)
    for nom, total in sorted(par_personne.items(), key=lambda kv: -kv[1]):
        print("  %-20s %d" % (nom, total))
    if args.enregistrer_video:
        print("Video annotee : %s" % args.enregistrer_video)
    return 0


if __name__ == "__main__":
    sys.exit(main())
