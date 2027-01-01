"""Tests de l'extraction. Lancer depuis scripts/ : python3 -m unittest discover -s tests -t .

Tous les documents ci-dessous sont inventés : mise en page imitée, noms et montants fictifs.
"""

import json
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path
from unittest import mock

import extraire_releve as e

IFU_COURTIER = """
Crédit d'impôt sur valeurs étrangères (hors PEA)   2AB          Nom d'usage   DUPONT
Autres crédits d'impôt restituables                2CK          à/c du 27/09/17 avec abattement   2UU
Prélèvement forfaitaire non libératoire            2CK    7     avant le 27/09/17 avec abattement soumis à   2DH
 Revenus distribués éligibles à l'abattement de 40%                                      2DC      40
 Revenus de valeurs mobilières et distributions (crédit d'impôt inclus)                  2TS      15
 Produits susceptibles d'ouvrir droit à CSG déductible                                   2BH      55
"""
IFU_CODES_ESPACES = """
AUTRES CREDITS D'IMPOT RESTITUABLES      2 CK      0      NOM D'USAGE
LIBERATOIRE DEJA VERSE                   2 CK      154    AUTRES PRODUITS SOUMIS A
Revenus ouvrant droit à abattement       2 DC      1 203
Pertes                                   3 VH      0
"""
SCPI_FLECHES = """
   Revenus fonciers imposables   dans les 2044     1 000,50   4BA ➧   1 000,50
   - dont revenus de source étrangère                200,25   4BL ➧     200,25
   Si vous optez pour le micro foncier : recettes n'excédant pas 15 000 €   1 400,00   4BE ➧   1 400,00
   Déficit imputable sur le revenu global                     4BC ➧
   111 Revenus bruts               1 100,00    300,00   A   ➧   1 400,00
   112 Frais et charges              250,00     50,00   B   ➧     300,00
   113 Intérêts d'emprunt             99,50             C   ➧      99,50
   114 Bénéfice (+) ou déficit (-)   750,50    250,00   D   ➧   1 000,50
"""
SCPI_DEUX_REGIMES = """
   Totaux   A   400 €   B   150 €   C   50 €   D   201 €   E
   Totaux   9€   0€   8TK(1)   30 €   F1   4BK   38 €   8TK   27 €
   Totaux   55 €   17 €   10 €   4EA   28 €   F2   4EB(1)   52 €
   Total dividendes + intérêts (cases 2TR + 2TS)   2BH   26 €
"""
SCPI_ETIQUETTES = """
 2TS : Autres revenus distribués et assimilés                 30,10€    30,10€
 2CG (ou 2BH sur option si dispense PFNL en 2025 + case
 2OP à cocher) : Revenus déjà soumis aux prélèvements         30,10€    30,10€
 sociaux avec CSG déductible
 2CK : Crédit d'impôt égal au prélèvement obligatoire non
                                                               3,85€     3,85€
 libératoire effectué
   •   4BE : revenus fonciers bruts : total de la ligne 111 du tableau page 4
   TOTAL (à reporter en ligne 4EA de votre déclaration principale)   12,16€
"""
ASSURANCE_VIE = """
   Produits des contrats de 8 ans et plus, à répartir       2UU   900
   Primes n'excédant pas 150 000 €                          2VV   600
   Primes excédant 150 000 €                                2WW   200
   Produits, versements avant le 27/09/2017                 2CH   400
   Revenus soumis aux prélèvements sociaux sans CSG déductible   2CG   900
   Autres revenus avec CSG déductible                       2DF   400
"""
REF_LIGNE = """
DÉSIGNATION                                              Ref.Ligne   MONTANT
- Revenus des actions et parts abattement de 40% si option barème          31
- Intérêts et autres produits de placement à revenu fixe   Gains   TR      12
- Revenus déjà soumis aux prélèvements sociaux avec CSG déductible si option barème   43
- Autres revenus déjà soumis aux prélèvements sociaux avec CSG déductible
  CK 5
- Prélèvement forfaitaire non libératoire déjà versé
"""
PAGE_REEL = "Pour les personnes déclarant au régime réel\n l'impôt français   8TK   668 €\n"
PAGE_MICRO = "Pour les personnes déclarant au régime micro-foncier\n l'impôt français   8TK   846 €\n"


def montants(texte, regime="reel"):
    return {r.case: r.montant for r in e.retenir(e.relever(texte), regime)[0]}


class MisesEnPage(unittest.TestCase):
    def test_ifu_de_courtier_et_cases_vides(self):
        self.assertEqual(montants(IFU_COURTIER), {"2CK": 7, "2DC": 40, "2TS": 15, "2BH": 55})
        self.assertEqual(e.retenir(e.relever(IFU_COURTIER), "reel")[1], ["2AB", "2DH", "2UU"])

    def test_codes_espaces_et_zero_non_contradictoire(self):
        self.assertEqual(montants(IFU_CODES_ESPACES), {"2CK": 154, "2DC": 1203, "3VH": 0})

    def test_scpi_avec_fleches(self):
        attendu = {"4BA": D("1000.50"), "4BL": D("200.25"), "L111": 1400, "L112": 300, "L113": D("99.5")}
        self.assertEqual(montants(SCPI_FLECHES), attendu | {"L114": D("1000.50")})
        self.assertEqual(montants(SCPI_FLECHES, "micro"), {"4BE": 1400})

    def test_deux_regimes_sur_une_ligne(self):
        reel = {"8TK": 30, "4EA": 28, "2BH": 26, "L111": 400, "L112": 150, "L113": 50, "L114": 201}
        self.assertEqual(montants(SCPI_DEUX_REGIMES), reel)
        self.assertEqual(montants(SCPI_DEUX_REGIMES, "micro"), {"4BK": 38, "8TK": 27, "4EB": 52, "2BH": 26})

    def test_etiquettes_sur_plusieurs_lignes(self):
        attendu = {"2TS": D("30.10"), "2CG": D("30.10"), "2CK": D("3.85"), "4EA": D("12.16")}
        self.assertEqual(montants(SCPI_ETIQUETTES), attendu)

    def test_deux_regimes_sur_deux_pages(self):
        texte = PAGE_REEL + "\f" + PAGE_MICRO
        self.assertEqual((montants(texte), montants(texte, "micro")), ({"8TK": 668}, {"8TK": 846}))


class Controles(unittest.TestCase):
    def test_montants_contradictoires_non_choisis(self):
        retenus, _, conflits = e.retenir(e.relever("a   2TR   5\n b   2TR   9\n"), "reel")
        self.assertIsNone(retenus[0].montant)
        self.assertIn("2TR : plusieurs montants", conflits[0])

    def test_montant_non_colle_a_l_annee(self):
        self.assertEqual(montants("2TR : intérêts perçus en 2025 150,00 €\n"), {"2TR": D("150.00")})

    def test_point_des_milliers_et_points_de_conduite(self):
        self.assertEqual(montants("2TR : intérêts   1.234,56 €\n"), {"2TR": D("1234.56")})
        self.assertEqual(montants("Revenus   2DC   1.234\n"), {"2DC": 1234})
        self.assertEqual(montants("2TS : revenus .......150 €\n"), {"2TS": 150})

    def test_recoupements(self):
        self.assertEqual(e.controler(e.retenir(e.relever(IFU_COURTIER), "reel")[0]), [])
        faux = SCPI_FLECHES.replace("D   ➧   1 000,50", "D   ➧   1 900,50")
        alertes = e.controler(e.retenir(e.relever(faux), "reel")[0])
        self.assertEqual(len(alertes), 2)

    def test_2cg_dont_le_libelle_cite_2bh(self):
        alertes = e.controler(e.retenir(e.relever(SCPI_ETIQUETTES), "reel")[0])
        self.assertTrue(any("2BH" in a for a in alertes))

    def test_assurance_vie(self):
        retenus = e.retenir(e.relever(ASSURANCE_VIE), "reel")[0]
        self.assertEqual({r.case for r in retenus}, {"2UU", "2VV", "2WW", "2CH", "2CG", "2DF"})
        self.assertEqual(e.controler(retenus), ["2VV + 2WW (800) différent de 2UU (900)"])

    def test_releve_ref_ligne_sans_le_2(self):
        self.assertEqual(montants(REF_LIGNE), {"2DC": 31, "2TR": 12, "2BH": 43, "2CK": 5})
        self.assertEqual(montants(REF_LIGNE.replace("Ref.Ligne", "")), {})

    def test_ocr_pour_un_scan_seulement(self):
        with mock.patch.object(e, "executer", return_value="x " * 300), mock.patch.object(e, "lire_par_ocr") as ocr:
            ocr.return_value = "lu"
            with mock.patch.object(e, "est_un_scan", return_value=False):
                self.assertEqual(e.lire_texte(Path("a.pdf"))[1], "")
            with mock.patch.object(e, "est_un_scan", return_value=True):
                self.assertEqual(e.lire_texte(Path("a.pdf")), ("lu", "document scanné"))

    def test_texte_illisible(self):
        self.assertTrue(e.texte_illisible("\x01\ufffd" * 500))
        self.assertTrue(e.texte_illisible("vide"))
        self.assertFalse(e.texte_illisible(IFU_COURTIER))

    def test_json_remplace_le_meme_document(self):
        with tempfile.TemporaryDirectory() as dossier:
            fichier = Path(dossier) / "montants.json"
            retenus = e.retenir(e.relever(IFU_COURTIER), "reel")[0]
            for document in ("A", "B", "A"):
                e.ecrire_json(fichier, document, retenus)
            lignes = json.loads(fichier.read_text(encoding="utf-8"))
        self.assertEqual([ligne["document"] for ligne in lignes], ["B"] * 4 + ["A"] * 4)


if __name__ == "__main__":
    unittest.main()
