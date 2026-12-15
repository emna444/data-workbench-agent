from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from inspect_dataset import inspect_dataset


class InspectDatasetTests(unittest.TestCase):
    def test_reads_columns_and_counts_data_rows(self):
        project_root = Path(__file__).resolve().parents[1]
        csv_path = project_root / "examples" / "ventes.csv"

        result = inspect_dataset(csv_path)

        self.assertEqual(result["columns"], ["facture", "produit", "quantite", "prix"])
        self.assertEqual(result["row_count"], 3)

    def test_rejects_an_empty_file(self):
        with TemporaryDirectory() as directory:
            csv_path = Path(directory) / "empty.csv"
            csv_path.touch()

            with self.assertRaises(ValueError):
                inspect_dataset(csv_path)