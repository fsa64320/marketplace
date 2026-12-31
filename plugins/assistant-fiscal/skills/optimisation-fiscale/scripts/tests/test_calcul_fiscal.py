"""Tests du calcul fiscal. Lancer depuis scripts/ : python3 -m unittest discover -s tests -t ."""

import argparse
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path

from calcul_fiscal import BAREMES, nombre
from lib import regles as r

SCRIPT = Path(__file__).resolve().parents[1] / "calcul_fiscal.py"
V2025 = r.charger_annee(BAREMES, "2025")
V2026 = r.charger_annee(BAREMES, "2026")


def foyer(revenu, parts=1, couple=False, isole=False):
    return r.Foyer(D(revenu), D(str(parts)), couple, isole)


def lancer(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)


class ExemplesOfficiels(unittest.TestCase):
    def test_service_public_f1419_revenus_2025(self):
        """Impôt avant décote, tableau d'exemples de service-public.gouv.fr (F1419)."""
        cas = [
            (foyer(30000), "2103.99"),
            (foyer(60000, 2, True), "4207.98"),
            (foyer(90000, 2, True), "13207.98"),
            (foyer(60000, 2.5, True), "3410"),
            (foyer(90000, 2.5, True), "11400.98"),
            (foyer(60000, 3, True), "2772"),
            (foyer(90000, 3, True), "9593.98"),
            (foyer(30000, 2, isole=True), "748"),
            (foyer(30000, 2.5, isole=True), "110"),
        ]
        for menage, attendu in cas:
            with self.subTest(menage=menage):
                obtenu = r.calculer_impot(menage, V2025).apres_plafonnement
                self.assertAlmostEqual(obtenu, D(attendu), delta=D("0.05"))

    def test_brochure_2026_bareme_couple_deux_enfants(self):
        self.assertEqual(r.arrondir(r.calculer_impot(foyer(54000, 3, True), V2025).au_bareme), 2112)

    def test_decote_service_public_f34328(self):
        """1 400 € brut, personne seule : décote de 263,50 €."""
        revenu = 11600 + D(1400) / D("0.11")
        self.assertAlmostEqual(r.calculer_impot(foyer(revenu), V2025).net, D("1136.50"), delta=D("0.01"))

    def test_revenus_2026_presse(self):
        """strategie-fiscale.fr : 30 000 € seul, et 90 000 € couple avec deux enfants."""
        self.assertEqual(r.arrondir(r.calculer_impot(foyer(30000), V2026).net), 1984)
        self.assertEqual(r.arrondir(r.calculer_impot(foyer(90000, 3, True), V2026).net), 9211)


class Regles(unittest.TestCase):
    def test_tmi_suit_le_plafonnement(self):
        impot = r.calculer_impot(foyer(90000, 3, True), V2025)
        self.assertTrue(impot.plafonne)
        self.assertEqual(impot.tmi, D("0.30"))

    def test_per_a_cheval_sur_deux_tranches(self):
        res = r.gain_per(foyer(32000), D(6000), D(10000), 45, V2025)
        # 2 421 × 30 % + 3 579 × 11 % = 1 119,99 €, plus la décote récupérée au passage.
        impot_apres = D("0.11") * (26000 - 11600)
        decote = 897 - impot_apres * D("0.4525")
        self.assertAlmostEqual(res["gain"], D("1119.99") + decote, delta=D("0.01"))

    def test_per_plafond_et_age(self):
        self.assertEqual(r.gain_per(foyer(60000), D(6000), D(4000), 45, V2026)["gain"], D(1200))
        self.assertEqual(r.gain_per(foyer(60000), D(6000), D(9000), 70, V2026)["gain"], 0)
        self.assertGreater(r.gain_per(foyer(60000), D(6000), D(9000), 70, V2025)["gain"], 0)

    def test_capital_tmi_30(self):
        res = r.comparer_capital(foyer(50000), D(4000), D(0), D(0), V2025)
        self.assertEqual((res["pfu"], res["bareme"]), (D(512), D(720)))
        self.assertAlmostEqual(res["gain_csg"], D("81.6"))
        self.assertEqual(res["ps"], D(688))

    def test_foncier_interets_hors_revenu_global(self):
        cas = [
            ((10000, 3000, 2000), (5000, 0, 0)),
            ((10000, 15000, 2000), (0, 7000, 0)),
            ((10000, 30000, 2000), (0, 10700, 11300)),
            ((10000, 3000, 12000), (0, 3000, 2000)),
        ]
        for entree, attendu in cas:
            with self.subTest(entree=entree):
                res = r.resultat_foncier_reel(*map(D, entree), D(10700))
                self.assertEqual((res["benefice"], res["revenu_global"], res["report"]), tuple(map(D, attendu)))

    def test_saisies_refusees(self):
        for menage in (foyer(30000, 1, True), foyer(30000, 1.3), foyer(30000, 3, True, True)):
            with self.subTest(menage=menage), self.assertRaises(r.ErreurSaisie):
                r.calculer_impot(menage, V2025)
        with self.assertRaises(r.ErreurSaisie):
            r.charger_annee(BAREMES, "2019")


class Saisie(unittest.TestCase):
    def test_point_suivi_de_trois_chiffres_refuse(self):
        for texte in ("45.000", "1.234.567"):
            with self.subTest(texte=texte), self.assertRaises(argparse.ArgumentTypeError):
                nombre(texte)
        self.assertEqual((nombre("45 000"), nombre("4000.50"), nombre("0,125")), (45000, D("4000.50"), D("0.125")))

    def test_ligne_incomplete_de_totaux(self):
        for lignes in ([{"montant": 1}], [{"case": "2DC", "montant": 1}], ["2DC"], {"case": "2DC"}):
            with self.subTest(lignes=lignes), self.assertRaises(r.ErreurSaisie):
                r.totaliser(lignes)


class LigneDeCommande(unittest.TestCase):
    FOYER = ("--annee", "2026", "--revenu", "50 000", "--parts", "1")

    def test_chaque_calcul(self):
        cas = {
            ("impot",): "Impôt net",
            ("capital", "--dividendes", "4000,50"): "PFU, ",
            ("per", "--versement", "2000", "--plafond", "5000", "--age", "40"): "600 €",
            ("foncier", "--loyers", "9000", "--charges", "1000"): "Micro, ",
            ("foncier", "--loyers", "9000", "--charges", "1000", "--scpi-seules"): "micro-foncier est exclu",
            (
                "meuble",
                "--recettes",
                "9000",
                "--charges",
                "3000",
                "--amortissements",
                "8000",
                "--type",
                "longue_duree",
            ): ("Amortissement non utilisé cette année : 2 000 €"),
        }
        for (commande, *options), attendu in cas.items():
            with self.subTest(commande=commande, options=options):
                res = lancer(commande, *self.FOYER, *options)
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertIn(attendu, res.stdout)

    def test_annee_absente(self):
        res = lancer("impot", "--annee", "2019", "--revenu", "1", "--parts", "1")
        self.assertEqual(res.returncode, 2)
        self.assertIn("années disponibles", res.stderr)

    def test_totaux_et_montant_illisible(self):
        lignes = [
            {"document": "Banque A", "case": "2DC", "montant": 0.1},
            {"document": "Banque B", "case": "2dc", "montant": 1200.2},
            {"document": "Banque B", "case": "2CK", "montant": None},
        ]
        with tempfile.TemporaryDirectory() as dossier:
            fichier = Path(dossier) / "montants.json"
            fichier.write_text(json.dumps(lignes), encoding="utf-8")
            res = lancer("totaux", "--fichier", str(fichier))
        self.assertIn("| 2DC | 1 200,30 € | ✅", res.stdout)
        self.assertIn("| 2CK | au moins 0,00 € | ⚠️ Incomplet", res.stdout)


if __name__ == "__main__":
    unittest.main()
