"""Tests du deck.

Lancer depuis le skill : uv run --project scripts python -m unittest discover -s scripts/tests -t scripts
"""

import unittest
from pathlib import Path

import construire_deck as d


def identifiant_note(verso):
    spec = d.Spec("Capitales", "basique", [{"recto": "France", "verso": verso}])
    _, decks = d.construire_paquet(spec, None, Path("."))
    return decks["Capitales"].notes[0].guid


class Reimport(unittest.TestCase):
    def test_corriger_la_reponse_garde_la_meme_note(self):
        self.assertEqual(identifiant_note("Pari"), identifiant_note("Paris"))


if __name__ == "__main__":
    unittest.main()
