import argparse
import csv
import json
from pathlib import Path


def inspect_dataset(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        columns = next(reader, [])

        if not columns:
            raise ValueError("Le CSV doit contenir une ligne d’en-tête.")

        row_count = sum(1 for _ in reader)

    return {"columns": columns, "row_count": row_count}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inspecter un fichier CSV.")
    parser.add_argument("csv_path", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect_dataset(args.csv_path), indent=2))