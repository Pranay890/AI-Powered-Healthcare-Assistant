"use client";
import { useEffect, useRef, useState } from "react";
import {
  LayoutDashboard,
  FileText,
  Stethoscope,
  History,
  BookOpen,
  Bookmark,
  Settings2,
  CircleHelp,
  PanelLeft,
  Search,
  ChevronRight,
  ArrowRight,
  CalendarDays,
  Upload,
  X,
  Menu,
  ShieldCheck,
  Droplets,
  Activity,
  FlaskConical,
  ClipboardList,
  ChevronsUpDown,
  Layers3,
  Plus,
  ArrowUpRight,
  type LucideIcon,
} from "lucide-react";
import {
  Entry,
  Library,
  Page,
  Source,
  request,
  samples,
  titleOf,
  when,
} from "./model";
import { Analysis, Results, SourceView } from "./analysis";
import { Queue, Review } from "./review";
import { Compare } from "./comparison";
import { Account } from "./account";
import { Member, setIdentity } from "./model";
import "./clinic.css";
import { Doctor, Spark } from "./visuals";

const nav: [Page, LucideIcon][] = [
  ["Dashboard", LayoutDashboard],
  ["Report analysis", FileText],
  ["Symptom review", Stethoscope],
  ["History", History],
  ["Compare", Activity],
  ["Review queue", ClipboardList],
  ["Reference library", BookOpen],
  ["Saved", Bookmark],
  ["Settings", Settings2],
  ["Help", CircleHelp],
];
const blank: Library = { sources: [], model: "", cloud: false };
type Modal = Entry | Source | "search" | null;

export default function Workspace() {
  const [user, setUser] = useState<Member | null>(null);
  const [page, setPage] = useState<Page>("Dashboard"),
    [fold, setFold] = useState(false),
    [menu, setMenu] = useState(false);
  const [lib, setLib] = useState<Library>(blank),
    [examples, setExamples] = useState<Entry[]>([]),
    [session, setSession] = useState<Entry[]>([]);
  const [saved, setSaved] = useState<string[]>([]),
    [demo, setDemo] = useState(true),
    [error, setError] = useState("");
  const [modal, setModal] = useState<Modal>(null),
    [query, setQuery] = useState(""),
    [filter, setFilter] = useState("all");
  const [globalQuery, setGlobalQuery] = useState("");
  const [now, setNow] = useState<Date | null>(null),
    [ready, setReady] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    setNow(new Date());
    const tick = setInterval(() => setNow(new Date()), 60000);
    let active = true;
    request<Member | null>("me")
      .then(async (account) => {
        if (!active) return;
        setIdentity(account);
        setUser(account);
        if (account) {
          setDemo(false);
          const state = await request<{ records: Entry[]; saved: string[] }>(
            "history",
          );
          if (active) {
            setSession(state.records);
            setSaved(state.saved);
          }
        } else {
          const list = await request<Entry[]>("examples");
          if (active) setExamples(samples(list));
        }
      })
      .catch(() => setError("Workspace unavailable."))
      .finally(() => setReady(true));
    request<Library>("library")
      .then((x) => {
        if (active) setLib(x);
      })
      .catch(() => setError("The reference service is offline."));
    const hotkey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setGlobalQuery("");
        setModal("search");
      }
      if (e.key === "Escape") setMenu(false);
    };
    window.addEventListener("keydown", hotkey);
    return () => {
      active = false;
      window.removeEventListener("keydown", hotkey);
      clearInterval(tick);
    };
  }, []);
  useEffect(() => {
    const el = dialog.current;
    if (modal && el) {
      el.showModal();
      el.scrollTop = 0;
      if (modal === "search") el.querySelector("input")?.focus();
    } else el?.close();
  }, [modal]);
  async function reload() {
    try {
      const state = await request<{ records: Entry[]; saved: string[] }>(
        "history",
      );
      setSession(state.records);
      setSaved(state.saved);
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }
  function update(item: Entry) {
    setSession((all) => all.map((r) => (r.id === item.id ? item : r)));
    setModal(item);
  }
  function go(p: Page, f = "all") {
    if (user && ["History", "Review queue", "Dashboard", "Compare"].includes(p))
      void reload();
    setMenu(false);
    setPage(p);
    setQuery("");
    setFilter(f);
    setModal(null);
    window.scrollTo(0, 0);
  }
  async function toggle(s: Source) {
    if (user) {
      try {
        await request("bookmark", {
          source: s.text,
          saved: !saved.includes(s.text),
        });
      } catch (e) {
        setError((e as Error).message);
        return;
      }
    }
    setSaved((v) =>
      v.includes(s.text) ? v.filter((x) => x !== s.text) : [...v, s.text],
    );
  }
  const history = [...session, ...(demo ? examples : [])];
  const searching = modal === "search";
  const term = searching ? globalQuery : query;
  const matches = (s: string) =>
    s.toLowerCase().includes(term.toLowerCase().trim());
  const filtered = history.filter(
    (x) =>
      matches(x.title + " " + (x.subject || "")) &&
      (searching || filter === "all" || filter === x.kind),
  );
  const sources = lib.sources.filter((x) => matches(x.text + " " + x.source));
  const home = page === "Dashboard";
  const hr = now?.getHours() ?? 12;
  const metrics: [string, LucideIcon, string, (e: Entry) => number][] = [
    ["Reports analyzed", FileText, "teal", (e) => Number(e.kind === "report")],
    [
      "Symptom reviews",
      Stethoscope,
      "purple",
      (e) => Number(e.kind === "symptoms"),
    ],
    ["Sources retrieved", Layers3, "blue", (e) => e.sources.length],
  ];
  const openSearch = () => {
    setGlobalQuery("");
    setModal("search");
  };
  const sidebar = nav.map(([label, Icon], i) =>
    !user && (label === "Compare" || label === "Review queue") ? null : (
      <div key={label} className={label === "Settings" ? "push" : ""}>
        {i === 0 && <div className="kicker">Workspace</div>}
        {label === "Reference library" && (
          <div className="kicker break">Resources</div>
        )}
        <button
          aria-current={page === label ? "page" : undefined}
          title={label}
          className="nav"
          onClick={() => go(label)}
        >
          <Icon />
          <span>{label}</span>
          {label === "Review queue" && (
            <b>{session.filter((x) => x.state === "pending").length}</b>
          )}
          {label === "Saved" && saved.length > 0 && <b>{saved.length}</b>}
        </button>
      </div>
    ),
  );
  const rows = (entries: Entry[]) =>
    entries.map((item, i) => (
      <button key={i} className="row" onClick={() => setModal(item)}>
        <span
          className={"tile " + (item.kind === "report" ? "teal" : "purple")}
        >
          {item.kind === "report" ? <FileText /> : <Stethoscope />}
        </span>
        <span className="rowname">
          <strong>
            {item.subject && item.subject + " · "}
            {item.title}
          </strong>
          <small>
            {item.kind === "report" ? "Report analysis" : "Symptom review"}
            {item.state && " · " + item.state}
            {!home && item.sample ? " · Sample" : ""}
          </small>
        </span>
        <span className="count">
          <BookOpen />
          {item.sources.length}{" "}
          {item.sources.length === 1 ? "source" : "sources"}
        </span>
        <span className="time">{when(item.date)}</span>
        <ChevronRight className="arrow" />
      </button>
    ));
  const refs = (list: Source[]) =>
    list.map((doc, i) => {
      const pos = lib.sources.indexOf(doc);
      const Icon =
        [Droplets, Activity, FlaskConical, ClipboardList][pos] || BookOpen;
      return (
        <button key={i} className="refrow" onClick={() => setModal(doc)}>
          <span
            className={
              "tile " + (["rose", "blue", "orange", "purple"][pos] || "teal")
            }
          >
            <Icon />
          </span>
          <span className="rowname">
            <strong>{titleOf(doc)}</strong>
            <small>{doc.url ? "MedlinePlus" : doc.source}</small>
          </span>
          <ChevronRight className="arrow" />
        </button>
      );
    });
  const search = (
    <label className="query">
      <Search />
      <input
        aria-label="Search by title or keyword"
        placeholder="Search by title or keyword"
        value={term}
        onChange={(e) =>
          (searching ? setGlobalQuery : setQuery)(e.target.value)
        }
      />
    </label>
  );
  return (
    <div
      className={"shell" + (fold ? " folded" : "") + (menu ? " opened" : "")}
    >
      {menu && (
        <button
          className="shade"
          aria-label="Close menu"
          onClick={() => setMenu(false)}
        />
      )}
      <aside>
        <button
          className="brand"
          onClick={() => go("Dashboard")}
          aria-label="DiagnoSense home"
        >
          <span className="logo" />
          <span>
            Diagno<span>Sense</span>
          </span>
        </button>
        <nav>{sidebar}</nav>
        <button
          className="profile"
          onClick={() => go("Settings")}
          title="Clinic profile"
        >
          <Doctor />
          <span>
            {user?.name || "Dr. Arjun Mehta"}
            <small>{user?.role || "Demo clinician"}</small>
          </span>
          <ChevronsUpDown />
        </button>
      </aside>
      <div className="shellmain">
        <header>
          <button
            className="icon desk"
            aria-label="Collapse sidebar"
            onClick={() => setFold(!fold)}
          >
            <PanelLeft />
          </button>
          <button
            className="icon mobile"
            aria-label="Open menu"
            onClick={() => setMenu(true)}
          >
            <Menu />
          </button>
          <i />
          <strong>{page}</strong>
          <button
            className="searchbar"
            onClick={openSearch}
            aria-label="Search workspace"
          >
            <Search />
            <span>Search workspace</span>
            <kbd>Ctrl K</kbd>
          </button>
          <button className="status" onClick={() => go("Settings")}>
            <span className={lib.sources.length ? "online" : ""} />
            {lib.sources.length
              ? "System online"
              : error
                ? "Offline"
                : "Connecting"}
          </button>
          <button className="access" onClick={() => go("Settings")}>
            {user ? "Account" : "Sign in"}
          </button>
          <i />
          <button
            className="icon"
            title="Help"
            aria-label="Help"
            onClick={() => go("Help")}
          >
            <CircleHelp />
          </button>
        </header>
        <main>
          {error && (
            <div className="notice">
              {error}{" "}
              <button className="link" onClick={() => location.reload()}>
                Reconnect
              </button>
            </div>
          )}
          {home ? (
            <>
              <section className="hero">
                <div className="date">
                  <CalendarDays />
                  {now?.toLocaleDateString("en-US", {
                    weekday: "long",
                    month: "long",
                    day: "numeric",
                    year: "numeric",
                  })}
                </div>
                <h1>
                  Good {hr < 12 ? "morning" : hr < 17 ? "afternoon" : "evening"}
                  , {user?.name || "Dr. Mehta"}
                </h1>
                <p>Review reports and symptoms with source-backed insights.</p>
                <div className="actions">
                  <button onClick={() => go("Report analysis")}>
                    <Upload />
                    Analyze report
                  </button>
                  <button onClick={() => go("Symptom review")}>
                    <Stethoscope />
                    Review symptoms
                  </button>
                </div>
              </section>
              {user && (
                <button
                  className="clinicstrip"
                  onClick={() => go("Review queue")}
                >
                  <ClipboardList />
                  <span>
                    {user.organization} ·{" "}
                    {session.filter((x) => x.state === "pending").length}{" "}
                    awaiting review
                  </span>
                  <ArrowRight />
                </button>
              )}
              <div className="overview between">
                <h2>Activity overview</h2>
                <button onClick={() => go("Settings")} className="demolabel">
                  {user ? "Clinic" : demo ? "Demo data" : "Session only"}
                  <span>·</span>Last 14 days
                </button>
              </div>
              <div className="stats">
                {metrics.map(([label, Icon, tone, value], i) => {
                  const data = Array(14).fill(0);
                  history.forEach((x) => {
                    const age = Math.floor(
                      ((now?.getTime() || Date.now()) - x.date) / 86400000,
                    );
                    if (age < 14) data[13 - Math.max(0, age)] += value(x);
                  });
                  return (
                    <button
                      className={"card metric " + tone}
                      key={tone}
                      onClick={() =>
                        go("History", ["report", "symptoms", "all"][i])
                      }
                    >
                      <div>
                        <span className="tile">
                          <Icon />
                        </span>
                        {label}
                        <ArrowUpRight className="corner" />
                      </div>
                      <div>
                        <b>
                          {ready || !demo
                            ? data.reduce((a, b) => a + b, 0)
                            : "–"}
                        </b>
                        <Spark data={data} />
                      </div>
                    </button>
                  );
                })}
              </div>
            </>
          ) : (
            <div className="between heading">
              <h1>{page}</h1>
              {page === "History" && (
                <button
                  className="primary"
                  onClick={() => go("Report analysis")}
                >
                  <Plus />
                  New report
                </button>
              )}
            </div>
          )}
          {(home || page === "History") && (
            <div className={home ? "columns" : ""}>
              <section className="card panel">
                {home ? (
                  <div className="between paneltitle">
                    <h2>Recent analyses</h2>
                    <button className="link" onClick={() => go("History")}>
                      View all
                      <ArrowRight />
                    </button>
                  </div>
                ) : (
                  <div className="controls">
                    {search}
                    <select
                      aria-label="Filter by type"
                      value={filter}
                      onChange={(e) => setFilter(e.target.value)}
                    >
                      <option value="all">All analyses</option>
                      <option value="report">Reports</option>
                      <option value="symptoms">Symptoms</option>
                    </select>
                  </div>
                )}
                {rows(home ? history.slice(0, 4) : filtered)}
                {!filtered.length && (
                  <p className="empty">
                    {!ready ? "Loading analyses…" : "No analyses found."}
                  </p>
                )}
              </section>
              {home && (
                <section className="card panel">
                  <div className="between paneltitle">
                    <h2>Reference library</h2>
                    <button
                      className="link"
                      onClick={() => go("Reference library")}
                    >
                      Browse
                      <ArrowRight />
                    </button>
                  </div>
                  {refs(lib.sources.slice(0, 4))}
                  {!lib.sources.length && (
                    <p className="empty">
                      {error ? "Library unavailable" : "Opening library…"}
                    </p>
                  )}
                </section>
              )}
            </div>
          )}
          {user && page === "Review queue" && (
            <Queue history={session} open={setModal} reload={reload} />
          )}
          {page === "Compare" && <Compare history={session} open={setModal} />}
          {(page === "Report analysis" || page === "Symptom review") && (
            <Analysis
              signed={!!user}
              key={page}
              kind={page === "Report analysis" ? "report" : "symptoms"}
              library={lib}
              complete={(entry) => {
                setSession((prev) => [entry, ...prev]);
                setModal(entry);
              }}
            />
          )}
          {(page === "Saved" || page === "Reference library") && (
            <section className="card panel">
              <div className="controls">{search}</div>
              {refs(
                sources.filter(
                  (s) => page !== "Saved" || saved.includes(s.text),
                ),
              )}
              {!sources.some(
                (s) => page !== "Saved" || saved.includes(s.text),
              ) && (
                <p className="empty">
                  {page === "Saved" && !saved.length
                    ? "Bookmark a reference to keep it here."
                    : "No matching sources."}
                </p>
              )}
            </section>
          )}
          {page === "Settings" && (
            <div className="workgrid">
              <Account user={user} />
              <section className="card pad">
                {!user && (
                  <>
                    <h2>Demo workspace</h2>
                    <p>
                      Dr. Arjun Mehta is a fictional clinician. Analyses and
                      bookmarks stay in memory until this tab is refreshed or
                      closed.
                    </p>
                    <label className="check">
                      <input
                        type="checkbox"
                        checked={demo}
                        onChange={(e) => setDemo(e.target.checked)}
                      />
                      Show synthetic activity on the dashboard and in history
                    </label>
                    <button
                      className="example"
                      disabled={!session.length && !saved.length}
                      onClick={() => {
                        if (
                          confirm("Clear this tab’s analyses and bookmarks?")
                        ) {
                          setSession([]);
                          setSaved([]);
                        }
                      }}
                    >
                      Clear session data
                    </button>
                  </>
                )}
                <h3>Reference service</h3>
                <p>{lib.sources.length} indexed passages · MiniLM and FAISS</p>
                <p>
                  {lib.cloud
                    ? "Gemini available on request · " + lib.model
                    : "Gemini unavailable"}
                </p>
              </section>
            </div>
          )}
          {page === "Help" && (
            <section className="card pad">
              <h2>Using DiagnoSense</h2>
              <h3>1. Choose a sample</h3>
              <p>
                Open Report analysis or Symptom review. Pick a sample or type a
                fictional case. Use a text PDF of up to 20 readable pages. For
                images, use a JPEG or PNG under 12 megapixels.
              </p>
              <h3>2. Review the evidence</h3>
              <p>
                Search locally or opt in to Gemini for each form. Cloud mode
                sends the case and sources to Google, including any uploaded
                image for transcription. Select a citation to inspect its
                excerpt.
              </p>
              <h3>3. Save useful references</h3>
              <p>
                Open a source and select the bookmark. Guest data resets on
                refresh. Sign in to a clinic to keep your records and bookmarks.
              </p>
              <p className="notice">
                Use fictional data only. The handbook is an unverified sample.
                This demo cannot diagnose, advise on treatment or assess
                emergencies.
              </p>
            </section>
          )}
          <footer>
            <ShieldCheck /> Educational demo · Use synthetic data only
          </footer>
        </main>
      </div>
      <dialog
        ref={dialog}
        aria-label="Workspace details"
        onCancel={() => setModal(null)}
        onClick={(e) => {
          if (e.target === dialog.current) setModal(null);
        }}
      >
        <div className="dialogbody">
          <button
            className="icon close"
            aria-label="Close"
            onClick={() => setModal(null)}
          >
            <X />
          </button>
          {modal === "search" ? (
            <>
              <h2>Search workspace</h2>
              {search}
              <h3>Analyses</h3>
              {rows(filtered.slice(0, 5))}
              <h3>References</h3>
              {refs(sources.slice(0, 8))}
              {!filtered.length && !sources.length && <p>No results found.</p>}
            </>
          ) : (
            modal &&
            ("kind" in modal ? (
              <>
                <Results entry={modal} saved={saved} toggle={toggle} />
                {user && modal.id && (
                  <Review
                    key={modal.id + "-" + modal.version}
                    item={modal}
                    user={user}
                    update={update}
                  />
                )}
              </>
            ) : (
              <>
                <small>Reference library</small>
                <SourceView
                  doc={modal}
                  saved={saved.includes(modal.text)}
                  toggle={() => toggle(modal)}
                />
              </>
            ))
          )}
        </div>
      </dialog>
    </div>
  );
}
