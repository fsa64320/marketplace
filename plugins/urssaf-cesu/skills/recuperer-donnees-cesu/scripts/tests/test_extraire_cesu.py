"""Tests de l'extraction CESU. Lancer depuis scripts/ : python3 -m unittest discover -s tests -t .

Données inventées.
"""

import contextlib
import http.server
import io
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import extraire_cesu as c

FICHES = [{"periode": "2024-12", "brut": 100}, {"periode": "2025-01", "brut": 200}, {"periode": "2025-02", "brut": 400}]


def tableau(*options):
    with tempfile.TemporaryDirectory() as dossier:
        fichier = Path(dossier) / "reponse.json"
        fichier.write_text(json.dumps(FICHES), encoding="utf-8")
        args = c.analyseur().parse_args(["tableau", "--fichier", str(fichier), *options])
        with contextlib.redirect_stdout(io.StringIO()) as sortie:
            args.action(args)
    return sortie.getvalue()


class Tableau(unittest.TestCase):
    def test_periode_filtre_avant_le_total(self):
        champs = ("--champ", "periode=periode", "--champ", "brut=brut")
        self.assertIn("**600,00 €**", tableau(*champs, "--periode", "2025"))
        self.assertIn("**400,00 €**", tableau(*champs, "--periode", "2025-02"))
        self.assertNotIn("2024", tableau(*champs, "--periode", "2025").split("\n_")[0])

    def test_champ_inexistant_refuse(self):
        with contextlib.redirect_stderr(io.StringIO()) as erreur, self.assertRaises(SystemExit):
            tableau("--champ", "brut=brut", "--champ", "net=netTYPO")
        self.assertIn("netTYPO", erreur.getvalue())


class Curl(unittest.TestCase):
    def test_chaines_ansi_c_de_la_copie_curl(self):
        commande = r"""curl 'https://cesu.urssaf.fr/x' -H $'cookie: a=b\u0021c' --data-raw $'{"n":"l\'\u00e9"}'"""
        requete = c.lire_curl(commande)
        self.assertEqual(requete["entetes"], {"cookie": "a=b!c"})
        self.assertEqual(requete["corps"], '{"n":"l\'é"}')


class Redirection(unittest.TestCase):
    def test_cookie_jamais_envoye_a_un_autre_hote(self):
        recus = []

        class Portail(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/depart":
                    self.send_response(302)
                    self.send_header("Location", f"http://localhost:{self.server.server_port}/ailleurs")
                else:
                    recus.append(self.headers.get("Cookie"))
                    self.send_response(200)
                self.end_headers()

            def log_message(self, *args):
                pass

        serveur = http.server.HTTPServer(("127.0.0.1", 0), Portail)
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        self.addCleanup(serveur.server_close)
        self.addCleanup(serveur.shutdown)
        url = f"http://127.0.0.1:{serveur.server_port}/depart"
        requete = {"url": url, "methode": "GET", "entetes": {"Cookie": "session=fictive"}, "corps": None}
        sans_proxy = mock.patch.dict(os.environ, {"no_proxy": "127.0.0.1,localhost"})
        with sans_proxy, contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            c.envoyer(requete)
        self.assertEqual(recus, [])


if __name__ == "__main__":
    unittest.main()
