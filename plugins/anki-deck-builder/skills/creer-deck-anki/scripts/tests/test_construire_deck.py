"""Tests du deck.

Lancer depuis le skill : uv run --project scripts python -m unittest discover -s scripts/tests -t scripts
"""

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import construire_deck as d


def identifiant_note(verso):
    spec = d.Spec("Capitales", "basique", [{"recto": "France", "verso": verso}])
    _, decks = d.construire_paquet(spec, None, Path("."))
    return decks["Capitales"].notes[0].guid


class Reimport(unittest.TestCase):
    def test_corriger_la_reponse_garde_la_meme_note(self):
        self.assertEqual(identifiant_note("Pari"), identifiant_note("Paris"))


class Coupure:
    """Voix factice : écrit un début de MP3 puis perd le réseau."""

    def __init__(self, *args, **kwargs):
        pass

    async def save(self, chemin):
        Path(chemin).write_bytes(b"debut")
        raise OSError("connexion coupée")


class Audio(unittest.TestCase):
    def test_un_mp3_coupe_ne_reste_pas_en_cache(self):
        async def rien(_):
            pass

        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "a.mp3"
            with (
                mock.patch.object(d.edge_tts, "Communicate", Coupure),
                mock.patch.object(d.asyncio, "sleep", rien),
                self.assertRaises(d.VoixInjoignable),
            ):
                asyncio.run(d._synthetiser("bonjour", chemin, {"voix": "v"}, asyncio.Semaphore(1)))
            self.assertEqual(list(Path(dossier).iterdir()), [])

    def test_changer_le_debit_change_le_fichier(self):
        def nom(debit):
            spec = d.Spec("T", "langue", [{"terme": "un"}], langue={"voix": "v", "debit": debit})
            return d.preparer_audio(spec)[(0, "terme")][1]

        self.assertNotEqual(nom("-10%"), nom("-30%"))


class Texte(unittest.TestCase):
    def test_champ_null_reste_vide(self):
        spec = d.Spec("T", "basique", [{"recto": "Q", "verso": "R", "note": None}])
        self.assertEqual(d.valeurs_note(spec, 0, spec.cartes[0], None), ["Q", "R", "", ""])

    def test_accents_et_ecritures_non_latines(self):
        spec = d.Spec("T", "basique", [], tags=["Été", "日本", "が", "a::b"])
        self.assertEqual(d.tags_carte(spec, {}), ["été", "日本", "が", "a_b"])
        self.assertEqual(d.nom_fichier("Japonais — Été"), "japonais-ete")
        self.assertEqual(d.nom_fichier("日本語"), "日本語")
        self.assertEqual(d.nom_fichier("がぎ"), "がぎ")


if __name__ == "__main__":
    unittest.main()
