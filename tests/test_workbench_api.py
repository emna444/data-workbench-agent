import os
import unittest
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from expert_eda import Bilan, Recommandation
from workbench.api import app


class WorkbenchApiTest(unittest.TestCase):
    def setUp(self):
        storage = TemporaryDirectory()
        self.addCleanup(storage.cleanup)
        settings = patch.dict(os.environ, {"WORKBENCH_DATA_DIR": storage.name})
        settings.start()
        self.addCleanup(settings.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        response = self.client.post(
            "/api/workspaces",
            files={"file": ("ventes.csv", b"produit,client\nClavier,\nClavier,\nSouris,C01\n", "text/csv")},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.workspace = response.json()
        self.base = f"/api/workspaces/{self.workspace['id']}"

    def test_only_model_proposals_can_be_approved(self):
        self.assertEqual(self.workspace["profil"]["doublons_exacts"], 1)
        self.assertEqual(self.workspace["profil"]["colonnes"][1]["manquantes"], 2)

        model_result = Bilan(
            resume="Un doublon et des identifiants manquants.",
            constats=[],
            recommandations=[
                Recommandation(
                    categorie="nettoyage",
                    colonne=None,
                    action_proposee="Retirer le doublon.",
                    justification="Les lignes de ce fichier sont déjà consolidées.",
                    ids_preuves=["dataset"],
                    code_action="doublons_exacts",
                    minimum=None,
                )
            ],
        )
        with patch("workbench.api.gemini_key", return_value="test"), patch(
            "workbench.api.produire_bilan", return_value=model_result
        ):
            response = self.client.post(f"{self.base}/recommendations", json={})
        self.assertEqual(response.status_code, 200, response.text)
        plan = response.json()
        self.assertEqual(len(plan["recommandations"]), 1)

        rejected = self.client.post(f"{self.base}/prepare", json={
            "plan_id": plan["id"], "decisions": {"invented_action": True},
        })
        self.assertEqual(rejected.status_code, 422)

        refused = self.client.post(f"{self.base}/prepare", json={
            "plan_id": plan["id"], "decisions": {"action_1": False},
        }).json()
        self.assertEqual(refused["lignes_apres"], 3)
        self.assertIsNone(refused["id"])

        prepared = self.client.post(f"{self.base}/prepare", json={
            "plan_id": plan["id"], "decisions": {"action_1": True},
        }).json()
        self.assertEqual(prepared["lignes_apres"], 2)
        contents = self.client.get(prepared["telechargement"]).text
        self.assertIn("Clavier,", contents)

        for preparation_id, expected_count in [(None, 3), (prepared["id"], 2)]:
            question = self.ask_with_sql(preparation_id)
            self.assertEqual(question["dernier_resultat"]["rows"], [[expected_count]])

    def ask_with_sql(self, preparation_id):
        call = SimpleNamespace(
            type="function_call",
            name="run_sql",
            arguments={"sql": "SELECT COUNT(*) AS lignes FROM donnees"},
            id="count_rows",
            model_dump=lambda: {"type": "function_call", "id": "count_rows"},
        )
        client = SimpleNamespace(interactions=SimpleNamespace(create=unittest.mock.Mock(
            side_effect=[
                SimpleNamespace(steps=[call]),
                SimpleNamespace(steps=[], output_text="Le comptage est terminé."),
            ]
        )))
        with patch("workbench.api.gemini_key", return_value="test"), patch(
            "agent.gemini_client", return_value=client
        ):
            response = self.client.post(f"{self.base}/questions", json={
                "question": "Combien de lignes ?", "preparation_id": preparation_id,
            })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()
