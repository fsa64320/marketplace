#!/usr/bin/env python3
"""Calcule impôt, PFU ou barème, gain PER, foncier, meublé et totaux par case. Sortie en Markdown."""

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from lib import regles as r

BAREMES = Path(__file__).resolve().parents[2] / "verification-legislation" / "references" / "baremes.json"
LIMITES = (
    "Non pris en compte : réductions et crédits d'impôt, abattements spéciaux, invalidité, veuvage avec enfant, "
    "demi-part « case L », abattement outre-mer, CEHR."
)


def nombre(texte: str) -> Decimal:
    compact = texte.replace(" ", "").replace("\u202f", "").replace("\xa0", "")
    if re.fullmatch(r"[1-9]\d{0,2}(\.\d{3})+", compact):
        raise argparse.ArgumentTypeError(f"point ambigu : {texte} ; écrire les milliers sans point")
    try:
        valeur = Decimal(compact.replace(",", "."))
    except InvalidOperation:
        raise argparse.ArgumentTypeError(f"nombre invalide : {texte}") from None
    if not valeur.is_finite() or valeur < 0:
        raise argparse.ArgumentTypeError(f"montant positif attendu : {texte}")
    return valeur


def euros(montant: Decimal, pas: str = "1") -> str:
    return f"{r.arrondir(montant, pas):,} €".replace(",", " ").replace(".", ",")


def pourcent(taux: Decimal) -> str:
    return f"{(taux * 100).normalize():f} %".replace(".", ",")


def tableau(entetes: list[str], lignes: list[list[str]]) -> None:
    print("| " + " | ".join(entetes) + " |")
    print("|" + "---|" * len(entetes))
    for ligne in lignes:
        print("| " + " | ".join(ligne) + " |")


def foyer(args: argparse.Namespace) -> r.Foyer:
    resultat = r.Foyer(args.revenu, args.parts, args.couple, args.parent_isole)
    r.verifier_foyer(resultat)
    return resultat


def cmd_impot(args: argparse.Namespace, valeurs: dict) -> None:
    impot = r.calculer_impot(foyer(args), valeurs)
    lignes = [
        ["Impôt au barème", euros(impot.au_bareme)],
        ["Après plafonnement du quotient familial", euros(impot.apres_plafonnement)],
        ["Décote", euros(impot.decote)],
        ["**Impôt net**", f"**{euros(impot.net)}**"],
        ["Tranche marginale", pourcent(impot.tmi)],
        ["Quotient familial plafonné", "oui" if impot.plafonne else "non"],
    ]
    tableau(["Étape", "Montant"], lignes)


def cmd_capital(args: argparse.Namespace, valeurs: dict) -> None:
    res = r.comparer_capital(foyer(args), args.dividendes, args.interets, args.plus_values, valeurs)
    net_bareme = res["bareme"] - res["gain_csg"]
    lignes = [
        ["Impôt sur le revenu", euros(res["pfu"]), euros(res["bareme"])],
        ["CSG déductible, gain l'année suivante à situation égale", "—", euros(-res["gain_csg"])],
        ["**Total hors prélèvements sociaux**", f"**{euros(res['pfu'])}**", f"**{euros(net_bareme)}**"],
        ["Prélèvements sociaux, identiques", euros(res["ps"]), euros(res["ps"])],
    ]
    tableau(["Composante", "PFU", "Barème (2OP)"], lignes)
    conclure("PFU", res["pfu"], "Barème (cocher 2OP)", net_bareme)


def conclure(nom_a: str, cout_a: Decimal, nom_b: str, cout_b: Decimal) -> None:
    ecart = r.arrondir(abs(cout_a - cout_b))
    if ecart == 0:
        print("\nLes deux options reviennent au même.")
        return
    print(f"\n**Le plus avantageux** : {nom_a if cout_a < cout_b else nom_b}, {euros(ecart)} de moins.")


def cmd_per(args: argparse.Namespace, valeurs: dict) -> None:
    res = r.gain_per(foyer(args), args.versement, args.plafond, args.age, valeurs)
    lignes = [
        ["Versement", euros(args.versement)],
        ["Part déductible", euros(res["deductible"])],
        ["**Économie d'impôt**", f"**{euros(res['gain'])}**"],
    ]
    tableau(["Élément", "Montant"], lignes)
    limite = valeurs["per"]["age_limite_deduction"]
    if limite is not None and args.age >= limite:
        print(f"\nÀ partir de {limite} ans, le versement n'est pas déductible.")


def cmd_foncier(args: argparse.Namespace, valeurs: dict) -> None:
    menage, taux_ps = foyer(args), Decimal(valeurs["prelevements_sociaux"]["revenus_fonciers"])
    cle = "plafond_renovation_energetique" if args.renovation_energetique else "plafond"
    plafond = Decimal(valeurs["deficit_foncier"][cle])
    reel = r.resultat_foncier_reel(args.loyers, args.charges, args.interets, plafond)
    base_reel = reel["benefice"] - reel["revenu_global"]
    cout_reel = r.cout_total(menage, base_reel, taux_ps, valeurs)
    micro = None if args.scpi_seules else r.base_micro(args.loyers, valeurs["micro_foncier"])
    comparer_regimes(micro, base_reel, cout_reel, r.cout_total(menage, micro or r.ZERO, taux_ps, valeurs))
    if reel["report"]:
        print(f"\nDéficit reportable dix ans sur les revenus fonciers : {euros(reel['report'])}.")
    if args.scpi_seules:
        print("\nAvec des parts de SCPI seules, le micro-foncier est exclu.")


def cmd_meuble(args: argparse.Namespace, valeurs: dict) -> None:
    menage, taux_ps = foyer(args), Decimal(valeurs["prelevements_sociaux"]["location_meublee"])
    avant_amortissement = args.recettes - args.charges
    base_reel = max(r.ZERO, avant_amortissement - args.amortissements)
    micro = r.base_micro(args.recettes, valeurs["micro_bic_meuble"][args.type])
    couts = [r.cout_total(menage, base or r.ZERO, taux_ps, valeurs) for base in (base_reel, micro)]
    comparer_regimes(micro, base_reel, couts[0], couts[1])
    reporte = args.amortissements - min(args.amortissements, max(r.ZERO, avant_amortissement))
    if reporte:
        print(f"\nAmortissement non utilisé cette année : {euros(reporte)}.")
    if avant_amortissement < 0:
        print(f"\nDéficit imputable seulement sur des revenus de même nature : {euros(-avant_amortissement)}.")


def comparer_regimes(micro: Decimal | None, base_reel: Decimal, cout_reel: Decimal, cout_micro: Decimal) -> None:
    base = "exclu" if micro is None else euros(micro)
    cout = "—" if micro is None else f"**{euros(cout_micro)}**"
    tableau(
        ["Régime", "Base imposable", "Impôt et prélèvements sociaux"],
        [["Micro", base, cout], ["Réel", euros(base_reel), f"**{euros(cout_reel)}**"]],
    )
    if micro is not None:
        conclure("Micro", cout_micro, "Réel", cout_reel)


def cmd_totaux(args: argparse.Namespace) -> None:
    lignes = json.loads(args.fichier.read_text(encoding="utf-8"), parse_float=Decimal)
    cases = r.totaliser(lignes)
    rendu = []
    for nom, case in cases.items():
        detail = " ; ".join(
            f"{doc} : {'illisible' if montant is None else euros(Decimal(montant), '0.01')}"
            for doc, montant in case["detail"]
        )
        statut = "⚠️ Incomplet, montant illisible" if case["incomplet"] else "✅ À reporter"
        total = euros(case["total"], "0.01")
        rendu.append([nom, f"au moins {total}" if case["incomplet"] else total, statut, detail])
    tableau(["Case", "Total", "Statut", "Détail"], rendu)


CALCULS = {
    "impot": cmd_impot,
    "capital": cmd_capital,
    "per": cmd_per,
    "foncier": cmd_foncier,
    "meuble": cmd_meuble,
}


def analyseur() -> argparse.ArgumentParser:
    commun = argparse.ArgumentParser(add_help=False)
    commun.add_argument("--annee", required=True, help="année des revenus")
    commun.add_argument("--revenu", type=nombre, required=True, help="revenu net imposable, hors revenus étudiés")
    commun.add_argument("--parts", type=nombre, required=True)
    commun.add_argument("--couple", action="store_true", help="mariés ou pacsés, imposition commune")
    commun.add_argument("--parent-isole", action="store_true", help="case T cochée")
    commun.add_argument("--baremes", type=Path, default=BAREMES, help="autre fichier de barèmes")
    racine = argparse.ArgumentParser(description=__doc__)
    sous = racine.add_subparsers(dest="commande", required=True)
    sous.add_parser("impot", parents=[commun], help="impôt du foyer")
    capital = sous.add_parser("capital", parents=[commun], help="PFU ou barème")
    for option in ("--dividendes", "--interets", "--plus-values"):
        capital.add_argument(option, type=nombre, default=r.ZERO)
    per = sous.add_parser("per", parents=[commun], help="économie d'un versement PER")
    per.add_argument("--versement", type=nombre, required=True)
    per.add_argument("--plafond", type=nombre, required=True, help="plafond disponible, avis d'imposition")
    per.add_argument("--age", type=int, required=True)
    options_location(sous, commun)
    totaux = sous.add_parser("totaux", help="total par case de plusieurs documents")
    totaux.add_argument("--fichier", type=Path, required=True, help="JSON : liste de {document, case, montant}")
    return racine


def options_location(sous: argparse._SubParsersAction, commun: argparse.ArgumentParser) -> None:
    foncier = sous.add_parser("foncier", parents=[commun], help="micro-foncier ou réel")
    foncier.add_argument("--loyers", type=nombre, required=True)
    foncier.add_argument("--charges", type=nombre, required=True, help="hors intérêts d'emprunt")
    foncier.add_argument("--interets", type=nombre, default=r.ZERO)
    foncier.add_argument("--scpi-seules", action="store_true", help="aucun bien nu loué en direct")
    foncier.add_argument("--renovation-energetique", action="store_true", help="plafond majoré, travaux éligibles")
    meuble = sous.add_parser("meuble", parents=[commun], help="micro-BIC ou réel (LMNP)")
    meuble.add_argument("--recettes", type=nombre, required=True)
    meuble.add_argument("--charges", type=nombre, required=True)
    meuble.add_argument("--amortissements", type=nombre, required=True)
    meuble.add_argument("--type", choices=["longue_duree", "tourisme_classe", "tourisme_non_classe"], required=True)


def main() -> int:
    args = analyseur().parse_args()
    try:
        if args.commande == "totaux":
            cmd_totaux(args)
            return 0
        CALCULS[args.commande](args, r.charger_annee(args.baremes, args.annee))
    except r.ErreurSaisie as erreur:
        print(f"Erreur : {erreur}", file=sys.stderr)
        return 2
    print(f"\nRevenus {args.annee}. {LIMITES}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
