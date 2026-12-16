import { useEffect, useRef, useState } from "react";
import {
  Activity, ArrowRight, BarChart3, ChevronRight, CircleAlert, Columns3,
  FileSpreadsheet, Files, Layers3, LoaderCircle, MessageSquareText,
  Plus, Rows3, Sparkles, Upload, X,
} from "lucide-react";
import { downloadJson, request, uploadCsv } from "./api.js";
import { count, DatasetTable, fileSize, Metric, ProfileChart, QualityCard } from "./components.jsx";
import { QuestionsPage, RecommendationsPage } from "./analysis.jsx";

const pages = [
  { id: "exploration", label: "Exploration", icon: BarChart3, title: "Exploration des données", description: "Structure, distributions et qualité du fichier importé." },
  { id: "recommendations", label: "Recommandations", icon: Sparkles, title: "Bilan et décisions", description: "Examine les propositions de Gemini et valide les transformations." },
  { id: "questions", label: "Questions", icon: MessageSquareText, title: "Interroger les données", description: "Pose une question en français et retrouve le SQL qui a produit le résultat." },
];

function chooseColumn(columns) {
  return columns.find((column) => column.exploration?.type === "chronologie")?.column_name
    || columns.find((column) => column.exploration?.type === "distribution")?.column_name
    || columns[0]?.column_name || "";
}

function Brand() {
  return (
    <div className="brand">
      <div className="brand-mark" aria-hidden="true"><Layers3 size={21} strokeWidth={1.75} /></div>
      <span className="brand-name">Data Workbench</span>
    </div>
  );
}

export default function App() {
  const [page, setPage] = useState("exploration");
  const [status, setStatus] = useState(null);
  const [workspace, setWorkspace] = useState(null);
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(false);
  const [objective, setObjective] = useState("");
  const [plan, setPlan] = useState(null);
  const [decisions, setDecisions] = useState({});
  const [preparation, setPreparation] = useState(null);
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState("raw");
  const [result, setResult] = useState(null);
  const uploadInput = useRef(null);

  function openWorkspace(next) {
    setWorkspace(next);
    setSelected(chooseColumn(next.profil.colonnes));
    setPage("exploration");
    setObjective("");
    setPlan(null);
    setDecisions({});
    setPreparation(null);
    setQuestion("");
    setMode("raw");
    setResult(null);
  }

  useEffect(() => {
    request("/status").then(setStatus).catch(() => {});
  }, []);

  async function perform(kind, work) {
    if (busy) return;
    setBusy(kind);
    setError("");
    try { await work(); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(""); }
  }

  function importFile(file) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setError("Sélectionne un fichier CSV.");
      return;
    }
    perform("workspace", async () => openWorkspace(await uploadCsv(file)));
  }

  function generate() {
    perform("recommend", async () => {
      const current = await request(`/workspaces/${workspace.id}/recommendations`, {
        method: "POST", data: { objectif: objective },
      });
      setPlan(current);
      setDecisions({});
      setPreparation(null);
      setMode("raw");
      setResult(null);
    });
  }

  function decide(id, choice) {
    setDecisions((current) => ({ ...current, [id]: choice }));
    setPreparation(null);
    setMode("raw");
    setResult(null);
  }

  function apply() {
    perform("prepare", async () => {
      const prepared = await request(`/workspaces/${workspace.id}/prepare`, {
        method: "POST", data: { plan_id: plan.id, decisions },
      });
      setPreparation(prepared);
      setMode(prepared.id ? "prepared" : "raw");
      setResult(null);
    });
  }

  function ask() {
    perform("question", async () => {
      setResult(await request(`/workspaces/${workspace.id}/questions`, {
        method: "POST",
        data: { question, preparation_id: mode === "prepared" ? preparation?.id : null },
      }));
    });
  }

  const active = pages.find((item) => item.id === page);
  const profile = workspace?.profil;
  const missing = profile?.colonnes.reduce((total, column) => total + column.manquantes, 0) || 0;
  const missingColumns = profile?.colonnes.filter((column) => column.manquantes > 0).length || 0;

  return (
    <div className={workspace ? "shell" : "shell shell-intake"}>
      {workspace && <aside className="sidebar">
        <Brand />

        <nav className="navigation" aria-label="Espace de travail">
          {pages.map(({ id, label, icon: Icon }) => (
            <button type="button" key={id} onClick={() => setPage(id)}
              className={page === id ? "nav-item active" : "nav-item"} aria-current={page === id ? "page" : undefined}>
              <Icon size={19} /><span>{label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-file">
            <div className="sidebar-file-icon"><FileSpreadsheet size={16} /></div>
            <div>
              <strong title={workspace.nom}>{workspace.nom}</strong>
              <span>{fileSize(workspace.octets)}</span>
            </div>
          </div>
        </div>
      </aside>}

      <div className="workspace">
        <header className="topbar">
          {workspace ? (
            <div className="breadcrumb"><span>Espace de travail</span>
              <ChevronRight size={14} /><strong>{active.label}</strong>
            </div>
          ) : <Brand />}
          {workspace && <div className="topbar-actions">
            {status && <span className={`provider-status ${status.gemini ? "ready" : ""}`}>
              <i /> {status.gemini ? "Gemini configuré" : "Gemini à configurer"}
            </span>}
            <button type="button" className="button secondary" onClick={() => uploadInput.current?.click()} disabled={Boolean(busy)}>
              <Plus size={17} /> Importer un CSV
            </button>
          </div>}
        </header>
        <input ref={uploadInput} type="file" accept=".csv,text/csv" className="sr-only"
          aria-label="Fichier CSV" tabIndex={-1}
          onChange={(event) => {
            importFile(event.target.files?.[0]);
            event.target.value = "";
          }} />

        <main className={workspace ? "content" : "content intake-content"} onDragOver={(event) => event.preventDefault()}
          onDragEnter={(event) => {
            if (event.dataTransfer.types.includes("Files")) setDragging(true);
          }}>
          {dragging && <div className="drop-layer" onDragLeave={() => setDragging(false)}
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => {
              event.preventDefault();
              setDragging(false);
              importFile(event.dataTransfer.files[0]);
            }}>
            <div><Upload size={30} /><strong>Dépose ton fichier CSV</strong></div>
          </div>}

          {workspace && <div className="page-heading">
            <div>
              <h1>{active.title}</h1>
              <p>{active.description}</p>
            </div>
            <div className="dataset-pill" title={workspace.nom}>
              <FileSpreadsheet size={16} />
              <span>{workspace.nom}</span>
            </div>
          </div>}

          {error && <div className="error-banner" role="alert">
            <CircleAlert size={18} /> <span>{error}</span>
            <button type="button" className="icon-button" aria-label="Fermer le message" onClick={() => setError("")}><X size={17} /></button>
          </div>}

          {workspace && busy === "workspace" && <div className="card loading-card" role="status">
            <LoaderCircle size={25} className="spin" /> <span>Lecture et profilage du fichier…</span>
          </div>}

          {!workspace && (
            <section className="intake-stage" aria-labelledby="intake-title">
              <div className="intake-intro">
                <h1 id="intake-title">Explorer un jeu de données</h1>
                <p>Importe un CSV pour comprendre ses colonnes, examiner sa qualité et poser tes questions.</p>
              </div>
              <div className="intake-panel">
                <div className="intake-well">
                  <div className="intake-icon" aria-hidden="true"><FileSpreadsheet size={30} strokeWidth={1.45} /></div>
                  {busy === "workspace" ? (
                    <p className="intake-progress" role="status">
                      <LoaderCircle size={18} className="spin" /> Analyse du fichier…
                    </p>
                  ) : (
                    <>
                      <h2>Dépose ton fichier ici</h2>
                      <button className="button primary" type="button" onClick={() => uploadInput.current?.click()}>
                        <Upload size={16} /> Choisir un CSV
                      </button>
                      <span className="intake-limit">150 Mio maximum</span>
                    </>
                  )}
                </div>
              </div>
            </section>
          )}

          {profile && busy !== "workspace" && page === "exploration" && (
            <>
              <div className="metric-grid">
                <Metric icon={Rows3} tone="blue" label="Lignes" value={count(profile.lignes_avant)} detail="Données importées" />
                <Metric icon={Columns3} tone="violet" label="Colonnes" value={count(profile.colonnes.length)} detail="Types détectés" />
                <Metric icon={Activity} tone="amber" label="Valeurs manquantes" value={count(missing)} detail={`Sur ${count(missingColumns)} ${missingColumns === 1 ? "colonne" : "colonnes"}`} />
                <Metric icon={Files} tone="teal" label="Doublons exacts" value={count(profile.doublons_exacts)} detail="Copies supplémentaires" />
              </div>
              <div className="chart-row">
                <ProfileChart columns={profile.colonnes} selected={selected} onSelect={setSelected} />
                <QualityCard columns={profile.colonnes} duplicates={profile.doublons_exacts} />
              </div>
              <DatasetTable key={workspace.id} profile={profile} onSelect={setSelected}
                onDownload={() => downloadJson(profile, "profil-exploration.json")} />
              <div className="exploration-footer">
                <button className="button secondary" onClick={() => setPage("recommendations")}>
                  Ouvrir les recommandations <ArrowRight size={16} />
                </button>
              </div>
            </>
          )}

          {profile && busy !== "workspace" && page === "recommendations" && (
            <RecommendationsPage profile={profile} objective={objective} setObjective={setObjective}
              plan={plan} decisions={decisions} setDecision={decide}
              preparation={preparation} busy={busy} gemini={status?.gemini}
              onGenerate={generate} onApply={apply} onQuestion={() => setPage("questions")} />
          )}

          {profile && busy !== "workspace" && page === "questions" && (
            <QuestionsPage question={question} setQuestion={setQuestion} mode={mode} setMode={setMode}
              preparation={preparation} result={result} gemini={status?.gemini} busy={busy} onQuestion={ask} />
          )}
        </main>
      </div>
    </div>
  );
}
