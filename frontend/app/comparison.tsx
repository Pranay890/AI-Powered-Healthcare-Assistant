import { useState } from "react";
import { Entry, Lab, request } from "./model";
type Change = {
  name: string;
  earlier?: Lab;
  later?: Lab;
  delta: string | null;
  reason: string;
};
type Comparison = { earlier: string; later: string; changes: Change[] };
const read = (x?: Lab) => (x ? x.value + " " + x.unit : "—");
export function Measurements({ entry }: { entry: Entry }) {
  if (!entry.labs) return null;
  return (
    <>
      <h3>
        Extracted measurements {entry.collected && " · " + entry.collected}
      </h3>
      {entry.labs.length ? (
        <div className="tabular">
          <table>
            <thead>
              <tr>
                <th>Test</th>
                <th>Result</th>
                <th>Printed range</th>
              </tr>
            </thead>
            <tbody>
              {entry.labs.map((x) => (
                <tr key={x.line}>
                  <td>
                    <details>
                      <summary>{x.name}</summary>Line {x.line} · {x.evidence}
                    </details>
                  </td>
                  <td>{read(x)}</td>
                  <td>{x.range || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p>No supported measurement rows found.</p>
      )}
      {!!entry.labs.length && (
        <p className="hint">
          Expand each test to verify its source line. Extraction can miss or
          misread values.
        </p>
      )}
    </>
  );
}
export function Compare({
  history,
  open,
}: {
  history: Entry[];
  open: (x: Entry) => void;
}) {
  const list = history.filter((r) => r.collected && r.labs?.length);
  const [first, setFirst] = useState(""),
    [second, setSecond] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Comparison | null>(null);
  const firstReport = list.find((r) => String(r.id) === first);
  const compatible = list.filter(
    (r) =>
      firstReport &&
      r.subject === firstReport.subject &&
      r.collected !== firstReport.collected,
  );
  const options = (items: Entry[]) =>
    items.map((r) => (
      <option key={r.id} value={r.id}>
        {r.subject} · {r.collected} · {r.title} (#{r.id})
      </option>
    ));
  async function compare() {
    setBusy(true);
    setError("");
    try {
      setResult(
        await request<Comparison>(
          "compare?first=" + first + "&second=" + second,
        ),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="card pad">
      <h2>Compare lab results</h2>
      <p>
        Choose two dated reports for one case. Only measurements with matching
        units and exact values have a numeric change.
      </p>
      <fieldset disabled={busy}>
        <div className="pair">
          <label>
            First report
            <select
              className="field"
              value={first}
              onChange={(e) => {
                setFirst(e.target.value);
                setSecond("");
                setResult(null);
                setError("");
              }}
            >
              <option value="">Select a report</option>
              {options(list)}
            </select>
          </label>
          <label>
            Second report
            <select
              className="field"
              value={second}
              disabled={!compatible.length}
              onChange={(e) => {
                setSecond(e.target.value);
                setResult(null);
                setError("");
              }}
            >
              <option value="">Select a different date</option>
              {options(compatible)}
            </select>
          </label>
        </div>
        <button className="primary" onClick={compare} disabled={!second}>
          Compare results
        </button>
      </fieldset>
      {(!list.length || (first && !compatible.length)) && (
        <p className="notice">
          Add two reports with the same case code and different collection
          dates. Use the measurement samples in Report analysis to try it.
        </p>
      )}
      {error && <p className="error">{error}</p>}
      {result && (
        <>
          <div className="tabular">
            <table>
              <thead>
                <tr>
                  <th>Test</th>
                  {[result.earlier, result.later].map((date) => (
                    <th key={date}>
                      <button
                        className="link"
                        onClick={() =>
                          open(
                            list.find(
                              (r) =>
                                [first, second].includes(String(r.id)) &&
                                r.collected === date,
                            )!,
                          )
                        }
                      >
                        {date}
                      </button>
                    </th>
                  ))}
                  <th>Change</th>
                </tr>
              </thead>
              <tbody>
                {result.changes.map((r) => (
                  <tr key={r.name}>
                    <td>{r.name}</td>
                    <td>{read(r.earlier)}</td>
                    <td>{read(r.later)}</td>
                    <td>
                      {r.delta === null
                        ? r.reason
                        : r.delta +
                          " " +
                          (r.later?.unit === "%"
                            ? "percentage points"
                            : r.later?.unit)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="hint">
            Select a date to verify the original extracted rows. Changes are
            arithmetic only.
          </p>
        </>
      )}
    </section>
  );
}
