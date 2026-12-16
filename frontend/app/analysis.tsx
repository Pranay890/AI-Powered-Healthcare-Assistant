import { Measurements } from "./comparison";
import { useState } from "react";
import {
  UploadCloud,
  FileText,
  Sparkles,
  Search,
  LoaderCircle,
  ExternalLink,
  Bookmark,
  Check,
  FlaskConical,
} from "lucide-react";
import {
  Answer,
  Entry,
  Kind,
  Library,
  Source,
  request,
  titleOf,
} from "./model";

export function Analysis({
  kind,
  library,
  complete,
  signed,
}: {
  signed: boolean;
  kind: Kind;
  library: Library;
  complete: (x: Entry) => void;
}) {
  const [linked, setLinked] = useState(false);
  const [date, setDate] = useState("");
  const [code, setCode] = useState("");
  const report = kind === "report";
  const [text, setText] = useState(""),
    [file, setFile] = useState<File | null>(null),
    [cloud, setCloud] = useState(false);
  const [loading, setLoading] = useState(false),
    [error, setError] = useState("");
  function pick(f?: File) {
    if (!f) return;
    if (f.size > 5 * 1024 * 1024) {
      setError("Choose a file up to 5 MB.");
      return;
    }
    setText("");
    setFile(f);
    setError("");
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const body = new FormData();
    if (report && date) body.append("collected", date);
    if (signed) body.append("subject", code);
    body.append("linked", String(linked));
    body.append("kind", kind);
    body.append("cloud", String(cloud));
    if (file) body.append("file", file);
    else body.append("text", text);
    setLoading(true);
    setError("");
    try {
      const data = await request<Answer>("analyze", body);
      complete({
        kind,
        date: Date.now(),
        sample: false,
        title: file?.name || text.trim().slice(0, 66),
        ...data,
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not reach the service.");
    } finally {
      setLoading(false);
    }
  }
  return (
    <div className="workgrid">
      <form onSubmit={submit} className="card pad">
        <h2>{report ? "Add a report" : "Describe symptoms"}</h2>
        <p>Use synthetic examples only. Do not include patient details.</p>
        <fieldset disabled={loading}>
          {signed && (
            <>
              <label className="label">
                Case code
                <input
                  className="field"
                  required
                  pattern="[A-Za-z0-9_\-]+"
                  maxLength={32}
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder="e.g. CASE-12"
                />
              </label>
              <p className="hint">
                Results are saved for your clinic. Reuse the same code for the
                same fictional case.
              </p>
            </>
          )}
          {report && signed && (
            <label className="label">
              Collection date
              <input
                type="date"
                className="field"
                required
                value={date}
                onChange={(e) => setDate(e.target.value)}
              />
            </label>
          )}
          {report && (
            <>
              <label
                className="drop"
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  if (!loading) pick(e.dataTransfer.files[0]);
                }}
              >
                <input
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png"
                  onChange={(e) => {
                    pick(e.target.files?.[0]);
                    e.target.value = "";
                  }}
                />
                {file ? <FileText /> : <UploadCloud />}
                <strong>
                  {file?.name || "Drop a file or click to browse"}
                </strong>
                <small>PDF, JPG or PNG · Up to 5 MB</small>
              </label>
              {file && (
                <button
                  type="button"
                  className="link"
                  onClick={() => setFile(null)}
                >
                  Remove file
                </button>
              )}
            </>
          )}
          {!file && (
            <>
              <label className="label" htmlFor="case">
                {report
                  ? "Or paste report text"
                  : "Symptoms and optional context"}
              </label>
              <textarea
                id="case"
                rows={report ? 5 : 9}
                value={text}
                maxLength={report ? 24000 : 2250}
                onChange={(e) => setText(e.target.value)}
                placeholder={
                  report
                    ? "e.g. Complete blood count, hemoglobin and platelets"
                    : "e.g. Headache and fatigue for two days"
                }
              />
            </>
          )}
          {report && (
            <p className="hint">
              For extraction, use one test per line with the result, unit and
              printed range.
            </p>
          )}
          <label className="check">
            <input
              type="checkbox"
              checked={linked}
              onChange={(e) => setLinked(e.target.checked)}
            />
            Use linked MedlinePlus summaries only
          </label>
          <label className="check">
            <input
              type="checkbox"
              disabled={!library.cloud}
              checked={cloud}
              onChange={(e) => setCloud(e.target.checked)}
            />
            Use Gemini for cited explanations
          </label>
          <p className="hint">
            {!library.cloud
              ? "Gemini is unavailable. Local text search is enabled."
              : cloud
                ? "Your submitted text, matched sources and any image go to Google. Review all generated notes."
                : "Search locally. Image transcription requires Gemini."}
          </p>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <button className="primary" disabled={!text.trim() && !file}>
            {loading ? (
              <LoaderCircle className="spin" />
            ) : cloud ? (
              <Sparkles />
            ) : (
              <Search />
            )}
            {loading
              ? "Reviewing…"
              : cloud
                ? "Generate explanation"
                : "Search references"}
          </button>
        </fieldset>
      </form>
      <div className="card pad">
        <h2>
          <FlaskConical /> Try a sample
        </h2>
        <p>Load an example to see how the library matches relevant sources.</p>
        {(report
          ? [
              "TSH and thyroid function",
              "HbA1c and blood glucose",
              "CBC and white blood cells",
            ]
          : ["Fatigue and headache", "Fever and cough", "Abdominal pain"]
        ).map((t) => (
          <button
            key={t}
            className="example"
            disabled={loading}
            onClick={() => {
              setText(t);
              setFile(null);
              setError("");
            }}
          >
            {t}
          </button>
        ))}
        {report &&
          [
            ["Baseline measurements", "TSH 2.0 mIU/L (0.4 - 4.0)\nHbA1c 5.7 %"],
            [
              "Follow-up measurements",
              "TSH 2.2 mIU/L (0.4 - 4.0)\nHbA1c 5.9 %",
            ],
          ].map(([name, t]) => (
            <button
              key={name}
              disabled={loading}
              className="example"
              onClick={() => {
                setText(t);
                setFile(null);
                setError("");
              }}
            >
              {name}
            </button>
          ))}
        <p className="hint">
          This tool cannot diagnose conditions, assess emergencies or recommend
          treatment.
        </p>
      </div>
    </div>
  );
}

export function SourceView({
  doc,
  saved,
  toggle,
  index,
}: {
  doc: Source;
  saved: boolean;
  toggle: () => void;
  index?: number;
}) {
  return (
    <article className="source" id={index ? "ref-" + index : undefined}>
      <div className="between">
        <h3>
          {index && "[" + index + "] "}
          {titleOf(doc)}
        </h3>
        <button
          className="icon"
          aria-label={saved ? "Remove bookmark" : "Save reference"}
          onClick={toggle}
        >
          <Bookmark fill={saved ? "currentColor" : "none"} />
        </button>
      </div>
      <p>{doc.text}</p>
      {doc.url ? (
        <a href={doc.url} target="_blank" rel="noopener noreferrer">
          Read on MedlinePlus <ExternalLink size={14} />
        </a>
      ) : (
        <small>{doc.source} · Unverified sample</small>
      )}
    </article>
  );
}
const statuses: Record<string, string> = {
  no_match: "No close matches. Try another term from the reference library.",
  local: "Local matches only. No generated explanation.",
  provider_error: "Gemini was unavailable. Only local matches are shown.",
  abstained: "There was too little evidence to write a draft.",
  invalid: "The draft failed citation checks. Only local matches are shown.",
  generated:
    "Gemini draft. Review the cited excerpts before using these notes.",
};
export function Results({
  entry,
  saved,
  toggle,
}: {
  entry: Entry;
  saved: string[];
  toggle: (s: Source) => void;
}) {
  return (
    <>
      <small>
        {entry.subject ||
          (entry.sample ? "Sample analysis" : "Session analysis")}{" "}
        · {new Date(entry.date).toLocaleString()}
      </small>
      <h2>{entry.title}</h2>
      <Measurements entry={entry} />
      <p className="notice">{statuses[entry.status]}</p>
      {entry.notes.map((n, i) => (
        <article key={i}>
          <p>
            {n.explanation} <a href={"#ref-" + n.source_id}>[{n.source_id}]</a>
          </p>
          <blockquote>{n.quote}</blockquote>
        </article>
      ))}
      {entry.sources.length > 0 && (
        <h3 className="sectiontitle">
          <Check />
          Retrieved sources ({entry.sources.length})
        </h3>
      )}
      {entry.sources.map((s, i) => (
        <SourceView
          key={i}
          doc={s}
          index={i + 1}
          saved={saved.includes(s.text)}
          toggle={() => toggle(s)}
        />
      ))}
      {entry.indexVersion && (
        <small>
          {entry.model} · Index {entry.indexVersion.slice(0, 10)} ·{" "}
          {entry.linked ? "Linked summaries" : "Full library"}
        </small>
      )}
      <p className="hint">
        For educational use only. Matches and verified quotations do not
        establish clinical accuracy.
      </p>
    </>
  );
}
