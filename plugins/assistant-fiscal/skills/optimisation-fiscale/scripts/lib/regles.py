"""Règles de calcul de l'impôt sur le revenu. Aucun taux ici : tout vient de baremes.json."""

import json
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ZERO = Decimal(0)
UN = Decimal(1)
DEMI = Decimal("0.5")


class ErreurSaisie(ValueError):
    """Donnée d'entrée que le script refuse de calculer."""


@dataclass(frozen=True)
class Foyer:
    revenu: Decimal  # revenu net imposable, après abattement de 10 % et charges déductibles
    parts: Decimal
    couple: bool = False
    parent_isole: bool = False

    @property
    def parts_de_base(self) -> Decimal:
        return Decimal(2) if self.couple else UN


@dataclass(frozen=True)
class Impot:
    au_bareme: Decimal
    apres_plafonnement: Decimal
    decote: Decimal
    net: Decimal
    tmi: Decimal
    plafonne: bool


def charger_annee(chemin: Path, annee: str) -> dict:
    baremes = json.loads(chemin.read_text(encoding="utf-8"), parse_float=Decimal)
    if annee not in baremes:
        raise ErreurSaisie(f"revenus {annee} absents de {chemin.name} ; années disponibles : {', '.join(baremes)}")
    return baremes[annee]


def verifier_foyer(foyer: Foyer) -> None:
    if foyer.revenu < 0:
        raise ErreurSaisie("le revenu imposable ne peut pas être négatif")
    if foyer.parts < foyer.parts_de_base or foyer.parts % Decimal("0.25"):
        raise ErreurSaisie(f"parts invalides : multiple de 0,25, au moins {foyer.parts_de_base}")
    if foyer.couple and foyer.parent_isole:
        raise ErreurSaisie("un parent isolé n'est pas imposé en couple")


def impot_progressif(revenu: Decimal, parts: Decimal, tranches: list[dict]) -> Decimal:
    quotient, total, plancher = revenu / parts, ZERO, ZERO
    for tranche in tranches:
        haut = quotient if tranche["jusqu_a"] is None else min(quotient, Decimal(tranche["jusqu_a"]))
        if haut <= plancher:
            break
        total += (haut - plancher) * Decimal(tranche["taux"])
        plancher = haut
    return total * parts


def taux_marginal(revenu: Decimal, parts: Decimal, tranches: list[dict]) -> Decimal:
    for tranche in tranches:
        if tranche["jusqu_a"] is None or revenu / parts <= tranche["jusqu_a"]:
            return Decimal(tranche["taux"])
    raise ErreurSaisie("la dernière tranche du barème doit avoir « jusqu_a » à null")


def avantage_maximal(foyer: Foyer, regles: dict) -> Decimal:
    supplement = foyer.parts - foyer.parts_de_base
    premiere = min(supplement, UN) if foyer.parent_isole else ZERO
    return (
        premiere * regles["plafond_parent_isole_premiere_part"]
        + (supplement - premiere) / DEMI * regles["plafond_demi_part"]
    )


def calculer_impot(foyer: Foyer, valeurs: dict) -> Impot:
    verifier_foyer(foyer)
    tranches = valeurs["bareme"]
    au_bareme = impot_progressif(foyer.revenu, foyer.parts, tranches)
    minimum = impot_progressif(foyer.revenu, foyer.parts_de_base, tranches)
    minimum -= avantage_maximal(foyer, valeurs["quotient_familial"])
    plafonne = minimum > au_bareme
    apres = max(au_bareme, minimum)
    regle = valeurs["decote"]
    forfait = Decimal(regle["couple" if foyer.couple else "seul"])
    decote = min(apres, max(ZERO, forfait - apres * Decimal(regle["taux"])))
    tmi = taux_marginal(foyer.revenu, foyer.parts_de_base if plafonne else foyer.parts, tranches)
    return Impot(au_bareme, apres, decote, apres - decote, tmi, plafonne)


def variation(foyer: Foyer, delta: Decimal, valeurs: dict) -> Decimal:
    """Impôt net ajouté (ou retiré) quand le revenu imposable varie de delta."""
    modifie = Foyer(max(ZERO, foyer.revenu + delta), foyer.parts, foyer.couple, foyer.parent_isole)
    return calculer_impot(modifie, valeurs).net - calculer_impot(foyer, valeurs).net


def comparer_capital(foyer: Foyer, dividendes: Decimal, interets: Decimal, plus_values: Decimal, valeurs: dict) -> dict:
    brut = dividendes + interets + plus_values
    base = dividendes * (UN - Decimal(valeurs["abattement_dividendes"])) + interets + plus_values
    ir_bareme = variation(foyer, base, valeurs)
    csg = brut * Decimal(valeurs["csg_deductible"])
    avec_capital = Foyer(foyer.revenu + base, foyer.parts, foyer.couple, foyer.parent_isole)
    taux = valeurs["prelevements_sociaux"]
    return {
        "pfu": brut * Decimal(valeurs["pfu_taux_ir"]),
        "bareme": ir_bareme,
        "gain_csg": -variation(avec_capital, -csg, valeurs),
        "ps": (dividendes + interets) * Decimal(taux["dividendes_interets"])
        + plus_values * Decimal(taux["plus_values_mobilieres"]),
    }


def gain_per(foyer: Foyer, versement: Decimal, plafond: Decimal, age: int, valeurs: dict) -> dict:
    limite = valeurs["per"]["age_limite_deduction"]
    deductible = ZERO if limite is not None and age >= limite else min(versement, plafond, foyer.revenu)
    return {"deductible": deductible, "gain": -variation(foyer, -deductible, valeurs)}


def resultat_foncier_reel(loyers: Decimal, charges: Decimal, interets: Decimal, plafond: Decimal) -> dict:
    """Les intérêts s'imputent d'abord sur les loyers ; seul le déficit dû aux autres charges va au revenu global."""
    net = loyers - charges - interets
    if net >= 0:
        return {"benefice": net, "revenu_global": ZERO, "report": ZERO}
    deficit_charges = charges - max(ZERO, loyers - interets)
    impute = min(deficit_charges, plafond)
    return {"benefice": ZERO, "revenu_global": impute, "report": -net - impute}


def cout_total(foyer: Foyer, base: Decimal, taux_ps: Decimal, valeurs: dict) -> Decimal:
    return variation(foyer, base, valeurs) + max(ZERO, base) * taux_ps


def base_micro(recettes: Decimal, regle: dict) -> Decimal | None:
    """Base imposable au régime micro, ou None si le plafond de recettes est dépassé."""
    return None if recettes > regle["plafond"] else recettes * (UN - Decimal(regle["abattement"]))


def totaliser(lignes: list[dict]) -> dict[str, dict]:
    """Total par case ; un montant null (illisible) rend la case incomplète au lieu de valoir zéro."""
    cases: dict[str, dict] = {}
    if not isinstance(lignes, list):
        raise ErreurSaisie("le fichier doit contenir une liste de lignes")
    for ligne in lignes:
        if not isinstance(ligne, dict) or not {"document", "case", "montant"} <= ligne.keys():
            raise ErreurSaisie(f"ligne sans « document », « case » ou « montant » : {ligne!r}")
        case = cases.setdefault(ligne["case"].upper(), {"total": ZERO, "detail": [], "incomplet": False})
        montant = ligne["montant"]
        if montant is None:
            case["incomplet"] = True
        elif isinstance(montant, bool) or not isinstance(montant, int | Decimal):
            raise ErreurSaisie(f"montant non numérique en case {ligne['case']} : {montant!r}")
        else:
            case["total"] += montant
        case["detail"].append((ligne["document"], montant))
    return dict(sorted(cases.items()))


def arrondir(montant: Decimal, pas: str = "1") -> Decimal:
    return montant.quantize(Decimal(pas), rounding=ROUND_HALF_UP)
