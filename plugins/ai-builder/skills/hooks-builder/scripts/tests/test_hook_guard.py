"""Tests du gabarit de hook. Lancer depuis scripts/ : python3 -m unittest discover -s tests -t ."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

GABARIT = Path(__file__).resolve().parents[2] / "assets" / "hook-guard.py"
spec = importlib.util.spec_from_file_location("hook_guard", GABARIT)
garde = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garde)


class Liens(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.projet = Path(dossier.name) / "projet"
        self.dehors = Path(dossier.name) / "dehors"
        self.projet.mkdir()
        self.dehors.mkdir()

    def juger(self, chemin):
        return garde.classify(chemin, str(self.projet))

    def test_lien_qui_sort_du_projet(self):
        (self.projet / "lien").symlink_to(self.dehors)
        self.assertIsNotNone(self.juger("lien/x"))

    def test_lien_vers_un_fichier_protege_et_fichier_protege_qui_est_un_lien(self):
        (self.projet / "alias").symlink_to(self.projet / ".env")
        self.assertIsNotNone(self.juger("alias"))
        (self.projet / ".env.local").symlink_to(self.projet / "reel")
        self.assertIsNotNone(self.juger(".env.local"))
        self.assertIsNone(self.juger("src/app.py"))


if __name__ == "__main__":
    unittest.main()
