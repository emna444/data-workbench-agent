import {
  ArrowDownToLine, ArrowRight, Check, ChevronDown, CircleAlert, ClipboardList, Code2,
  Database, FileCheck2, MessageSquareText, Sparkles, X,
} from "lucide-react";
import { count, DataTable, display, EmptyState, QueryChart } from "./components.jsx";

const categoryLabels = {
  nettoyage: "Nettoyage",
  imputation: "Imputation",
  feature_engineering: "Variables",
  verification: "Vérification",
};

function Evidence({ identifiers, profile }) {
  return (
    <details className="evidence">
      <summary><ChevronDown size={14} /> Preuves ({identifiers.length})</summary>
      {identifiers.map((id) => {
        const index = Number(id.replace("colonne_", "")) - 1;
        const column = Number.isInteger(index) ? profile.colonnes[index] : null;
        return (
          <div className="evidence-item" key={id}>
            <strong>{column?.column_name || "Fichier importé"}</strong>
            <span>{column
              ? `${column.column_type} · ${count(column.manquantes)} manquantes · ${count(column.approx_unique)} valeurs distinctes estimées`
              : `${count(profile.lignes_avant)} lignes · ${count(profile.doublons_exacts)} doublons exacts`}</span>
          </div>
        );
      })}
    </details>
  );
}

function Recommendation({ item, choice, onChoice, profile, disabled }) {
  return (
    <article className="card recommendation">
      <div className="recommendation-title">
        <div className="recommendation-labels">
          <span className={`badge ${item.executable ? "blue" : "neutral"}`}>
            {categoryLabels[item.categorie] || item.categorie}
          </span>
          {item.colonne && <span className="column-name">{item.colonne}</span>}
        </div>
        <span className={`decision-status ${choice === true ? "accepted" : choice === false ? "declined" : ""}`}>
          {choice === true ? "Acceptée" : choice === false ? "Refusée" : item.executable ? "À valider" : "À examiner"}
        </span>
      </div>
      <h3>{item.action_proposee}</h3>
      <p>{item.justification}</p>
      {item.executable && (
        <div className="impact">
          {item.lignes_concernees == null
            ? <span>Seuil proposé <strong>{display(item.minimum)}</strong></span>
            : <span><strong>{count(item.lignes_concernees)}</strong> lignes concernées dans le fichier brut</span>}
        </div>
      )}
      <div className="recommendation-bottom">
        <Evidence identifiers={item.ids_preuves} profile={profile} />
        {item.executable && (
          <div className="decision-buttons" role="group" aria-label={item.action_proposee}>
            <button type="button" className={`button small ${choice === true ? "positive" : "secondary"}`}
              aria-pressed={choice === true} disabled={disabled} onClick={() => onChoice(item.id, true)}>
              <Check size={16} /> Accepter
            </button>
            <button type="button" className={`button small ${choice === false ? "negative" : "secondary"}`}
              aria-pressed={choice === false} disabled={disabled} onClick={() => onChoice(item.id, false)}>
              <X size={15} /> Refuser
            </button>
          </div>
        )}
      </div>
    </article>
  );
}

export function RecommendationsPage({
  profile, objective, setObjective, plan, decisions, setDecision, preparation,
  busy, gemini, onGenerate, onApply, onQuestion,
}) {
  const executable = plan?.recommandations.filter((item) => item.executable) || [];
  const decided = executable.filter((item) => Object.hasOwn(decisions, item.id)).length;

  return <>
    <form className="card compose-card" onSubmit={(event) => { event.preventDefault(); onGenerate(); }}>
      <label htmlFor="objective">Objectif de l’analyse</label>
      <textarea id="objective" rows={2}
        value={objective} maxLength={2000} onChange={(event) => setObjective(event.target.value)} />
      <div className="compose-footer">
        <span className="muted">{gemini === false ? "Clé Gemini à configurer pour générer un bilan." : "Objectif facultatif"}</span>
        <button className="button primary" disabled={Boolean(busy) || gemini === false}>
          <Sparkles size={16} /> {busy === "recommend" ? "Génération du bilan…" : "Générer le bilan"}
        </button>
      </div>
    </form>

    {plan ? (
      <>
        <article className="card narrative">
          <div className="section-title"><Sparkles size={18} /><h2>Bilan de Gemini</h2></div>
          {plan.objectif && <p className="question-echo">{plan.objectif}</p>}
          <p className="prose">{plan.resume}</p>
          {plan.constats.length > 0 && (
            <details className="findings">
              <summary><ChevronDown size={16} /> Constats et preuves ({plan.constats.length})</summary>
              <ul>{plan.constats.map((finding, index) => (
                <li key={index}>
                  {finding.observation}
                  <Evidence identifiers={finding.ids_preuves} profile={profile} />
                </li>
              ))}</ul>
            </details>
          )}
        </article>

        <section className="action-section" aria-label="Actions proposées">
          <div className="section-title">
            <h2>Actions proposées</h2>
            {executable.length > 0 && <span className="muted">{decided}/{executable.length} décision(s)</span>}
          </div>
          {plan.recommandations.length ? plan.recommandations.map((item) => (
            <Recommendation key={item.id} item={item} choice={decisions[item.id]}
              onChoice={setDecision} profile={profile} disabled={Boolean(busy)} />
          )) : <p className="muted">Gemini n’a proposé aucune action pour cet objectif.</p>}
        </section>

        {executable.length > 0 && (
          <div className="card apply-bar">
            <div>
              <h3>Préparer le fichier</h3>
              <p>{decided === executable.length
                ? "Tes décisions sont prêtes à être appliquées."
                : "Choisis Accepter ou Refuser pour chaque action à valider."}</p>
            </div>
            <button className="button primary" disabled={decided !== executable.length || Boolean(busy)} onClick={onApply}>
              <FileCheck2 size={17} /> {busy === "prepare" ? "Préparation…" : "Appliquer les décisions"}
            </button>
          </div>
        )}

        {preparation && (
          <article className="card narrative">
            <div className="section-title"><Check size={18} /><h2>Bilan de préparation</h2></div>
            <p><strong>{count(preparation.lignes_avant)}</strong> → <strong>{count(preparation.lignes_apres)}</strong> lignes</p>
            {preparation.actions_appliquees.length > 0 && <ul className="applied-list">
              {preparation.actions_appliquees.map((item) => (
                <li key={item.id}>{item.action} <strong>· {count(item.lignes_retirees)} retirées</strong></li>
              ))}
            </ul>}
            <div className="button-row">
              {preparation.telechargement && (
                <a className="button secondary" href={preparation.telechargement}>
                  <ArrowDownToLine size={17} /> Télécharger le CSV préparé
                </a>
              )}
              <button className="button secondary" onClick={onQuestion}>Poser une question <ArrowRight size={16} /></button>
            </div>
          </article>
        )}
      </>
    ) : (
      <article className="card">
        <EmptyState icon={ClipboardList} title="Bilan et actions de préparation"
          description="Gemini s’appuiera sur le profil du fichier pour justifier ses propositions." />
      </article>
    )}
  </>;
}

export function QuestionsPage({
  question, setQuestion, mode, setMode, preparation, result, gemini, busy, onQuestion,
}) {
  return <>
    <form className="card compose-card" onSubmit={(event) => { event.preventDefault(); onQuestion(); }}>
      <label htmlFor="question">Question sur le fichier</label>
      <textarea id="question" rows={3} placeholder="Ex. Quels sont les cinq pays qui ont le plus de lignes de facturation ?"
        value={question} maxLength={4000} onChange={(event) => setQuestion(event.target.value)} />
      <div className="compose-footer">
        <label className="source-select"><Database size={16} />
          <span className="sr-only">Source à interroger</span>
          <select value={mode} onChange={(event) => setMode(event.target.value)}>
            <option value="raw">Données brutes</option>
            {preparation?.id && <option value="prepared">Données préparées</option>}
          </select>
        </label>
        <button className="button primary" disabled={!question.trim() || Boolean(busy) || gemini === false}>
          <Sparkles size={16} /> {busy === "question" ? "Analyse en cours…" : "Interroger l’agent"}
        </button>
      </div>
      {gemini === false && <p className="notice"><CircleAlert size={16} /> Clé Gemini à configurer dans le fichier .env.</p>}
    </form>

    {result ? (
      <>
        <article className="card narrative">
          <div className="section-title">
            <h2>Réponse</h2>
            <span className="badge neutral">{result.mode_donnees === "preparees" ? "Données préparées" : "Données brutes"}</span>
          </div>
          <p className="question-echo">{result.question}</p>
          <p className="prose">{result.reponse}</p>
        </article>
        {result.dernier_resultat && (
          <article className="card dataset-card result-card">
            <div className="card-heading"><h2>Résultat DuckDB</h2></div>
            <DataTable headers={result.dernier_resultat.columns}
              rows={result.dernier_resultat.rows.map((row) => row.map(display))} />
            {result.dernier_resultat.truncated && <p className="table-note">Aperçu limité aux 50 premières lignes.</p>}
            <QueryChart result={result.dernier_resultat} />
          </article>
        )}
        {result.requetes.length > 0 && (
          <details className="card sql-trace">
            <summary><Code2 size={18} /> Requêtes SQL ({result.requetes.length}) <ChevronDown size={17} /></summary>
            {result.requetes.map((item, index) => (
              <div key={index} className="sql-attempt">
                <span className={`badge ${item.erreur ? "amber" : "teal"}`}>{item.erreur ? "Erreur" : "Exécutée"}</span>
                <pre><code>{item.sql || "Requête vide"}</code></pre>
                {item.erreur && <p className="text-amber">{item.erreur}</p>}
              </div>
            ))}
          </details>
        )}
      </>
    ) : (
      <article className="card">
        <EmptyState icon={MessageSquareText} title="Pose une question métier"
          description="Le résultat calculé et les requêtes SQL apparaîtront ici." />
      </article>
    )}
  </>;
}
