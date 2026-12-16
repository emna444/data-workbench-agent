from math import isfinite

import duckdb

from workbench.profiling import quote_identifier


def build_plan(bilan, profile):
    columns = {item["column_name"]: item for item in profile["colonnes"]}
    plan = []
    seen = set()

    for index, recommendation in enumerate(bilan.recommandations, start=1):
        item = recommendation.model_dump()
        code = item["code_action"]
        column = item["colonne"]
        minimum = item["minimum"]
        matches = columns.get(column, {})
        key = (code, column, minimum)
        actionable = False
        affected = None

        if code == "doublons_exacts":
            key = (code,)
            affected = profile["doublons_exacts"]
            actionable = affected > 0
        elif code == "colonne_requise":
            key = (code, column)
            affected = matches.get("manquantes")
            actionable = bool(affected)
        elif code == "controle_minimum":
            actionable = bool(matches) and minimum is not None and isfinite(minimum)

        actionable = actionable and key not in seen
        if actionable:
            seen.add(key)

        plan.append({
            **item,
            "id": f"action_{index}",
            "executable": actionable,
            "lignes_concernees": affected,
        })

    return plan


def apply_plan(csv_path, destination, accepted):
    changes = []
    with duckdb.connect() as connection:
        rows = connection.read_csv(str(csv_path), header=True)
        before = count_rows(rows)

        # Dédupliquer, puis appliquer les filtres aux lignes restantes.
        order = {"doublons_exacts": 0, "colonne_requise": 1, "controle_minimum": 2}
        for action in sorted(accepted, key=lambda item: order[item["code_action"]]):
            count_before = count_rows(rows)
            code = action["code_action"]
            if code == "doublons_exacts":
                rows = rows.distinct()
            else:
                column = quote_identifier(action["colonne"])
                text = f"NULLIF(TRIM(CAST({column} AS VARCHAR)), '')"
                if code == "colonne_requise":
                    rows = rows.filter(f"{text} IS NOT NULL")
                else:
                    value = f"TRY_CAST({text} AS DOUBLE)"
                    minimum = float(action["minimum"])
                    invalid = (
                        f"{text} IS NOT NULL AND "
                        f"({value} IS NULL OR NOT isfinite({value}) OR {value} < {minimum!r})"
                    )
                    rows = rows.filter(f"NOT ({invalid})")

            changes.append({
                "id": action["id"],
                "action": action["action_proposee"],
                "lignes_retirees": count_before - count_rows(rows),
            })

        after = count_rows(rows)
        rows.write_csv(str(destination), header=True)

    return {"lignes_avant": before, "lignes_apres": after, "actions_appliquees": changes}


def count_rows(relation):
    return relation.aggregate("COUNT(*)").fetchone()[0]
