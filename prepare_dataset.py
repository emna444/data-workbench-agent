import argparse
from pathlib import Path

import duckdb


def prepare_dataset(csv_path, rules_path):
    with duckdb.connect() as connection:
        connection.read_csv(csv_path, header=True).create("donnees_brutes")
        connection.execute(rules_path.read_text(encoding="utf-8"))

        avant = connection.execute(
            "SELECT COUNT(*) FROM donnees_brutes"
        ).fetchone()[0]

        apres = connection.execute(
            "SELECT COUNT(*) FROM donnees_preparees"
        ).fetchone()[0]

    return {"lignes_brutes": avant, "lignes_preparees": apres}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Appliquer des règles de préparation.")
    parser.add_argument("csv_path")
    parser.add_argument("rules_path", type=Path)
    args = parser.parse_args()
    print(prepare_dataset(args.csv_path, args.rules_path))