# Data Workbench

Data Workbench explore des CSV avec DuckDB. Gemini interprète le profil et propose des transformations. L’interface permet de vérifier ses preuves, d’accepter chaque action, puis de poser des questions sur les données brutes ou préparées.

## Démarrage local

Installe Python 3.12 ou 3.13 et une version de Node compatible avec Vite. Depuis la racine du dépôt sous PowerShell :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn workbench.api:app --host 127.0.0.1 --port 8000
```

Ouvre [Data Workbench en local](http://127.0.0.1:8000) et importe ton CSV depuis l’écran d’accueil.

Pour les recommandations et les questions, définis `GOOGLE_API_KEY` ou `GEMINI_API_KEY` dans le fichier local `.env`. `GEMINI_MODEL` peut définir un autre modèle Gemini compatible. L’exploration DuckDB est disponible dès l’import. Lors d’un appel Gemini, le serveur envoie les éléments du profil ou les résultats de requêtes nécessaires à la réponse.

## Structure

| Emplacement | Rôle |
|---|---|
| `frontend/` | Application React et composants de visualisation |
| `workbench/api.py` | API FastAPI, imports et export des CSV |
| `workbench/preparation.py` | Validation des propositions et application des décisions |
| `workbench/profiling.py`, `workbench/exploration.py` | Profilage et exploration DuckDB |
| `expert_eda.py`, `agent.py` | Recommandations Gemini et questions en SQL |
| `tests/` | Tests Python et API |

Les fichiers et rapports sont stockés sous `reports/workbench/` par défaut. `WORKBENCH_DATA_DIR` permet de choisir un autre emplacement. Le serveur est lancé sur l’interface locale, pour un usage individuel.

En développement, lance l’API ci-dessus et `npm.cmd --prefix frontend run dev` dans un second terminal. Vite transmet les appels API au serveur Python local.

## Vérification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
npm.cmd --prefix frontend run build
```
## Démarrage avec Docker
```powershell
docker build -t data-workbench .
docker run --rm --env-file .env --mount type=volume,source=data-workbench,target=/data -p 127.0.0.1:8081:8000 data-workbench
```