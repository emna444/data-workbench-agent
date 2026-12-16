from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from inspect_dataset import inspect_dataset


class InspectDatasetTests(unittest.TestCase):
    def test_reads_columns_and_counts_data_rows(self):
        with TemporaryDirectory() as directory:
            csv_path = Path(directory) / "ventes.csv"
            csv_path.write_text(
                "facture,produit,quantite,prix\n"
                "F001,Clavier,2,35.00\n"
                "F001,Souris,1,18.50\n"
                "F002,Ecran,1,129.90\n",
                encoding="utf-8",
            )
            result = inspect_dataset(csv_path)

        self.assertEqual(result["columns"], ["facture", "produit", "quantite", "prix"])
        self.assertEqual(result["row_count"], 3)

    def test_rejects_an_empty_file(self):
        with TemporaryDirectory() as directory:
            csv_path = Path(directory) / "empty.csv"
            csv_path.touch()

            with self.assertRaises(ValueError):
                inspect_dataset(csv_path)
