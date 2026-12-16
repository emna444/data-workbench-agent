import json
import logging
import os
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

import duckdb
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agent import analyze_question
from workbench.profiling import profile_dataset
from expert_eda import produire_bilan
from workbench.preparation import apply_plan, build_plan
from workbench.settings import gemini_key

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "frontend" / "dist"
MAX_UPLOAD = 150 * 1024 * 1024
logger = logging.getLogger(__name__)

app = FastAPI(title="Data Workbench API")


class AnalysisRequest(BaseModel):
    objectif: str = Field(default="", max_length=2000)


class PreparationRequest(BaseModel):
    plan_id: UUID
    decisions: dict[str, bool]


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    preparation_id: UUID | None = None


def workspace_root():
    root = Path(os.getenv("WORKBENCH_DATA_DIR", str(ROOT / "reports" / "workbench")))
    root.mkdir(parents=True, exist_ok=True)
    return root


def clean_json(value):
    if isinstance(value, float) and not isfinite(value):
        return None
    if isinstance(value, (tuple, list)):
        return [clean_json(item) for item in value]
    if isinstance(value, dict):
        return {key: clean_json(item) for key, item in value.items()}
    return value


def json_text(value):
    return json.dumps(clean_json(value), ensure_ascii=False, default=str)


def write_json(path, value):
    temporary = path.with_suffix(f".{uuid4().hex}.tmp")
    temporary.write_text(json_text(value), encoding="utf-8")
    temporary.replace(path)


def read_json(path):
    if not path.is_file():
        raise HTTPException(404, "Cet élément n’est plus disponible.")
    return json.loads(path.read_text(encoding="utf-8"))


def create_workspace(csv_path, name, size):
    try:
        profile = profile_dataset(csv_path, inclure_apercu=True)
    except (duckdb.Error, ValueError, UnicodeError) as error:
        logger.info("CSV invalide: %s", error)
        raise HTTPException(422, "Le fichier ne peut pas être lu comme un CSV avec en-tête.") from error

    identifier = uuid4()
    directory = workspace_root() / str(identifier)
    directory.mkdir()
    csv_path.replace(directory / "source.csv")
    workspace = {
        "id": str(identifier),
        "nom": name,
        "octets": size,
        "importe_le": datetime.now(timezone.utc).isoformat(),
        "profil": profile,
    }
    write_json(directory / "workspace.json", workspace)
    return json.loads(json_text(workspace))


def require_gemini():
    if not gemini_key():
        raise HTTPException(503, "Configure GOOGLE_API_KEY ou GEMINI_API_KEY dans le fichier .env.")


@app.get("/api/status")
def status():
    return {"gemini": bool(gemini_key())}


@app.post("/api/workspaces")
def upload_workspace(file: UploadFile = File(...)):
    name = Path((file.filename or "").replace("\\", "/")).name
    if not name.lower().endswith(".csv"):
        raise HTTPException(415, "Sélectionne un fichier CSV.")

    with TemporaryDirectory(dir=workspace_root()) as directory:
        path = Path(directory) / "upload.csv"
        size = 0
        with path.open("wb") as target:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD:
                    raise HTTPException(413, "Le fichier dépasse la limite de 150 Mio.")
                target.write(chunk)
        if not size:
            raise HTTPException(422, "Le fichier est vide.")
        return create_workspace(path, name, size)


@app.get("/api/workspaces/{workspace_id}")
def get_workspace(workspace_id: UUID):
    return read_json(workspace_root() / str(workspace_id) / "workspace.json")


@app.post("/api/workspaces/{workspace_id}/recommendations")
def recommend(workspace_id: UUID, request: AnalysisRequest):
    directory = workspace_root() / str(workspace_id)
    workspace = read_json(directory / "workspace.json")
    require_gemini()
    objective = request.objectif.strip()
    try:
        bilan = produire_bilan(workspace["profil"], objective or None)
    except Exception as error:
        logger.exception("Échec du bilan Gemini")
        raise HTTPException(502, "Gemini n’a pas pu générer le bilan. Réessaie dans un instant.") from error

    plan_id = uuid4()
    plan = {
        "id": str(plan_id),
        "objectif": objective,
        "resume": bilan.resume,
        "constats": [item.model_dump() for item in bilan.constats],
        "recommandations": build_plan(bilan, workspace["profil"]),
    }
    write_json(directory / f"plan-{plan_id}.json", plan)
    return json.loads(json_text(plan))


@app.post("/api/workspaces/{workspace_id}/prepare")
def prepare(workspace_id: UUID, request: PreparationRequest):
    directory = workspace_root() / str(workspace_id)
    workspace = read_json(directory / "workspace.json")
    plan = read_json(directory / f"plan-{request.plan_id}.json")
    eligible = {item["id"]: item for item in plan["recommandations"] if item["executable"]}
    if not eligible or request.decisions.keys() != eligible.keys():
        raise HTTPException(422, "Valide ou refuse chacune des actions exécutables du bilan.")
    accepted = [item for key, item in eligible.items() if request.decisions[key]]
    preparation_id = uuid4()
    destination = directory / f"prepared-{preparation_id}.csv"

    if accepted:
        with TemporaryDirectory(dir=directory) as staging:
            temporary = Path(staging) / "prepared.csv"
            changes = apply_plan(directory / "source.csv", temporary, accepted)
            temporary.replace(destination)
    else:
        count = workspace["profil"]["lignes_avant"]
        changes = {"lignes_avant": count, "lignes_apres": count, "actions_appliquees": []}

    result = {
        **changes,
        "id": str(preparation_id) if accepted else None,
        "decisions": request.decisions,
        "telechargement": (
            f"/api/workspaces/{workspace_id}/prepared/{preparation_id}" if accepted else None
        ),
    }
    return result


@app.get("/api/workspaces/{workspace_id}/prepared/{preparation_id}")
def download(workspace_id: UUID, preparation_id: UUID):
    directory = workspace_root() / str(workspace_id)
    workspace = read_json(directory / "workspace.json")
    path = directory / f"prepared-{preparation_id}.csv"
    if not path.is_file():
        raise HTTPException(404, "Le CSV préparé est indisponible.")
    name = f"{Path(workspace['nom']).stem}-prepare.csv"
    return FileResponse(path, filename=name, media_type="text/csv")


@app.post("/api/workspaces/{workspace_id}/questions")
def question(workspace_id: UUID, request: QuestionRequest):
    directory = workspace_root() / str(workspace_id)
    workspace = read_json(directory / "workspace.json")
    if not request.question.strip():
        raise HTTPException(422, "Saisis une question.")
    require_gemini()
    path = directory / "source.csv"
    if request.preparation_id:
        path = directory / f"prepared-{request.preparation_id}.csv"
        if not path.is_file():
            raise HTTPException(404, "Le CSV préparé est indisponible.")
    try:
        result = analyze_question(str(path), request.question.strip())
    except Exception as error:
        logger.exception("Échec de l’analyse Gemini")
        raise HTTPException(502, "L’agent n’a pas pu répondre. Réessaie dans un instant.") from error
    result["source"] = workspace["nom"]
    result["mode_donnees"] = "preparees" if request.preparation_id else "brutes"
    return json.loads(json_text(result))


if (DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/", include_in_schema=False)
def interface():
    index = DIST / "index.html"
    if not index.is_file():
        raise HTTPException(503, "Construis d’abord l’interface avec npm --prefix frontend run build.")
    return FileResponse(index)
