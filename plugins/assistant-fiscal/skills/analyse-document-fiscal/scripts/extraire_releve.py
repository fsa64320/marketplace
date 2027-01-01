#!/usr/bin/env python3
"""Relève les cases fiscales imprimées dans un IFU ou un relevé SCPI au format PDF.

Un scan ou un texte illisible passe par l'OCR de Tesseract, s'il est installé.
Codes de sortie : 0 relevé fait, 2 fichier refusé, 3 document à lire à l'œil (ni texte ni OCR exploitable).
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from dataclasses import asdict, dataclass, replace
from decimal import Decimal
from pathlib import Path

# fmt: off
CASES = {
    "2AB", "2BH", "2CA", "2CG", "2CH", "2CK", "2DC", "2DF", "2DG", "2DH", "2DI", "2EE", "2FU", "2TR", "2TS", "2TT",
    "2UU", "2VV", "2WW", "2XX", "2YY", "2ZZ", "3VG", "3VH", "3VZ", "4BA", "4BB", "4BC", "4BD", "4BE", "4BK",
    "4BL", "4EA", "4EB", "8PL", "8TI", "8TK", "8VL",
}
# fmt: on
CASES_MICRO = {"4BE", "4BK", "4EB"}
CASES_REEL = {"4BA", "4BB", "4BC", "4BD", "4BL", "4EA"}
CASES_ASSURANCE_VIE = {"2CH", "2DH", "2UU", "2VV", "2WW", "2XX", "2YY", "2ZZ"}
LIGNES_2044 = {"A": "L111", "B": "L112", "C": "L113", "D": "L114"}

CODE = re.compile(r"(?<![\w=])(" + "|".join(f"{c[0]} ?{c[1:]}" for c in CASES) + r")(?!\w)")
# Un montant ne commence jamais au milieu d'un nombre (« en 2025 150 € »). Le point sépare aussi les milliers.
NOMBRE = r"(?<!\d)(?<!\d[.,])(?:[-–]?\d{1,3}(?:[ .\u202f\xa0]\d{3})+(?:,\d+)?|[-–]?\d+(?:,\d+)?)"
APRES_CODE = re.compile(rf"(?:\s?\(\d\))?\s*➧?\s*({NOMBRE})(?=\s*€|\s{{2,}}|\s*$)")
MONTANT_EUROS = re.compile(rf"({NOMBRE})\s?€")
FIN_DE_LIGNE = re.compile(rf"\s{{2,}}({NOMBRE})\s?€\s*$")
TOTAL_2044 = re.compile(rf"(?<!\S)([ABCD])\.?\s+(?:➧\s*({NOMBRE})(?=\s|$)|({NOMBRE})\s?€)")
ETIQUETTE = re.compile(r"^\s*(\d ?[A-Z]{2})\s*(?::|\(ou\b)")
PAGE_MICRO = re.compile(r"(?:imposition|déclarant) au régime micro", re.IGNORECASE)
PAGE_REEL = re.compile(r"(?:imposition|déclarant) au régime réel", re.IGNORECASE)

# Relevé « DÉSIGNATION | Ref.Ligne | MONTANT » (Crédit Agricole) : cases sans le « 2 », que l'OCR perd parfois.
PAGE_REF_LIGNE = re.compile(r"Ref\.? ?Ligne", re.IGNORECASE)
CODE_COURT = re.compile(rf"(?<!\S)(TR|BH|CK|DC)\s+({NOMBRE})\s*$")
LIBELLES = {
    "2DC": "revenus des actions et parts",
    "2TS": "autres revenus distribu[ée]s",
    "2TR": "placement [àa] revenu fixe",
    "2CG": "sans CSG d[ée]ductible",
    "2BH": "avec CSG d[ée]ductible si option",
    "2CK": "lib[ée]ratoire d[ée]j[àa] vers[ée]",
}


@dataclass(frozen=True)
class Releve:
    case: str
    montant: Decimal | None  # None : case imprimée sans montant, ou montants contradictoires une fois retenue
    page: int
    regime: str  # "reel", "micro" ou "" quand la case ne dépend pas du régime
    ligne: str


def lire_nombre(texte: str) -> Decimal:
    return Decimal(re.sub(r"[ .\u202f\xa0]", "", texte).replace(",", ".").replace("–", "-"))


def valeur_apres_etiquette(lignes: list[str], numero: int) -> Decimal | None:
    """« 2TS : libellé … 35,78€ » : dernier montant de la ligne, ou de l'une des deux suivantes."""
    for suivante in range(numero, min(numero + 3, len(lignes))):
        texte = lignes[suivante]
        if suivante > numero and (ETIQUETTE.match(texte) or not texte.strip()):
            return None
        montants = MONTANT_EUROS.findall(texte)
        if montants:
            return lire_nombre(montants[-1])
    return None


def releves_de_la_ligne(lignes: list[str], numero: int) -> Iterator[tuple[str, Decimal | None]]:
    ligne = lignes[numero]
    if etiquette := ETIQUETTE.match(ligne):
        code = etiquette[1].replace(" ", "")
        if code in CASES:
            yield code, valeur_apres_etiquette(lignes, numero)
        return
    codes = list(CODE.finditer(ligne))
    for rang, code in enumerate(codes):
        fin = codes[rang + 1].start() if rang + 1 < len(codes) else len(ligne)
        reste = ligne[code.end() : fin]
        trouve = APRES_CODE.match(reste) or (FIN_DE_LIGNE.search(reste) if fin == len(ligne) else None)
        yield code[1].replace(" ", ""), lire_nombre(trouve[1]) if trouve else None


def releves_ref_ligne(ligne: str) -> Iterator[tuple[str, Decimal]]:
    if court := CODE_COURT.search(ligne):
        yield f"2{court[1]}", lire_nombre(court[2])
        return
    for case, libelle in LIBELLES.items():
        if trouve := re.search(rf"{libelle}.*\s({NOMBRE})\s*$", ligne, re.IGNORECASE):
            yield case, lire_nombre(trouve[1])


def regime_de_la_page(page: str) -> str:
    micro, reel = bool(PAGE_MICRO.search(page)), bool(PAGE_REEL.search(page))
    return "micro" if micro and not reel else "reel" if reel and not micro else ""


def regime_de_la_case(case: str, regime: str) -> str:
    if case in CASES_MICRO:
        return "micro"
    return "reel" if case in CASES_REEL else regime


def relever_page(texte: str, page: int) -> Iterator[Releve]:
    lignes, regime_page = texte.splitlines(), regime_de_la_page(texte)
    ref_ligne = bool(PAGE_REF_LIGNE.search(texte))
    for numero, ligne in enumerate(lignes):
        source = " ".join(ligne.split())
        # Sur une ligne à deux régimes, ce qui précède la première case micro relève du réel, la suite du micro.
        regime = (
            "reel" if any(code[1].replace(" ", "") in CASES_MICRO for code in CODE.finditer(ligne)) else regime_page
        )
        regime = "micro" if regime_page == "micro" else regime
        for case, montant in releves_de_la_ligne(lignes, numero):
            regime = regime_de_la_case(case, regime)
            yield Releve(case, montant, page, regime, source)
        for case, montant in releves_ref_ligne(ligne) if ref_ligne else ():
            yield Releve(case, montant, page, "", source)
        for lettre, apres_fleche, en_euros in TOTAL_2044.findall(ligne):
            yield Releve(LIGNES_2044[lettre], lire_nombre(apres_fleche or en_euros), page, "reel", source)


def relever(texte: str) -> list[Releve]:
    return [r for numero, page in enumerate(texte.split("\f"), 1) for r in relever_page(page, numero)]


def retenir(releves: list[Releve], regime: str) -> tuple[list[Releve], list[str], list[str]]:
    """Une ligne par case pour le régime voulu, les cases vides, et les cases à valeurs contradictoires."""
    autre = "micro" if regime == "reel" else "reel"
    retenus: dict[str, list[Releve]] = {}
    vides: set[str] = set()
    for releve in releves:
        if releve.regime == autre:
            continue
        if releve.montant is None:
            vides.add(releve.case)
        else:
            retenus.setdefault(releve.case, []).append(releve)
    choisis, conflits = [], []
    for case, liste in sorted(retenus.items()):
        # Un IFU imprime deux lignes 2CK, l'une souvent à zéro : un zéro ne contredit pas un montant.
        non_nuls = [r for r in liste if r.montant] or liste
        if len({r.montant for r in non_nuls}) == 1:
            choisis.append(non_nuls[0])
            continue
        choisis.append(replace(non_nuls[0], montant=None))
        details = " ; ".join(f"{r.montant} (page {r.page}, « {r.ligne} »)" for r in non_nuls)
        conflits.append(f"{case} : plusieurs montants, à trancher : {details}")
    return choisis, sorted(vides - set(retenus)), conflits


def controler(releves: list[Releve]) -> list[str]:
    """Recoupements internes au document. Les tolérances couvrent les arrondis à l'euro des émetteurs."""
    m = {r.case: r.montant for r in releves if r.montant is not None}
    alertes = []
    if all(f"L11{n}" in m for n in (1, 2, 4)):
        attendu = m["L111"] - m["L112"] - m.get("L113", Decimal(0))
        if abs(attendu - m["L114"]) > 2:
            alertes.append(f"2044 : 111 − 112 − 113 = {attendu}, mais la ligne 114 indique {m['L114']}")
    if "4BA" in m and "L114" in m and abs(m["4BA"] - m["L114"]) > 1:
        alertes.append(f"4BA ({m['4BA']}) différent de la ligne 114 ({m['L114']})")
    if "4BL" in m and "8TK" in m and m["8TK"] < m["4BL"]:
        alertes.append(f"8TK ({m['8TK']}) inférieur à 4BL ({m['4BL']})")
    soumis = m.get("2BH", m.get("2CG"))
    revenus = sum(m.get(case, Decimal(0)) for case in ("2DC", "2TS", "2TR"))
    # En assurance-vie, 2BH et 2CG portent sur les produits du contrat, absents de 2DC, 2TS et 2TR.
    if soumis is not None and not CASES_ASSURANCE_VIE & m.keys() and abs(soumis - revenus) > 2:
        alertes.append(f"2BH ou 2CG ({soumis}) différent de 2DC + 2TS + 2TR ({revenus})")
    if all(case in m for case in ("2UU", "2VV", "2WW")) and abs(m["2VV"] + m["2WW"] - m["2UU"]) > 1:
        alertes.append(f"2VV + 2WW ({m['2VV'] + m['2WW']}) différent de 2UU ({m['2UU']})")
    for releve in releves:
        if releve.case == "2CG" and "2BH" in releve.ligne:
            alertes.append("2CG : le libellé cite aussi 2BH, choisis la case d'après le texte de l'émetteur")
    return alertes


def texte_illisible(texte: str) -> bool:
    """Polices sans correspondance Unicode : la page contient surtout des caractères de contrôle."""
    visibles = [c for c in texte if not c.isspace()]
    lisibles = sum(c.isalnum() or c in ".,;:€%()'-/’" for c in visibles)
    return len(visibles) < 200 or lisibles / len(visibles) < 0.8


def executer(outil: str, *arguments: str) -> str:
    chemin = shutil.which(outil)
    if chemin is None:
        raise FileNotFoundError(outil)
    res = subprocess.run([chemin, *arguments], capture_output=True, check=True)
    return res.stdout.decode("utf-8", errors="replace")


def est_un_scan(pdf: Path, pages: int) -> bool:
    """Une image de la taille d'une page sur au moins la moitié des pages : le texte vient d'une OCR."""
    colonnes = [ligne.split() for ligne in executer("pdfimages", "-list", str(pdf)).splitlines()[2:]]
    pleines = {c[0] for c in colonnes if int(c[3]) * int(c[4]) > 1_500_000}
    return len(pleines) * 2 >= pages


def lire_par_ocr(pdf: Path) -> str:
    """Pages rendues en images puis lues par Tesseract, sur le poste. Les images sont effacées en sortie."""
    langue = "fra" if "fra" in executer("tesseract", "--list-langs").split() else "eng"
    with tempfile.TemporaryDirectory() as dossier:
        executer("pdftoppm", "-r", "300", "-png", str(pdf), str(Path(dossier) / "page"))
        # --psm 4 : une colonne de lignes. Les autres modes inventent des chiffres à partir des bordures.
        return "\f".join(
            executer("tesseract", str(image), "-", "-l", langue, "--psm", "4")
            for image in sorted(Path(dossier).glob("*.png"))
        )


def lire_texte(pdf: Path) -> tuple[str, str]:
    """Texte du PDF, et le motif du passage par l'OCR (« » si le texte d'origine est exploitable)."""
    texte = executer("pdftotext", "-layout", str(pdf), "-")
    if est_un_scan(pdf, max(1, texte.count("\f"))):
        return lire_par_ocr(pdf), "document scanné"
    if texte_illisible(texte):
        return lire_par_ocr(pdf), "texte du PDF illisible"
    return texte, ""


def afficher(retenus: list[Releve], vides: list[str], alertes: list[str]) -> None:
    print("| Case | Montant | Page | Ligne lue |\n|---|---|---|---|")
    for r in retenus:
        montant = "à trancher" if r.montant is None else f"{r.montant} €".replace(".", ",")
        print(f"| {r.case} | {montant} | {r.page} | {r.ligne.replace('|', '/')} |")
    if vides:
        print(f"\nCases imprimées sans montant : {', '.join(vides)}.")
    for alerte in alertes:
        print(f"\n⚠️ {alerte}")


def ecrire_json(chemin: Path, document: str, retenus: list[Releve]) -> None:
    """Ajoute les montants à la liste que lit « calcul_fiscal.py totaux », en remplaçant ce document."""
    anciens = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else []
    lignes = [ligne for ligne in anciens if ligne.get("document") != document]
    lignes += [
        {"document": document, **asdict(r), "montant": None if r.montant is None else float(r.montant)} for r in retenus
    ]
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(lignes, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def a_lire_a_l_oeil(motif: str) -> int:
    print(f"À lire à l'œil : {motif}.", file=sys.stderr)
    return 3


def main() -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("pdf", type=Path)
    analyseur.add_argument("--document", required=True, help="nom court du document dans la synthèse")
    analyseur.add_argument("--regime", choices=["reel", "micro"], default="reel", help="régime des revenus fonciers")
    analyseur.add_argument("--json", type=Path, help="fichier où ajouter les montants")
    args = analyseur.parse_args()
    if not args.pdf.is_file():
        print(f"Fichier introuvable : {args.pdf}", file=sys.stderr)
        return 2
    try:
        texte, ocr = lire_texte(args.pdf)
    except FileNotFoundError as manquant:
        return a_lire_a_l_oeil(f"{manquant} n'est pas installé (poppler pour lire le PDF, tesseract pour un scan)")
    except subprocess.CalledProcessError:
        return a_lire_a_l_oeil("PDF protégé ou endommagé")
    retenus, vides, conflits = retenir(relever(texte), args.regime)
    if not retenus:
        return a_lire_a_l_oeil(f"aucune case reconnue{f' par OCR ({ocr})' if ocr else ''}")
    alertes = conflits + controler(retenus)
    if ocr:
        alertes.insert(0, f"Lu par OCR ({ocr}) : vérifie chaque montant et chaque case sur le document.")
    afficher(retenus, vides, alertes)
    if args.json:
        ecrire_json(args.json, args.document, retenus)
    return 0


if __name__ == "__main__":
    sys.exit(main())
