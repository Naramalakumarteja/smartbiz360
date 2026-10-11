import { useEffect, useState, type FormEvent } from "react";

type Api = (path: string, method?: string, body?: unknown) => Promise<any>;
type Role = { name: string; modules: string[] };
type ManagedUser = { id: number; email: string; role: string; active: boolean };
type AuditRow = {
  id: number;
  timestamp: string;
  user_id: number | null;
  user_email: string | null;
  action: string;
  module: string;
  entity: string;
  status: string;
  request_id: string;
};

export default function AdminPage({ api }: { api: Api }) {
  const [overview, setOverview] = useState<Record<string, unknown> | null>(null);
  const [users, setUsers] = useState<ManagedUser[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);
  const [logs, setLogs] = useState<AuditRow[]>([]);
  const [selected, setSelected] = useState<ManagedUser | null>(null);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("ANALYST");
  const [active, setActive] = useState(true);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [revision, setRevision] = useState(0);
  const [userOffset, setUserOffset] = useState(0);
  const [userTotal, setUserTotal] = useState(0);
  const [auditOffset, setAuditOffset] = useState(0);
  const [auditTotal, setAuditTotal] = useState(0);
  const [auditStatus, setAuditStatus] = useState("");

  useEffect(() => {
    let live = true;
    setBusy(true);
    setError("");
    Promise.all([
      api("/admin/overview"),
      api(`/admin/users?offset=${userOffset}&limit=20`),
      api("/admin/roles"),
      api(`/admin/audit?offset=${auditOffset}&limit=20${auditStatus ? `&status=${auditStatus}` : ""}`),
    ])
      .then(([health, accountPage, permissionList, auditPage]) => {
        if (!live) return;
        setOverview(health);
        setUsers(accountPage.items);
        setUserTotal(accountPage.total);
        setRoles(permissionList);
        setLogs(auditPage.items);
        setAuditTotal(auditPage.total);
      })
      .catch((e) => live && setError(e instanceof Error ? e.message : "Could not load administration data."))
      .finally(() => live && setBusy(false));
    return () => { live = false; };
  }, [api, revision, userOffset, auditOffset, auditStatus]);

  function selectUser(user: ManagedUser | null) {
    setSelected(user);
    setEmail(user?.email ?? "");
    setRole(user?.role ?? "ANALYST");
    setActive(user?.active ?? true);
    setPassword("");
    setMessage("");
  }

  async function saveUser(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const body: Record<string, unknown> = { email, role, active };
      if (!selected) body.password = password;
      await api(
        selected ? `/admin/users/${selected.id}` : "/admin/users",
        selected ? "PUT" : "POST",
        body,
      );
      selectUser(null);
      setMessage("User saved. Role, account status, or email changes revoke existing sessions.");
      setRevision((value) => value + 1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save user.");
    } finally {
      setBusy(false);
    }
  }

  async function resetPassword() {
    if (!selected || password.length < 12) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api(`/admin/users/${selected.id}/reset-password`, "POST", { password });
      setPassword("");
      setMessage("Password reset. All existing sessions for this account were revoked.");
      setRevision((value) => value + 1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not reset password.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="admin-page" style={{ display: "grid", gap: 20, minWidth: 0 }}>
      {error && <div className="error" role="alert">{error}</div>}
      {message && <p role="status">{message}</p>}
      {busy && <p role="status">Updating administration…</p>}

      <section className="panel" style={{ padding: 24 }}>
        <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
          <h2>System health and database statistics</h2>
          <button type="button" disabled={busy} onClick={() => setRevision((value) => value + 1)}>Refresh</button>
        </div>
        <dl style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 16 }}>
          {Object.entries(overview ?? {}).map(([key, value]) => (
            <div key={key}>
              <dt style={{ color: "var(--muted, #64748b)", textTransform: "capitalize" }}>{key.replaceAll("_", " ")}</dt>
              <dd><strong>{String(value)}</strong></dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="panel" style={{ padding: 24 }}>
        <h2>{selected ? `Edit ${selected.email}` : "Create user"}</h2>
        <form onSubmit={saveUser} style={{ display: "grid", gap: 12, maxWidth: 560 }}>
          <label>Email
            <input type="email" required maxLength={150} autoComplete="off" value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          <label>Role
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              {roles.map((item) => <option key={item.name} value={item.name}>{item.name}</option>)}
            </select>
          </label>
          <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} /> Active account
          </label>
          <label>{selected ? "New password for reset (optional)" : "Initial password (minimum 12 characters)"}
            <input type="password" autoComplete="new-password" minLength={12} maxLength={128} required={!selected} value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            <button type="submit" disabled={busy}>{selected ? "Save user" : "Create user"}</button>
            {selected && <>
              <button type="button" disabled={busy || password.length < 12} onClick={resetPassword}>Reset password & revoke sessions</button>
              <button type="button" disabled={busy} onClick={() => selectUser(null)}>Cancel</button>
            </>}
          </div>
        </form>
      </section>

      <section className="panel" style={{ padding: 24 }}>
        <h2>User accounts</h2>
        <div style={{ overflowX: "auto" }}>
          <table>
            <thead><tr><th>Email</th><th>Role</th><th>Status</th><th>Action</th></tr></thead>
            <tbody>
              {users.map((user) => <tr key={user.id}>
                <td>{user.email}</td><td>{user.role}</td><td>{user.active ? "Active" : "Inactive"}</td>
                <td><button type="button" disabled={busy} onClick={() => selectUser(user)}>Edit</button></td>
              </tr>)}
              {!users.length && <tr><td colSpan={4}>No user accounts found.</td></tr>}
            </tbody>
          </table>
        </div>
        <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
          <button type="button" disabled={busy || userOffset === 0} onClick={() => setUserOffset((value) => Math.max(0, value - 20))}>Previous users</button>
          <button type="button" disabled={busy || userOffset + 20 >= userTotal} onClick={() => setUserOffset((value) => value + 20)}>Next users</button>
        </div>
      </section>

      <section className="panel" style={{ padding: 24 }}>
        <h2>Roles and permissions</h2>
        {roles.map((item) => <details key={item.name}>
          <summary>{item.name}</summary><p>{item.modules.join(", ")}</p>
        </details>)}
      </section>

      <section className="panel" style={{ padding: 24 }}>
        <h2>Security audit history</h2>
        <label>Result <select value={auditStatus} onChange={e => {setAuditStatus(e.target.value);setAuditOffset(0)}}>
          <option value="">All results</option><option value="success">Success</option><option value="failed">Failed</option><option value="denied">Denied</option>
        </select></label>
        <p>{auditTotal} events · Times shown in your local time zone</p>
        <div style={{ overflowX: "auto" }}>
          <table>
            <thead><tr><th>Timestamp</th><th>User</th><th>Action</th><th>Module</th><th>Entity</th><th>Status</th></tr></thead>
            <tbody>
              {logs.map((log) => <tr key={log.id}>
                <td>{new Date(log.timestamp).toLocaleString()}</td><td>{log.user_email ?? log.user_id ?? "Unauthenticated"}</td>
                <td>{log.action}</td><td>{log.module}</td><td>{log.entity}</td><td>{log.status}</td>
              </tr>)}
              {!logs.length && <tr><td colSpan={6}>No audit events recorded yet.</td></tr>}
            </tbody>
          </table>
        </div>
        <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
          <button type="button" disabled={busy || auditOffset === 0} onClick={() => setAuditOffset((value) => Math.max(0, value - 20))}>Previous events</button>
          <button type="button" disabled={busy || auditOffset + 20 >= auditTotal} onClick={() => setAuditOffset((value) => value + 20)}>Next events</button>
        </div>
      </section>
    </div>
  );
}
