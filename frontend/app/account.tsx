import { useState } from "react";
import { Building2, LogOut } from "lucide-react";
import { Member, request } from "./model";

export function Account({ user }: { user: Member | null }) {
  const [mode, setMode] = useState("Sign in"),
    [error, setError] = useState(""),
    [code, setCode] = useState(""),
    [busy, setBusy] = useState(false);
  async function send(path: string, body: object) {
    setBusy(true);
    setError("");
    try {
      const result = await request<{ code?: string }>(path, body);
      if (result.code) setCode(result.code);
      else location.reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="card pad account">
      <h2>
        <Building2 />
        {user ? user.organization : "Clinic account"}
      </h2>
      {user ? (
        <>
          <p>
            {user.name} · {user.role}
          </p>
          <p>
            History is shared within this clinic. Bookmarks are personal. Use
            fictional cases only.
          </p>
          <button
            disabled={busy}
            className="example"
            onClick={() => send("logout", {})}
          >
            <LogOut />
            Sign out
          </button>
          {user.role === "owner" && (
            <>
              <h3>Invite a teammate</h3>
              <p>
                Each code works once and expires in 24 hours. Share it privately
                with a trusted teammate.
              </p>
              <div className="actions">
                <button
                  disabled={busy}
                  className="primary"
                  onClick={() => send("invite", { role: "staff" })}
                >
                  Invite staff
                </button>
                <button
                  disabled={busy}
                  className="primary"
                  onClick={() => send("invite", { role: "reviewer" })}
                >
                  Invite reviewer
                </button>
              </div>
              {code && (
                <p className="notice">
                  Invitation code <code>{code}</code>
                </p>
              )}
            </>
          )}
        </>
      ) : (
        <>
          <p>
            Sign in to save case histories and review reports together. The
            local database is for synthetic data only.
          </p>
          <div className="tabs">
            {["Sign in", "Create clinic", "Join clinic"].map((x) => (
              <button
                key={x}
                aria-pressed={x === mode}
                onClick={() => {
                  setMode(x);
                  setError("");
                }}
              >
                {x}
              </button>
            ))}
          </div>
          <form
            key={mode}
            onSubmit={(e) => {
              e.preventDefault();
              send(
                mode === "Sign in" ? "login" : "register",
                Object.fromEntries(new FormData(e.currentTarget)),
              );
            }}
          >
            {mode !== "Sign in" && (
              <>
                <label>
                  Display name
                  <input
                    className="field"
                    name="name"
                    maxLength={50}
                    required
                  />
                </label>
                <label>
                  {mode === "Join clinic" ? "Invitation code" : "Clinic name"}
                  <input
                    className="field"
                    name={mode === "Join clinic" ? "invite" : "clinic"}
                    maxLength={60}
                    required
                  />
                </label>
              </>
            )}
            <label>
              Username
              <input
                className="field"
                name="login"
                autoComplete="username"
                minLength={3}
                maxLength={60}
                pattern="[a-zA-Z0-9._@+\-]+"
                title="Use 3–60 letters, digits, periods, underscores, @, + or hyphen"
                required
              />
            </label>
            <label>
              Password
              <input
                className="field"
                name="password"
                type="password"
                autoComplete={
                  mode === "Sign in" ? "current-password" : "new-password"
                }
                minLength={12}
                maxLength={128}
                placeholder="At least 12 characters"
                required
              />
            </label>
            <button className="primary" disabled={busy}>
              {mode}
            </button>
          </form>
        </>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
