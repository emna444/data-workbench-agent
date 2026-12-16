import { useState } from "react";
import { ArrowDownToLine, BarChart3, Database, Layers3, Search, Table2 } from "lucide-react";

const integers = new Intl.NumberFormat("fr-FR");
const decimals = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });
export const count = (value) => integers.format(value ?? 0);
export const number = (value) => (value == null ? "—" : decimals.format(value));
export const pct = (value) => (value == null ? "—" : `${number(value)} %`);

export function display(value) {
  if (value == null || value === "") return "—";
  if (typeof value === "number") return number(value);
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export function fileSize(bytes) {
  if (bytes >= 1_000_000) return `${number(bytes / 1_000_000)} Mo`;
  if (bytes >= 1_000) return `${number(bytes / 1_000)} Ko`;
  return `${count(bytes)} octets`;
}

export function EmptyState({ icon: Icon = Database, title, description, children }) {
  return (
    <div className="empty">
      <div className="empty-icon"><Icon size={24} /></div>
      <h2>{title}</h2>
      {description && <p>{description}</p>}
      {children}
    </div>
  );
}

export function Metric({ icon: Icon, tone, label, value, detail }) {
  return (
    <article className="metric card">
      <div className={`metric-icon ${tone}`}><Icon size={18} /></div>
      <span className="metric-label">{label}</span>
      <strong>{value}</strong>
      <span className="metric-detail">{detail}</span>
    </article>
  );
}

function VerticalChart({ points, label }) {
  const max = Math.max(...points.map((point) => point.value), 1);
  const estimate = max / 5;
  const magnitude = 10 ** Math.floor(Math.log10(estimate));
  const multiple = [1, 2, 2.5, 5, 10].find((candidate) => candidate >= estimate / magnitude);
  const step = Math.max(1, Math.ceil(magnitude * multiple));
  const ceiling = Math.ceil(max / step) * step;
  const ticks = Array.from({ length: Math.round(ceiling / step) + 1 }, (_, index) => ceiling - index * step);
  const labelStep = Math.max(1, Math.ceil(points.length / 9));
  const narrowLabelStep = Math.max(1, Math.ceil(points.length / 4));

  return (
    <div className="vertical-chart" aria-label={label}>
      <div className="chart-axis" aria-hidden="true">
        {ticks.map((tick) => <span key={tick}>{number(tick)}</span>)}
      </div>
      <div className="chart-plot">
        <div className="chart-grid" aria-hidden="true">
          {ticks.map((tick) => <i key={tick} />)}
        </div>
        <div className="chart-bars">
          {points.map((point, index) => (
            <div className="chart-bar-slot" key={`${point.label}-${index}`}>
              <div
                className="chart-bar"
                style={{ height: `${(point.value / ceiling) * 100}%` }}
                title={`${point.label} · ${number(point.value)}`}
                tabIndex={0}
                aria-label={`${point.label} : ${number(point.value)}`}
              />
              <span className="chart-label" aria-hidden="true"
                data-wide={index % labelStep === 0} data-narrow={index % narrowLabelStep === 0}>
                {point.label}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function RankedBars({ points, percent = false }) {
  const max = percent ? 100 : Math.max(...points.map((point) => point.value), 1);
  return (
    <div className="ranked-bars">
      {points.map((point, index) => (
        <div key={`${point.label}-${index}`} className="ranked-item">
          <div className="ranked-label">
            <span title={point.label}>{point.label}</span>
            <strong>{percent ? pct(point.value) : number(point.value)}</strong>
          </div>
          <div className="ranked-track">
            <span style={{ width: `${Math.min(100, (point.value / max) * 100)}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}

const descriptions = {
  chronologie: ["Volume par mois", "Nombre de lignes par mois observé"],
  distribution: ["Distribution des valeurs", "Nombre de valeurs par intervalle"],
  categories: ["Valeurs les plus fréquentes", "Cinq catégories, classées par effectif"],
};

function columnPoints(exploration) {
  if (exploration.type === "chronologie") {
    return exploration.volume_mensuel.map((item) => ({
      label: item.mois, value: item.lignes,
    }));
  }
  if (exploration.type === "distribution") {
    return exploration.intervalles.map((item) => ({
      label: `≤ ${number(item.borne_superieure)}`, value: item.effectif,
    }));
  }
  return (exploration.top_5 || []).map((item) => ({
    label: item.valeur, value: item.effectif,
  }));
}

export function ProfileChart({ columns, selected, onSelect }) {
  const profile = columns.find((column) => column.column_name === selected);
  const exploration = profile?.exploration || {};
  const [title, subtitle] = descriptions[exploration.type] || ["Exploration par colonne", "Sélectionne une colonne"];
  const points = columnPoints(exploration);
  return (
    <article className="card chart-card">
      <div className="card-heading">
        <div><h2>{title}</h2><p>{subtitle}</p></div>
        <label className="chart-select">
          <span className="sr-only">Colonne à explorer</span>
          <select value={selected} onChange={(event) => onSelect(event.target.value)}>
            {columns.map((column) => (
              <option key={column.column_name} value={column.column_name}>{column.column_name}</option>
            ))}
          </select>
        </label>
      </div>
      {points.length ? (
        exploration.type === "categories"
          ? <RankedBars points={points} />
          : <VerticalChart points={points} label={title} />
      ) : <EmptyState icon={BarChart3} title="Aucune valeur à représenter" />}
      {exploration.type === "chronologie" && exploration.mois_observes > points.length && (
        <p className="table-note">{points.length} derniers mois sur {exploration.mois_observes} mois observés</p>
      )}
    </article>
  );
}

export function QualityCard({ columns, duplicates }) {
  const missing = columns
    .filter((column) => column.manquantes > 0)
    .sort((left, right) => right.manquantes_pct - left.manquantes_pct)
    .slice(0, 5);
  return (
    <article className="card quality-card">
      <div className="card-heading">
        <div><h2>Valeurs manquantes</h2><p>Part des lignes par colonne</p></div>
        <div className="small-icon"><Layers3 size={17} /></div>
      </div>
      {missing.length
        ? <RankedBars percent points={missing.map((column) => ({
            label: column.column_name, value: column.manquantes_pct,
          }))} />
        : <p className="muted quality-empty">Toutes les colonnes sont renseignées.</p>}
      <footer className="quality-footer"><span>Doublons exacts</span><strong>{count(duplicates)}</strong></footer>
    </article>
  );
}

export function DataTable({ headers, rows }) {
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Tableau de données">
      <table>
        <thead><tr>{headers.map((header, index) => <th key={index} scope="col">{header}</th>)}</tr></thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>{row.map((value, cell) => <td key={cell}>{value}</td>)}</tr>
          ))}
        </tbody>
      </table>
      {!rows.length && <p className="table-note">Aucun résultat.</p>}
    </div>
  );
}

function typeTone(column) {
  const kind = column.exploration?.type;
  if (kind === "chronologie") return "violet";
  if (kind === "distribution") return "blue";
  return "neutral";
}

export function DatasetTable({ profile, onSelect, onDownload }) {
  const [mode, setMode] = useState("profil");
  const [search, setSearch] = useState("");
  const columns = profile.colonnes.filter((column) => (
    column.column_name.toLowerCase().includes(search.trim().toLowerCase())
  ));
  return (
    <article className="card dataset-card">
      <div className="card-heading">
        <div className="table-heading">
          <span className="small-icon"><Table2 size={17} /></span>
          <div><h2>Dictionnaire des données</h2><p>{count(profile.colonnes.length)} colonnes détectées</p></div>
        </div>
        <button type="button" className="button secondary small" onClick={onDownload}>
          <ArrowDownToLine size={16} /> Exporter le profil
        </button>
      </div>
      <div className="table-toolbar">
        <div className="segmented" aria-label="Vue des données">
          <button type="button" aria-pressed={mode === "profil"} onClick={() => setMode("profil")}>Profil</button>
          <button type="button" aria-pressed={mode === "apercu"} onClick={() => setMode("apercu")}>Aperçu CSV</button>
        </div>
        {mode === "profil" && (
          <label className="search-field">
            <Search size={16} />
            <input aria-label="Chercher une colonne" placeholder="Chercher une colonne" value={search}
              onChange={(event) => setSearch(event.target.value)} />
          </label>
        )}
      </div>
      {mode === "profil" ? (
        <DataTable
          headers={["Colonne", "Type", "Manquantes", "Distinctes (estim.)", "Min", "Médiane", "Max", "Atypiques"]}
          rows={columns.map((column) => [
            <button type="button" className="column-link" onClick={() => onSelect(column.column_name)}>
              {column.column_name}
            </button>,
            <span className={`badge ${typeTone(column)}`}>{column.column_type}</span>,
            <span className={column.manquantes ? "text-amber" : ""}>{count(column.manquantes)} · {pct(column.manquantes_pct)}</span>,
            display(column.approx_unique),
            display(column.min),
            display(column.q50),
            display(column.max),
            display(column.valeurs_atypiques?.signalees),
          ])}
        />
      ) : (
        <>
          <DataTable headers={profile.apercu.colonnes} rows={profile.apercu.lignes.map((row) => row.map(display))} />
          <p className="table-note">Aperçu des {profile.apercu.lignes.length} premières lignes</p>
        </>
      )}
    </article>
  );
}

export function QueryChart({ result }) {
  if (result.columns.length !== 2 || result.rows.length < 2) return null;
  const points = result.rows.slice(0, 12).map(([label, value]) => ({
    label: display(label),
    value: typeof value === "number" || (typeof value === "string" && value.trim())
      ? Number(value)
      : NaN,
  }));
  if (!points.every((point) => Number.isFinite(point.value) && point.value >= 0)) return null;
  if (new Set(points.map((point) => point.label)).size !== points.length) return null;
  return <RankedBars points={points} />;
}
