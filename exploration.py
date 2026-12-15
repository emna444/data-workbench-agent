
def explorer_categories(connection, colonne):
    valeur = f"CAST({colonne} AS VARCHAR)"
    lignes = connection.execute(f"""
        WITH frequences AS (
            SELECT {valeur} AS categorie, COUNT(*) AS effectif
            FROM donnees
            WHERE TRIM({valeur}) <> ''
            GROUP BY 1
        )
        SELECT categorie, effectif, SUM(effectif) OVER () AS total
        FROM frequences
        ORDER BY effectif DESC, categorie
        LIMIT 5
    """).fetchall()

    return {
        "type": "categories",
        "total_renseigne": lignes[0][2] if lignes else 0,
        "top_5": [
            {
                "valeur": categorie,
                "effectif": effectif,
                "part_pct": round(100 * effectif / total, 2),
            }
            for categorie, effectif, total in lignes
        ],
    }


def explorer_distribution(connection, colonne):
    valeur = f"CAST({colonne} AS DOUBLE)"
    minimum, maximum, total = connection.execute(f"""
        SELECT MIN({valeur}), MAX({valeur}), COUNT(*)
        FROM donnees
        WHERE isfinite({valeur})
    """).fetchone()

    if total == 0:
        intervalles = {}
    elif minimum == maximum:
        intervalles = {maximum: total}
    else:
        intervalles = connection.execute(f"""
            SELECT histogram({valeur}, equi_width_bins(?, ?, CAST(10 AS BIGINT),
            FALSE))
            FROM donnees
            WHERE isfinite({valeur})
        """, [minimum, maximum]).fetchone()[0]

    return {
        "type": "distribution",
        "total_valeurs_finies": total,
        "minimum": minimum,
        "maximum": maximum,
        "intervalles": [
            {"borne_superieure": borne, "effectif": effectif}
            for borne, effectif in sorted(intervalles.items())
        ],
    }


def explorer_dates(connection, colonne):
    lignes = connection.execute(f"""
        SELECT DATE_TRUNC('month', {colonne}) AS mois,
               COUNT(*) AS effectif,
               COUNT(*) OVER () AS mois_observes
        FROM donnees
        WHERE isfinite({colonne})
        GROUP BY 1
        ORDER BY mois DESC
        LIMIT 60
    """).fetchall()

    return {
        "type": "chronologie",
        "mois_observes": lignes[0][2] if lignes else 0,
        "volume_mensuel": [
            {"mois": mois.strftime("%Y-%m"), "lignes": effectif}
            for mois, effectif, _ in reversed(lignes)
        ],
    }


def explorer_colonne(connection, colonne, type_colonne, *, is_numeric):
    if is_numeric:
        return explorer_distribution(connection, colonne)

    if type_colonne in {"VARCHAR", "BOOLEAN"}:
        return explorer_categories(connection, colonne)

    if type_colonne == "DATE" or type_colonne.startswith("TIMESTAMP"):
        return explorer_dates(connection, colonne)

    return {"type": "profil_standard"}