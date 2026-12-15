import argparse
import json
import os
from pyexpat.errors import messages
from pyexpat.errors import messages
from dotenv import load_dotenv
import duckdb
from google import genai
from pathlib import Path
import plotly.graph_objects as go
from data_quality import prepare_table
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
load_dotenv()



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

def answer_question(csv_path, question,chart_path=None, report_path=None):
    client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    with duckdb.connect() as connection:
        data = connection.read_csv(csv_path, header=True)
        data.create("donnees")
        preparation = prepare_table(connection)
        print(json.dumps(preparation, indent=2, ensure_ascii=False))

        table = connection.table("donnees_preparees")
        schema = dict(zip(table.columns, map(str, table.types)))
        connection.execute("SET enable_external_access = false")
        connection.execute("SET lock_configuration = true")
        instructions = (
            "Réponds en français. Utilise aggregate_data pour calculer la réponse. "
            "Pour un comptage, omets column. Sans regroupement, omets group_by. "
            "Si la question est ambiguë, demande une précision."
            "Si DuckDB renvoie une erreur, utilise-la pour corriger la requête. "
            "Appuie chaque réponse chiffrée sur un résultat SQL réussi. "
        )
        history = [{
            "type": "user_input",
            "content": [{
                "type": "text",
                "text": json.dumps({"table": "donnees", "schema": schema, "question": question}),
            }],
        }]

                
        last_result = None
        max_sql_calls = 3
        trace_sql = []
        for turn in range(max_sql_calls + 1):
            # Le dernier tour sert à répondre à partir des résultats obtenus.
            tools = [SQL_TOOL] if turn < max_sql_calls else []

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
                if chart_path is not None and last_result is not None:
                    export_chart(last_result, question, chart_path)
                answer = response.output_text or "Gemini n'a pas renvoyé de réponse."

                if report_path is not None:
                    report = {
                        "source": Path(csv_path).name,
                        "question": question,
                        "preparation": preparation,
                        "requetes": trace_sql,
                        "dernier_resultat": last_result,
                        "reponse": answer,
                    }
                    report_path.parent.mkdir(parents=True, exist_ok=True)
                    report_path.write_text(
                        json.dumps(report, indent=2, ensure_ascii=False, default=str),
                        encoding="utf-8",
                    )

                return answer

            if not tools or len(calls) != 1:
                return "Cette version accepte un appel SQL par tour."

            call = calls[0]
            history.extend(step.model_dump() for step in steps)
            sql = (call.arguments or {}).get("sql")
            try:
                if call.name != "run_sql":
                    raise ValueError(f"Outil inconnu : {call.name}")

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
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Poser une question sur un CSV.")
    parser.add_argument("csv_path")
    parser.add_argument("question")
    parser.add_argument("--chart", type=Path, help="Chemin du graphique HTML.")
    parser.add_argument("--report", type=Path, help="Chemin du rapport JSON.")
    args = parser.parse_args()
    print(answer_question(args.csv_path, args.question, args.chart, args.report))
