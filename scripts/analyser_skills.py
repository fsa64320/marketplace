#!/usr/bin/env python3
"""Analyse la sécurité de chaque skill du dépôt avec SkillSpector (NVIDIA).

Lance `skillspector scan --no-llm` (analyse statique, sans clé d'API) sur chaque
dossier `plugins/<plugin>/skills/<skill>/` et échoue au moindre constat.

Un faux positif relu à la main s'écarte dans `.github/skillspector/<plugin>--<skill>.yaml`,
hors du skill : un skill ne livre jamais ses propres exceptions.

    python3 scripts/analyser_skills.py                      # tous les skills
    python3 scripts/analyser_skills.py ai-builder           # ceux d'un plugin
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


def decrire(constat):
    """Une ligne lisible pour un constat du rapport JSON."""
    lieu = constat.get("location") or {}
    extrait = " ".join(str(constat.get("finding") or constat.get("pattern") or "").split())
    return f"{constat.get('severity')} {constat.get('id')} {lieu.get('file')}:{lieu.get('start_line')} {extrait[:160]}"


def bilan(nom, rapport, code, sortie):
    """Résume l'analyse d'un skill. Rend (ligne du tableau, liste des problèmes)."""
    if rapport is None or not rapport.get("execution_successful"):
        return f"| {nom} | – | – | analyse en échec |", [f"analyse en échec (code {code}) :\n{sortie.strip()}"]
    constats = [decrire(constat) for constat in rapport.get("issues", [])]
    if code and not constats:
        constats = [f"SkillSpector sort en code {code} :\n{sortie.strip()}"]
    partielle = "" if rapport.get("analysis_completeness", {}).get("is_complete") else " (couverture partielle)"
    score = rapport.get("risk_assessment", {}).get("score")
    verdict = f"{len(constats)} constat(s)" if constats else "aucun constat"
    return f"| {nom} | {score} | {rapport.get('suppressed_count', 0)} | {verdict}{partielle} |", constats


def publier(lignes):
    """Affiche le tableau, et l'ajoute au résumé du job GitHub Actions."""
    tableau = "\n".join(["| Skill | Score | Écartés | Résultat |", "|---|---|---|---|", *lignes])
    print(f"\n{tableau}")
    resume = os.environ.get("GITHUB_STEP_SUMMARY")
    if resume:
        with open(resume, "a", encoding="utf-8") as fichier:
            fichier.write(f"## SkillSpector {VERSION}\n\n{tableau}\n")


def main():
    parseur = argparse.ArgumentParser(description="Analyse les skills avec SkillSpector.")
    parseur.add_argument("plugin", nargs="?", default="*", help="limiter à un plugin")
    plugin = parseur.parse_args().plugin
    skills = sorted(manifeste.parent for manifeste in RACINE.glob(f"plugins/{plugin}/skills/*/SKILL.md"))
    if not skills:
        sys.exit(f"Aucun skill trouvé pour « {plugin} ».")

    commande = commande_skillspector()
    lignes, en_defaut = [], 0
    with tempfile.TemporaryDirectory() as dossier:
        for skill in skills:
            nom = f"{skill.parent.parent.name}:{skill.name}"
            ligne, problemes = bilan(nom, *analyser(commande, skill, Path(dossier)))
            lignes.append(ligne)
            en_defaut += bool(problemes)
            print(f"{'ÉCHEC' if problemes else 'ok   '} {nom}", flush=True)
            for probleme in problemes:
                print(f"      {probleme}")
    publier(lignes)
    if en_defaut:
        print(f"\n{en_defaut} skill(s) à corriger. Faux positif relu : .github/skillspector/<plugin>--<skill>.yaml")
    return 1 if en_defaut else 0


if __name__ == "__main__":
    sys.exit(main())
