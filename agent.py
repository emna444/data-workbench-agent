import argparse
import json
import os
import duckdb
from pathlib import Path
import plotly.graph_objects as go
from workbench.profiling import prepare_table
from workbench.settings import gemini_client
SQL_TOOL = {
    "type": "function",
    "name": "run_sql",
    "description": "Exécute une requête SELECT DuckDB sur la table donnees.",
    "parameters": {
        "type": "object",
        "properties": {
            "sql": {"type": "string", "description": "La requête SQL complète."},
        },
        "required": ["sql"],
    },
}



def run_sql(connection, sql):
    statements = connection.extract_statements(sql)

    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise ValueError("Envoie une seule requête SELECT.")

    print(f"\nSQL exécuté :\n{sql}\n")
    cursor = connection.execute(sql)
    columns = [column[0] for column in cursor.description]
    rows = cursor.fetchmany(51)

    return {
        "columns": columns,
        "rows": rows[:50],
        "truncated": len(rows) > 50,
    }
    
def export_chart(result, question, output_path):
    columns = result["columns"]
    rows = result["rows"]

    if len(columns) != 2 or not rows:
        print("Le graphique nécessite un résultat regroupé avec des valeurs.")
        return

    group_column, value_column = columns
    groups = [str(group) for group, _ in rows]
    values = [float(value) if value is not None else None for _, value in rows]

    title = f"{question} (50 premiers groupes)" if result["truncated"] else question
    figure = go.Figure(go.Bar(x=groups, y=values))
    figure.update_layout(
        title=title,
        xaxis_title=group_column,
        yaxis_title=value_column,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.write_html(str(output_path))
    print(f"Graphique créé : {output_path}")

def analyze_question(csv_path, question, *, preparer=False):
    client = gemini_client()
    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    with duckdb.connect() as connection:
        data = connection.read_csv(csv_path, header=True)
        data.create("donnees")
        preparation = prepare_table(connection) if preparer else None
        table_name = "donnees_preparees" if preparer else "donnees"
        table = connection.table(table_name)
        schema = dict(zip(table.columns, map(str, table.types)))
        connection.execute("SET enable_external_access = false")
        connection.execute("SET lock_configuration = true")
        instructions = (
            "Réponds en français. Utilise run_sql et des requêtes SELECT DuckDB "
            f"sur la table {table_name} pour calculer la réponse. "
            "Si la question est ambiguë, demande une précision. "
            "Si DuckDB renvoie une erreur, utilise-la pour corriger la requête. "
            "Appuie chaque réponse chiffrée sur un résultat SQL réussi. "
        )
        history = [{
            "type": "user_input",
            "content": [{
                "type": "text",
                "text": json.dumps({"table": table_name, "schema": schema, "question": question}),
            }],
        }]

                
        last_result = None
        max_sql_calls = 3
        trace_sql = []
        for turn in range(max_sql_calls + 1):
            # Le dernier tour sert à répondre à partir des résultats obtenus.
            tool = {**SQL_TOOL, "description": f"Exécute un SELECT DuckDB sur {table_name}."}
            tools = [tool] if turn < max_sql_calls else []

            response = client.interactions.create(
                model=model,
                system_instruction=instructions,
                input=history,
                tools=tools,
                store=False,
            )

            steps = response.steps or []
            calls = [step for step in steps if step.type == "function_call"]

            if not calls:
                return {
                    "source": Path(csv_path).name,
                    "question": question,
                    "preparation": preparation,
                    "requetes": trace_sql,
                    "dernier_resultat": last_result,
                    "reponse": response.output_text or "Gemini n'a pas renvoyé de réponse.",
                }

            if not tools or len(calls) != 1:
                raise ValueError("Cette version accepte un appel SQL par tour.")

            call = calls[0]
            history.extend(step.model_dump() for step in steps)
            sql = (call.arguments or {}).get("sql")
            try:
                if call.name != "run_sql" or not isinstance(sql, str):
                    raise ValueError("L'outil run_sql attend une requête SQL.")

                result = run_sql(connection, sql)
                last_result = result
                
            except (ValueError, KeyError, duckdb.Error) as error:
                result = {"error": str(error)}
                last_result = None
                print(f"Erreur SQL renvoyée à Gemini : {error}")
            trace_sql.append({"sql":sql,"statut":"erreur" if "error" in result else "succès","erreur":result.get("error")})
            history.append({
                "type": "function_result",
                "name": call.name,
                "call_id": call.id,
                "result": [{"type": "text", "text": json.dumps(result, default=str)}],
            })


def answer_question(csv_path, question, chart_path=None, report_path=None):
    report = analyze_question(csv_path, question, preparer=True)
    if chart_path is not None and report["dernier_resultat"] is not None:
        export_chart(report["dernier_resultat"], question, chart_path)
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
    return report["reponse"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Poser une question sur un CSV.")
    parser.add_argument("csv_path")
    parser.add_argument("question")
    parser.add_argument("--chart", type=Path, help="Chemin du graphique HTML.")
    parser.add_argument("--report", type=Path, help="Chemin du rapport JSON.")
    args = parser.parse_args()
    print(answer_question(args.csv_path, args.question, args.chart, args.report))
