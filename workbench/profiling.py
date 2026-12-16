import argparse
import json
from pathlib import Path

import duckdb
from workbench.exploration import explorer_colonne
def quote_identifier(name):
    return '"' + name.replace('"', '""') + '"'


def outlier_report(connection, column, profile):
    q25 = profile["q25"]
    q75 = profile["q75"]

    if q25 is None or q75 is None:
        return {"statut": "quartiles indisponibles"}

    q1, q3 = float(q25), float(q75)
    iqr = q3 - q1
    if iqr == 0:
        return {"statut": "écart interquartile nul"}

    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr
    count = connection.execute(
        f"SELECT COUNT(*) FROM donnees WHERE {column} < ? OR {column} > ?",
        [lower, upper],
    ).fetchone()[0]

    return {"signalees": count, "borne_basse": lower, "borne_haute": upper}
def prepare_table(connection):
    source = connection.table("donnees")
    text_replacements = []
    nonempty_conditions = []

    for name, dtype in zip(source.columns, source.types):
        column = quote_identifier(name)
        nonempty_conditions.append(f"{column} IS NOT NULL")

        if str(dtype) == "VARCHAR":
            text_replacements.append(
                f"CASE WHEN TRIM({column}) = '' THEN NULL "
                f"ELSE {column} END AS {column}"
            )

    projection = "*"
    if text_replacements:
        projection += " REPLACE (" + ", ".join(text_replacements) + ")"

    connection.execute(
        f"CREATE TEMP VIEW donnees_normalisees AS SELECT {projection} FROM donnees"
    )

    nonempty = " OR ".join(nonempty_conditions)
    before, nonempty_count = connection.execute(
        f"SELECT COUNT(*), COUNT(*) FILTER (WHERE {nonempty}) "
        "FROM donnees_normalisees"
    ).fetchone()

    connection.execute(
        "CREATE TEMP TABLE donnees_preparees AS "
        f"SELECT DISTINCT * FROM donnees_normalisees WHERE {nonempty}"
    )

    after = connection.execute(
        "SELECT COUNT(*) FROM donnees_preparees"
    ).fetchone()[0]

    return {
        "lignes_avant": before,
        "lignes_vides_retirees": before - nonempty_count,
        "doublons_retires": nonempty_count - after,
        "lignes_apres": after,
    }

def profile_dataset(csv_path, *, preparer=False, inclure_apercu=False):
    with duckdb.connect() as connection:
        connection.read_csv(str(csv_path), header=True).create("donnees")

        summary = connection.execute("SUMMARIZE donnees")
        fields = [column[0] for column in summary.description]
        profiles = [dict(zip(fields, row)) for row in summary.fetchall()]

        row_count = connection.execute("SELECT COUNT(*) FROM donnees").fetchone()[0]
        unique_count = connection.execute(
            "SELECT COUNT(*) FROM (SELECT DISTINCT * FROM donnees) AS uniques"
        ).fetchone()[0]

        missing_conditions = {}
        for profile in profiles:
            name = profile["column_name"]
            column = quote_identifier(name)
            condition = f"{column} IS NULL"
            if profile["column_type"] == "VARCHAR":
                condition += f" OR TRIM({column}) = ''"

            missing_conditions[name] = condition
            profile["manquantes"] = connection.execute(
                f"SELECT COUNT(*) FROM donnees WHERE {condition}"
            ).fetchone()[0]
            profile["manquantes_pct"] = (
                profile["manquantes"] / row_count * 100 if row_count > 0 else None
            )
            
            column_type = profile["column_type"].strip().upper()
            is_numeric = (
                column_type in {
                    "TINYINT", "SMALLINT", "INTEGER", "BIGINT", "HUGEINT",
                    "UTINYINT", "USMALLINT", "UINTEGER", "UBIGINT", "UHUGEINT",
                    "FLOAT", "DOUBLE", "REAL",
                }
                or column_type.startswith("DECIMAL(")
            )
            profile["exploration"] = explorer_colonne(
                connection,
                column,
                column_type,
                is_numeric=is_numeric,
            )
            if is_numeric:
                profile["valeurs_atypiques"] = outlier_report(
                    connection, column, profile
                )

         

        report = {
            "lignes_avant": row_count,
            "doublons_exacts": row_count - unique_count,
            "colonnes": profiles,
        }
        if inclure_apercu:
            report["apercu"] = {
                "colonnes": [profile["column_name"] for profile in profiles],
                "lignes": connection.execute("SELECT * FROM donnees LIMIT 12").fetchall(),
            }
        if preparer:
            report["preparation"] = prepare_table(connection)
            if args.sortie is not None:
                if args.sortie.exists():
                    raise FileExistsError(f"Le fichier existe déjà : {args.sortie}")

                distinct = "DISTINCT " if args.dedoublonner else ""
                sql = f"SELECT {distinct}* FROM donnees"
                if args.requise:
                    filters = [
                        f"NOT ({missing_conditions[name]})" for name in args.requise
                    ]
                    sql += " WHERE " + " AND ".join(filters)

                cleaned = connection.sql(sql)
                report["lignes_apres"] = cleaned.count("*").fetchone()[0]
                args.sortie.parent.mkdir(parents=True, exist_ok=True)
                cleaned.write_csv(str(args.sortie), header=True)

        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Contrôler la qualité d'un CSV.")
    parser.add_argument("csv_path", nargs="?", type=Path)

    parser.add_argument("--requise", action="append", default=[])
    parser.add_argument("--dedoublonner", action="store_true")
    parser.add_argument("--sortie", type=Path)
    args = parser.parse_args()
    if args.sortie is not None:
        if args.sortie.exists():
            raise FileExistsError(f"Le fichier existe déjà : {args.sortie}")

    report = profile_dataset(args.csv_path)
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
