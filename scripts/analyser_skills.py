#!/usr/bin/env python3
"""Analyse la sécurité de chaque skill du dépôt avec SkillSpector (NVIDIA).

Lance `skillspector scan --no-llm` (analyse statique, sans clé d'API) sur chaque
dossier `plugins/<plugin>/skills/<skill>/` et échoue au moindre constat.

Un faux positif relu à la main s'écarte dans `.github/skillspector/<plugin>--<skill>.yaml`,
hors du skill : un skill ne livre jamais ses propres exceptions.

    python3 scripts/analyser_skills.py                      # tous les skills
    python3 scripts/analyser_skills.py ai-builder           # ceux d'un plugin
    python3 scripts/analyser_skills.py --commentaire c.md   # écrit aussi le commentaire de PR
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
EXCEPTIONS = RACINE / ".github" / "skillspector"
# Pour monter de version : changer les deux, relancer, relire les constats nouveaux.
VERSION = "2.14.0"
# Fige aussi les dépendances transitives à ce qui était publié à cette date.
FIGE_AU = "2026-12-31T00:00:00Z"
# Première ligne du commentaire : la CI s'en sert pour le retrouver et le mettre à jour.
MARQUE = "<!-- skillspector -->"
# GitHub refuse un commentaire de plus de 65 536 caractères.
TAILLE_MAX = 60_000


def commande_skillspector():
    """La commande qui lance la version épinglée de SkillSpector."""
    uvx = shutil.which("uvx")
    if not uvx:
        sys.exit("uvx introuvable : installe uv (https://docs.astral.sh/uv/).")
    return [uvx, "--python", "3.13", "--exclude-newer", FIGE_AU, "--from", f"skillspector=={VERSION}", "skillspector"]


def analyser(commande, skill, dossier_rapports):
    """Analyse un skill. Rend (rapport ou None, code de sortie, sortie texte)."""
    plugin = skill.parent.parent.name
    rapport = dossier_rapports / f"{plugin}--{skill.name}.json"
    arguments = ["scan", str(skill), "--no-llm", "--fail-on-findings", "--format", "json", "--output", str(rapport)]
    exceptions = EXCEPTIONS / f"{plugin}--{skill.name}.yaml"
    if exceptions.is_file():
        arguments += ["--baseline", str(exceptions)]
    resultat = subprocess.run([*commande, *arguments], capture_output=True, text=True, check=False)
    contenu = json.loads(rapport.read_text(encoding="utf-8")) if rapport.is_file() else None
    return contenu, resultat.returncode, resultat.stdout + resultat.stderr


def lieu(constat):
    """`fichier:ligne` d'un constat."""
    position = constat.get("location") or {}
    return f"{position.get('file')}:{position.get('start_line')}"


def texte_de(constat, *champs):
    """Le premier champ renseigné du constat, sur une seule ligne."""
    return " ".join(str(next((constat[c] for c in champs if constat.get(c)), "")).split())


def decrire(constat):
    """Une ligne lisible pour un constat du rapport JSON."""
    extrait = texte_de(constat, "finding", "pattern")[:160]
    return f"{constat.get('severity')} {constat.get('id')} {lieu(constat)} {extrait}"


def bilan(nom, rapport, code, sortie):
    """Résume l'analyse d'un skill : ligne du tableau, problèmes, constats actifs et écartés."""
    if rapport is None or not rapport.get("execution_successful"):
        echec = f"analyse en échec (code {code}) :\n{sortie.strip()}"
        return {"nom": nom, "ligne": f"| {nom} | – | – | analyse en échec |", "problemes": [echec]}
    actifs = rapport.get("issues", [])
    problemes = [decrire(constat) for constat in actifs]
    if code and not problemes:
        problemes = [f"SkillSpector sort en code {code} :\n{sortie.strip()}"]
    partielle = "" if rapport.get("analysis_completeness", {}).get("is_complete") else " (couverture partielle)"
    score = rapport.get("risk_assessment", {}).get("score")
    verdict = f"{len(problemes)} constat(s)" if problemes else "aucun constat"
    ligne = f"| {nom} | {score} | {rapport.get('suppressed_count', 0)} | {verdict}{partielle} |"
    return {"nom": nom, "ligne": ligne, "problemes": problemes, "actifs": actifs, "ecartes": rapport.get("suppressed")}


def cellule(texte, limite=120):
    """Texte libre rendu inoffensif dans un tableau : ni mention, ni balise, ni colonne en plus."""
    court = texte if len(texte) <= limite else f"{texte[:limite]}…"
    return court.replace("<", "&lt;").replace("|", "\\|").replace("@", "@\u200b")


def code_en_ligne(texte, limite=100):
    """Extrait d'un fichier analysé, affiché tel quel (jamais interprété)."""
    court = texte if len(texte) <= limite else f"{texte[:limite]}…"
    return "`" + court.replace("`", "'").replace("|", "\\|") + "`"


def tableau_regles(bilans, cle, derniere, valeur):
    """Tableau des règles déclenchées (`cle` : « actifs » ou « ecartes »), vide s'il n'y en a pas."""
    lignes = [
        f"| {b['nom']} | **{c.get('id')}** {cellule(texte_de(c, 'pattern'), 80)} | {c.get('severity')} "
        f"| {code_en_ligne(lieu(c))} | {valeur(c)} |"
        for b in bilans
        for c in b.get(cle) or []
    ]
    if not lignes:
        return ""
    return "\n".join([f"| Skill | Règle | Gravité | Fichier | {derniere} |", "|---|---|---|---|---|", *lignes])


def synthese(bilans):
    """Tableau d'une ligne par skill."""
    lignes = [b["ligne"] for b in bilans]
    return "\n".join(["| Skill | Score | Écartés | Résultat |", "|---|---|---|---|", *lignes])


def commentaire(bilans):
    """Le commentaire de pull request : les règles déclenchées, puis la synthèse repliée."""
    en_defaut = [b["nom"] for b in bilans if b["problemes"]]
    titre = f"{len(en_defaut)} skill(s) à corriger" if en_defaut else "aucun constat à corriger"
    actifs = tableau_regles(bilans, "actifs", "Extrait", lambda c: code_en_ligne(texte_de(c, "finding", "pattern")))
    ecartes = tableau_regles(
        bilans, "ecartes", "Pourquoi c'est écarté", lambda c: cellule(texte_de(c, "suppression_reason"), 200)
    )
    parties = [MARQUE, f"## SkillSpector {VERSION} : {titre}"]
    if en_defaut:
        parties.append(f"En défaut : {', '.join(en_defaut)}.")
    if actifs:
        parties.append(f"### Règles à traiter\n\n{actifs}")
    if ecartes:
        resume = "Règles déclenchées puis écartées comme faux positifs (.github/skillspector/)"
        parties.append(f"<details open>\n<summary>{resume}</summary>\n\n{ecartes}\n\n</details>")
    parties.append(f"<details>\n<summary>Résultat par skill</summary>\n\n{synthese(bilans)}\n\n</details>")
    texte = "\n\n".join(parties)
    if len(texte) > TAILLE_MAX:
        texte = f"{texte[:TAILLE_MAX]}\n\n… tronqué : le détail complet est dans le journal du job."
    return texte + "\n"


def publier(bilans, fichier_commentaire):
    """Affiche le tableau, l'ajoute au résumé du job et écrit le commentaire demandé."""
    tableau = synthese(bilans)
    print(f"\n{tableau}")
    resume = os.environ.get("GITHUB_STEP_SUMMARY")
    if resume:
        with open(resume, "a", encoding="utf-8") as fichier:
            fichier.write(f"## SkillSpector {VERSION}\n\n{tableau}\n")
    if fichier_commentaire:
        fichier_commentaire.write_text(commentaire(bilans), encoding="utf-8")


def main():
    parseur = argparse.ArgumentParser(description="Analyse les skills avec SkillSpector.")
    parseur.add_argument("plugin", nargs="?", default="*", help="limiter à un plugin")
    parseur.add_argument("--commentaire", type=Path, help="écrire le commentaire de PR (Markdown) dans ce fichier")
    options = parseur.parse_args()
    skills = sorted(manifeste.parent for manifeste in RACINE.glob(f"plugins/{options.plugin}/skills/*/SKILL.md"))
    if not skills:
        sys.exit(f"Aucun skill trouvé pour « {options.plugin} ».")

    commande = commande_skillspector()
    bilans = []
    with tempfile.TemporaryDirectory() as dossier:
        for skill in skills:
            nom = f"{skill.parent.parent.name}:{skill.name}"
            resultat = bilan(nom, *analyser(commande, skill, Path(dossier)))
            bilans.append(resultat)
            print(f"{'ÉCHEC' if resultat['problemes'] else 'ok   '} {nom}", flush=True)
            for probleme in resultat["problemes"]:
                print(f"      {probleme}")
    publier(bilans, options.commentaire)
    en_defaut = sum(bool(b["problemes"]) for b in bilans)
    if en_defaut:
        print(f"\n{en_defaut} skill(s) à corriger. Faux positif relu : .github/skillspector/<plugin>--<skill>.yaml")
    return 1 if en_defaut else 0


if __name__ == "__main__":
    sys.exit(main())
