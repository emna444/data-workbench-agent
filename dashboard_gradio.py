from pathlib import Path
from expert_eda import produire_bilan
import gradio as gr
from agent import answer_question
from data_quality import profile_dataset
def confirmer_import(chemin_csv):
    if chemin_csv is None:
        return ""

    fichier = Path(chemin_csv)
    return f"{fichier.name} — {fichier.stat().st_size:,} octets"

def analyser_qualite(chemin_csv):
    if not chemin_csv:
        raise gr.Error("Importe d’abord un fichier CSV.")

    report = profile_dataset(chemin_csv)
    resume = (
        f"**Lignes :** {report['lignes_avant']:,}  \n"
        f"**Doublons exacts :** {report['doublons_exacts']:,}"
    )

    lignes = []

    for profil in report["colonnes"]:
        atypiques = profil.get("valeurs_atypiques") or {}

        lignes.append([
            profil["column_name"],
            profil["column_type"],
            profil["manquantes"],
            profil.get("manquantes_pct"),
            profil.get("approx_unique"),
            profil.get("min"),
            profil.get("q25"),
            profil.get("q50"),
            profil.get("q75"),
            profil.get("max"),
            profil.get("avg"),
            profil.get("std"),
            atypiques.get("signalees", atypiques.get("statut", "—")),
        ])

    tableau = {
        "headers": [
            "Colonne", "Type", "Manquantes", "% manquantes",
            "Valeurs distinctes (approx.)", "Min", "Q1", "Médiane",
            "Q3", "Max", "Moyenne", "Écart-type", "Atypiques",
        ],
        "data": lignes,
    }
    return (
        resume,
        gr.Dataframe(value=tableau, visible=True),
        {"chemin": str(chemin_csv), "rapport": report},
    )
def generer_bilan(chemin_csv, objectif):
    if not chemin_csv:
            raise gr.Error("Importe d’abord un fichier CSV.")
    
    report = profile_dataset(chemin_csv)
    resume = (
            f"**Lignes :** {report['lignes_avant']:,}  \n"
            f"**Doublons exacts :** {report['doublons_exacts']:,}"
        )
    
    lignes = []
    
    for profil in report["colonnes"]:
            atypiques = profil.get("valeurs_atypiques") or {}
    
            lignes.append([
                profil["column_name"],
                profil["column_type"],
                profil["manquantes"],
                profil.get("manquantes_pct"),
                profil.get("approx_unique"),
                profil.get("min"),
                profil.get("q25"),
                profil.get("q50"),
                profil.get("q75"),
                profil.get("max"),
                profil.get("avg"),
                profil.get("std"),
                atypiques.get("signalees", atypiques.get("statut", "—")),
            ])
    
            tableausummary = {
            "headers": [
                "Colonne", "Type", "Manquantes", "% manquantes",
                "Valeurs distinctes (approx.)", "Min", "Q1", "Médiane",
                "Q3", "Max", "Moyenne", "Écart-type", "Atypiques",
            ],
            "data": lignes,
        }
            exploration = {"chemin": str(chemin_csv), "rapport": report}
    if not chemin_csv or not exploration:
        raise gr.Error("Analyse d’abord la qualité du fichier.")

    if str(chemin_csv) != exploration["chemin"]:
        raise gr.Error("Le fichier a changé. Relance l’analyse de qualité.")

    bilan = produire_bilan(exploration["rapport"], objectif or None)

    texte = f"### Bilan\n\n{bilan.resume}"
    if bilan.constats:
        constats = [
            f"- {item.observation} ({', '.join(item.ids_preuves)})"
            for item in bilan.constats
        ]
        texte += "\n\n### Constats\n\n" + "\n".join(constats)

    lignes = [
        [
            item.categorie,
            item.colonne or "Dataset entier",
            item.action_proposee,
            item.justification,
            ", ".join(item.ids_preuves),
        ]
        for item in bilan.recommandations
    ]

    if not lignes:
        texte += "\n\nAucune action recommandée pour cet objectif."

    tableau = {
        "headers": ["Catégorie", "Colonne", "Action proposée", "Pourquoi", "Preuves"],
        "data": lignes,
    }
    return texte, gr.Dataframe(value=tableau, visible=bool(lignes)),gr.Dataframe(value=tableausummary, visible=True)
with gr.Blocks(title="Data Workbench") as demo:
    gr.Markdown("# Data Workbench")
    with gr.Row():
        with gr.Column(scale=1):
            csv_upload = gr.File(
                label="Importer un CSV",
                file_types=[".csv"],
                type="filepath",
            )
            fichier_recu = gr.Textbox(label="Fichier reçu", interactive=False)

    csv_upload.change(
        fn=confirmer_import,
        inputs=csv_upload,
        outputs=fichier_recu,
    )


    
    objectif = gr.Textbox(
        label="Objectif de l’analyse (facultatif)",
        placeholder="Ex. Comprendre les ventes par pays",
    )
    bouton_bilan = gr.Button("Générer le bilan")
    etat_exploration = gr.State()

    resume_qualite = gr.Markdown()
    tableausummary = gr.Dataframe(label="Qualité par colonne",visible=False, interactive=False)

    bilan_affiche = gr.Markdown()
    recommandations = gr.Dataframe(
        label="Actions proposées",
        interactive=False,
        visible=False,
    )

    bouton_bilan.click(
        fn=generer_bilan,
        inputs=[csv_upload, objectif],
        outputs=[bilan_affiche, recommandations, tableausummary],
        loading="Génération du bilan...",
    )

if __name__ == "__main__":
    demo.launch()