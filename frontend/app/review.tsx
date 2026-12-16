import { useState } from "react";
import {
  Check,
  ChevronRight,
  Download,
  RefreshCw,
  Send,
  Undo2,
} from "lucide-react";
import { Entry, Member, request } from "./model";
const labels: Record<string, string> = {
  draft: "Draft",
  created: "Created",
  pending: "In review",
  approved: "Approved",
  returned: "Returned",
};
const lastDraft = (item: Entry) =>
  item.events?.filter((x) => x.action === "pending").at(-1)?.comment;
export function Queue({
  history,
  open,
  reload,
}: {
  history: Entry[];
  open: (item: Entry) => void;
  reload: () => Promise<void>;
}) {
  const [tab, setTab] = useState("pending"),
    [busy, setBusy] = useState(false);
  const items = history.filter((x) => x.state === tab);
  return (
    <section className="card pad">
      <div className="between">
        <h2>Clinic activity</h2>
        <button
          className="link"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            try {
              await reload();
            } finally {
              setBusy(false);
            }
          }}
        >
          <RefreshCw className={busy ? "spin" : ""} />
          Refresh
        </button>
      </div>
      <p>
        Authors submit a summary with its sources. A different clinic owner or
        reviewer must check it before export.
      </p>
      <div className="tabs">
        {["draft", "pending", "returned", "approved"].map((key) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            aria-pressed={tab === key}
          >
            {labels[key]} ({history.filter((x) => x.state === key).length})
          </button>
        ))}
      </div>
      {!items.length && <p className="empty">No records in this stage.</p>}
      {items.map((x) => (
        <button className="row" key={x.id} onClick={() => open(x)}>
          <span className="rowname">
            <strong>
              {x.subject} · {x.title}
            </strong>
            <small>
              #{x.id} · {x.events?.[0]?.name} ·{" "}
              {new Date(x.date).toLocaleDateString()}
            </small>
          </span>
          <span className="hint">{x.sources.length} sources</span>
          <ChevronRight />
        </button>
      ))}
    </section>
  );
}
export function Review({
  item,
  user,
  update,
}: {
  item: Entry;
  user: Member;
  update: (x: Entry) => void;
}) {
  const author = item.creator === user.id;
  const submit =
    author &&
    (item.state === "draft" || item.state === "returned") &&
    item.sources.length > 0;
  const decide = !author && item.state === "pending" && user.role !== "staff";
  const [comment, setComment] = useState(
    submit
      ? lastDraft(item) ||
          item.notes
            .map((n) => n.explanation + " [" + n.source_id + "]")
            .join("\n")
      : "",
  );
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function act(action: string) {
    setBusy(true);
    setError("");
    try {
      const path = "cases/" + item.id + "/";
      if (action === "export") {
        const data = await request<object>(path + "export");
        const a = document.createElement("a");
        a.href = URL.createObjectURL(
          new Blob([JSON.stringify(data, null, 2)], {
            type: "application/json",
          }),
        );
        a.download = "approved-" + item.id + ".json";
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      } else
        update(
          await request<Entry>(path + "review", {
            version: item.version,
            action,
            comment,
          }),
        );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="review">
      <h3>Review · {labels[item.state || "draft"]}</h3>
      {item.events?.map((event, i) => (
        <article key={i}>
          <strong>
            {labels[event.action]} · {event.name}
          </strong>
          <small>{new Date(event.created).toLocaleString()}</small>
          {event.comment && <p>{event.comment}</p>}
        </article>
      ))}
      {item.state === "pending" && !decide && (
        <p className="notice">Waiting for an independent reviewer.</p>
      )}
      {item.state === "draft" && !item.sources.length && (
        <p>Find supporting sources in a new analysis before submitting.</p>
      )}
      {(submit || decide) && (
        <>
          <label className="label">
            {submit ? "Summary for review" : "Decision note"}
            <textarea
              value={comment}
              maxLength={2500}
              rows={4}
              onChange={(e) => setComment(e.target.value)}
              placeholder={
                submit
                  ? "Write a summary and cite the matching source numbers."
                  : "Record what you checked or what needs revision."
              }
            />
          </label>
          <div className="reviewbuttons">
            {submit ? (
              <button
                className="primary"
                disabled={busy || !comment.trim()}
                onClick={() => act("submit")}
              >
                <Send />
                Submit for review
              </button>
            ) : (
              <>
                <button
                  className="primary"
                  disabled={busy || !comment.trim()}
                  onClick={() => act("approve")}
                >
                  <Check />
                  Approve summary
                </button>
                <button
                  className="link"
                  disabled={busy || !comment.trim()}
                  onClick={() => act("return")}
                >
                  <Undo2 />
                  Return for edits
                </button>
              </>
            )}
          </div>
        </>
      )}
      {item.state === "approved" && (
        <button
          className="primary"
          disabled={busy}
          onClick={() => act("export")}
        >
          <Download />
          Export approved record
        </button>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
