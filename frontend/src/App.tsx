import AdminPage from "./AdminPage";
import TeamPresence from "./PresencePanel";
import ReportsPage from "./ReportsPage";
import ExecutivePage from "./ExecutivePage";
import CopilotPage from "./CopilotPage";
import ScenarioPage from './ScenarioPage';
import PredictivePage from './PredictivePage';
import BusinessPage,{BUSINESS_MODULES} from './BusinessPage';
import './business.css';
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  BarChart,
  Bar,
} from "recharts";
import {
  LayoutDashboard,
  ChartNoAxesCombined,
  Users,
  Wallet,
  Briefcase,
  Target,
  Globe,
  Boxes,
  Truck,
  Compass,
  BookOpen,
  ShieldCheck,
  Sparkles,
  SlidersHorizontal,
  FileText,
  LogOut,
  Sun,
  Moon,
  ArrowUpRight,
  Download,
  Search,
  ChevronRight,
  Activity,
  Menu,
  X,
  Bell,
} from "lucide-react";
import { money, title } from "./format";
type Session = {
  access_token: string;
  email: string;
  role: string;
  modules: string[];
};
import { Logo, Kpi, DataTable, type Row } from "./components";
import { apiUrl } from "./apiUrl";
type Summary = {
  revenue: number;
  gross_profit: number;
  net_profit: number;
  profit_margin: number;
  orders: number;
  customers: number;
  expenses: number;
  health_score: number;
  trend: Row[];
  top_products: Row[];
  channels: Row[];
  underperforming: Row[];
  top_customers: Row[];
};
const nav = [
  ["dashboard", "Overview", LayoutDashboard],
  ["sales", "Sales", ChartNoAxesCombined],
  ["customers", "Customers", Users],
  ["finance", "Finance", Wallet],
  ["hr", "People & HR", Briefcase],
  ["marketing", "Marketing", Target],
  ["digital-marketing", "Digital marketing", Globe],
  ["operations", "Operations", Boxes],
  ["supply-chain", "Supply chain", Truck],
  ["strategy", "Strategy", Compass],
  ["leadership", "Leadership", Users],
  ["knowledge", "Knowledge", BookOpen],
  ["compliance", "Compliance", ShieldCheck],
  ["forecasting", "Predictive analytics", Sparkles],
  ["simulations", "Scenario simulator", SlidersHorizontal],
  ["copilot", "Business copilot", Sparkles],
  ["reports", "Reports", FileText],
  ["admin", "Administration", ShieldCheck],
] as const;
export default function App() {
  const [session, setSession] = useState<Session | null>(() => {
    try {
      return JSON.parse(sessionStorage.getItem("smartbiz") || "null");
    } catch {
      return null;
    }
  });
  const [verifiedToken, setVerifiedToken] = useState("");
  const [page, setPage] = useState(()=>{const route=window.location.hash.replace("#/","");return nav.some(n=>n[0]===route)?route:"dashboard"}),
    [dark, setDark] = useState(() => {try {return localStorage.getItem("smartbiz-theme") === "dark"} catch {return false}}),
    [mobile, setMobile] = useState(false),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const [start, setStart] = useState("2024-01-01"),
    [end, setEnd] = useState("2026-06-30"),
    [summary, setSummary] = useState<Summary | null>(null),
    [rows, setRows] = useState<Row[]>([]),
    [scope, setScope] = useState(""),
    [refresh, setRefresh] = useState(0);
  const [, setForecast] = useState<any>(null),
    [answer, setAnswer] = useState(""),
    [result, setResult] = useState<any>(null),
    [modal, setModal] = useState(false),
    [notes, setNotes] = useState<any[] | null>(null);
  useEffect(()=>{window.history.replaceState(null,"",`#/${page}`)},[page]);
  useEffect(() => {try {localStorage.setItem("smartbiz-theme", dark ? "dark" : "light")} catch {/* Storage can be disabled by browser policy. */}}, [dark]);
  useEffect(()=>{const navigate=()=>{const route=window.location.hash.replace("#/","");if(nav.some(n=>n[0]===route))setPage(route)};window.addEventListener("hashchange",navigate);return()=>window.removeEventListener("hashchange",navigate)},[]);
  // Treat the server as authoritative for role and module permissions on every app load/token change.
  useEffect(() => {
    const accessToken = session?.access_token;
    setVerifiedToken("");
    if (!accessToken) return;
    let live = true;
    (async () => {
      try {
        const response = await fetch(apiUrl("/auth/me"), {
          headers: { Authorization: `Bearer ${accessToken}` },
        });
        if (response.status === 401) {
          if (live) {
            sessionStorage.removeItem("smartbiz");
            setSession(null);
          }
          return;
        }
        if (!response.ok) {
          if (live) setError("Could not verify your session with the server. Check the backend and retry.");
          return;
        }
        const identity = await response.json();
        if (live) {
          setVerifiedToken(accessToken);
          setSession((current) => {
            if (!current || current.access_token !== accessToken) return current;
            const refreshed = { ...current, email: identity.email, role: identity.role, modules: identity.modules };
            sessionStorage.setItem("smartbiz", JSON.stringify(refreshed));
            return refreshed;
          });
        }
      } catch {
        if (live) setError("Could not verify your saved session. Check your connection and retry.");
      }
    })();
    return () => { live = false; };
  }, [session?.access_token, refresh]);
  const query = `?start=${start}&end=${end}`;
  const api = useCallback(async (path: string, method = "GET", body?: unknown) => {
    const r = await fetch(apiUrl(path), {
      method,
      headers: {
        "Content-Type": "application/json",
        ...(session ? { Authorization: `Bearer ${session.access_token}` } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!r.ok) {
      if (r.status === 401) {
        sessionStorage.removeItem("smartbiz");
        setSession(null);
      }
      const e = await r.json().catch(() => ({}));
      throw Error(
        typeof e.detail === "string"
          ? e.detail
          : "Please check your inputs and try again.",
      );
    }
    return r.status === 204 ? null : r.json();
  }, [session?.access_token]);
  useEffect(() => {
    if (!session || !session.modules.includes(page) || BUSINESS_MODULES.includes(page) || ["reports","dashboard","forecasting","simulations","copilot","admin"].includes(page)) return;
    let active = true;
    setBusy(true);
    setError("");
    setRows([]);
    setForecast(null);
    setResult(null);
    setAnswer("");
    const load =
      page === "dashboard"
        ? api("/dashboard" + query)
        : page === "forecasting"
          ? api("/forecasting")
          : page === "simulations"
            ? api("/simulations")
            : ["copilot", "reports"].includes(page)
              ? Promise.resolve(null)
              : api("/modules/" + page + query);
    load
      .then((data) => {
        if (!active) return;
        if (page === "dashboard") setSummary(data);
        else if (page === "forecasting") setForecast(data);
        else if (page === "simulations")
          setRows(data.map((d: any) => ({ name: d.name, ...d.result })));
        else if (data) {
          setRows(data.rows);
          setScope(data.scope);
        }
      })
      .catch((e) => active && setError(e.message))
      .finally(() => active && setBusy(false));
    return () => {
      active = false;
    };
  }, [session, page, start, end, refresh]);
  async function login(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const f = new FormData(e.currentTarget);
    try {
      const s = await api("/auth/login", "POST", {
        email: f.get("email"),
        password: f.get("password"),
      });
      sessionStorage.setItem("smartbiz", JSON.stringify(s));
      setSession(s);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function download(format: string) {
    setError("");
    setBusy(true);
    try {
      const r = await fetch(apiUrl("/reports/" + format + query), {
        headers: { Authorization: `Bearer ${session!.access_token}` },
      });
      if (!r.ok) throw Error("Could not export this report");
      const url = URL.createObjectURL(await r.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = "smartbiz-report." + format;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function submit(e: FormEvent<HTMLFormElement>, kind: string) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      if (kind === "copilot") {
        const a = await api("/copilot", "POST", {
          question: f.get("question"),
        });
        setAnswer(a.answer);
      } else if (kind === "knowledge") {
        await api("/knowledge", "POST", Object.fromEntries(f));
        setModal(false);
        setRefresh((x) => x + 1);
      } else {
        const data = {
          name: f.get("name"),
          price_change: Number(f.get("price_change")),
          volume_change: Number(f.get("volume_change")),
          cost_change: Number(f.get("cost_change")),
        };
        const saved = await api("/simulations", "POST", data);
        setResult(saved);
        setRows((previous) => [
          ...previous,
          {
            name: String(data.name),
            baseline_profit: saved.baseline_profit,
            projected_revenue: saved.projected_revenue,
            projected_profit: saved.projected_profit,
            profit_change: saved.profit_change,
          },
        ]);
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const label = nav.find((n) => n[0] === page)?.[1] || "Overview";
  if (session && verifiedToken !== session.access_token)
    return <main className="panel" style={{ margin: "10vh auto", padding: 32, maxWidth: 540 }}>
      <h1>Verifying your session</h1>
      {error ? <><p role="alert">{error}</p><button onClick={() => {setError("");setRefresh(value => value + 1)}}>Retry</button></> : <p role="status">Checking access with the server…</p>}
      <button onClick={() => {sessionStorage.removeItem("smartbiz");setSession(null)}}>Return to login</button>
    </main>;
  if (!session)
    return (
      <div className="login">
        <section className="login-story">
          <Logo variant="full" />
          <div>
            <span className="eyebrow">NEXORA INTELLIGENCE PLATFORM</span>
            <h1>
              A clearer view.
              <br />A smarter business.
            </h1>
            <p>
              Connect your people, performance, and possibilities in one
              decision workspace.
            </p>
            <div className="login-chart" aria-hidden="true">
              {[35, 48, 43, 65, 54, 76, 70, 95, 84, 110, 103, 135].map(
                (h, i) => (
                  <i key={i} style={{ height: h }} />
                ),
              )}
            </div>
          </div>
          <small>SMARTBIZ 360 · MBA project demonstration</small>
        </section>
        <section className="login-form">
          <Logo variant="full" />
          <span className="pill">SYNTHETIC DATA ENVIRONMENT</span>
          <h2>Welcome to your workspace</h2>
          <p>Sign in to Nexora Retail & E-Commerce. Demo-only accounts use the locally configured password; all business data is synthetic.</p>
          <form onSubmit={login}>
            <label>
              Work email
              <input
                name="email"
                type="email"
                autoComplete="username"
                defaultValue="admin@nexora.demo"
                required
              />
            </label>
            <label>
              Password
              <input
                name="password"
                type="password"
                required
                autoComplete="current-password"
              />
            </label>
            {error && (
              <p role="alert" className="error">
                {error}
              </p>
            )}
            <button className="primary" disabled={busy}>
              {busy ? "Signing in…" : "Sign in to SMARTBIZ"}{" "}
              <ArrowUpRight size={17} />
            </button>
          </form>
          <small>
            Use the demo password generated in your local .env file.
            <br />
            All company, customer, and employee records are fictional.
          </small>
        </section>
      </div>
    );
  return (
    <div className={dark ? "app dark" : "app"}>
      <aside className={mobile ? "sidebar open" : "sidebar"}>
        <Logo variant="full" />
        <div className="workspace">
          <span className="avatar workspace-logo"><img src="/assets/nexora-icon.svg" alt="" aria-hidden="true" /></span>
          <div>
            <b>Nexora Retail</b>
            <small>Enterprise workspace</small>
          </div>
          <ChevronRight size={15} />
        </div>
        <span className="nav-caption">WORKSPACE</span>
        <nav>
          {nav
            .filter((n) => session.modules.includes(n[0]))
            .map(([id, name, Icon], i) => (
              <button
                key={id}
                className={page === id ? "selected" : ""}
                onClick={() => {
                  setPage(id);
                  setMobile(false);
                }}
              >
                <Icon size={18} />
                <span>{name}</span>
                {id === "copilot" && <small className="ai-tag">AI</small>}
              </button>
            ))}
        </nav>
        <div className="sidebar-bottom">
          <span className="status-dot" /> Synthetic demo · 30 months
        </div>
      </aside>
      <div className="main">
        <header>
          <div className="breadcrumb">
            <button
              className="icon mobile-toggle"
              aria-label="Toggle navigation"
              onClick={() => setMobile(!mobile)}
            >
              <Menu size={20} />
            </button>
            <span>Workspace</span>
            <ChevronRight size={14} />
            <b>{label}</b>
          </div>
          <div className="header-actions">
            <span className="live">
              <i /> Connected demo workspace
            </span>
            <button
              className="icon"
              aria-label="Toggle color theme"
              onClick={() => setDark(!dark)}
            >
              {dark ? <Sun size={19} /> : <Moon size={19} />}
            </button>
            <button
              className="icon"
              aria-label="Notifications"
              onClick={async () => {
                try {
                  setNotes(notes ? null : await api("/notifications"));
                } catch (e) {
                  setError((e as Error).message);
                }
              }}
            >
              <Bell size={19} />
            </button>
            <TeamPresence token={session.access_token} email={session.email} role={session.role} />
            <button
              className="icon"
              aria-label="Sign out"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                setError("");
                try {
                  await api("/auth/logout", "POST");
                } catch (e) {
                  setError((e as Error).message + " Local sign-out completed; the token will also expire automatically.");
                } finally {
                  sessionStorage.removeItem("smartbiz");
                  setSession(null);
                  setPage("dashboard");
                  setBusy(false);
                }
              }}
            >
              <LogOut size={18} />
            </button>
          </div>
        </header>
        {notes && (
          <div className="notification panel">
            <b>Notifications</b>
            {notes.length === 0 ? (
              <p>You're all caught up.</p>
            ) : (
              notes.map((n) => (
                <p key={n.id}>
                  {n.message}{" "}
                  <button
                    disabled={n.read}
                    onClick={async () => {
                      try {
                        await api("/notifications/" + n.id, "PATCH");
                        setNotes(await api("/notifications"));
                      } catch (e) {
                        setError((e as Error).message);
                      }
                    }}
                  >
                    {n.read ? "Read" : "Mark read"}
                  </button>
                </p>
              ))
            )}
          </div>
        )}
        <main>
          <div className="page-heading">
            <div>
              <span className="eyebrow">YOUR BUSINESS, IN FOCUS</span>
              <h1>{page === "dashboard" ? "Executive overview" : label}</h1>
              <p>
                {page === "dashboard"
                  ? "The big picture. The details that matter."
                  : "Nexora Retail & E-Commerce · " + title(session.role)}
              </p>
            </div>
            <div className="heading-actions">
              {session.modules.includes("reports") && !BUSINESS_MODULES.includes(page) && !["reports","dashboard","forecasting","simulations","copilot","admin"].includes(page) && (
                <button onClick={() => download("pdf")} disabled={busy}>
                  <Download size={16} /> Export report
                </button>
              )}
            </div>
          </div>
          <div className="filterbar" style={["dashboard","reports","admin"].includes(page) ? {display:"none"} : undefined}>
            <span className="pill">
              <i /> Synthetic business data
            </span>
            <div>
              <label>
                From{" "}
                <input
                  aria-label="Start date"
                  disabled={["reports","dashboard","forecasting","simulations","copilot","admin"].includes(page)}
                  type="date"
                  value={start}
                  max={end}
                  onChange={(e) => setStart(e.target.value)}
                />
              </label>
              <span>—</span>
              <label>
                To{" "}
                <input
                  aria-label="End date"
                  disabled={["reports","dashboard","forecasting","simulations","copilot","admin"].includes(page)}
                  type="date"
                  value={end}
                  min={start}
                  onChange={(e) => setEnd(e.target.value)}
                />
              </label>
            </div>
          </div>
          {error && (
            <div className="error" role="alert">
              {error}{" "}
              <button onClick={() => setRefresh((x) => x + 1)}>Retry</button>
            </div>
          )}
          {busy && (
            <div className="loading" role="status">
              Updating your workspace…
            </div>
          )}
          {!session.modules.includes(page) ? (
            <section className="panel" role="alert" style={{ padding: 24 }}>
              <h2>Access denied</h2>
              <p>Your account is not authorized to access this module. Contact an administrator if you believe this is incorrect.</p>
            </section>
          ) : (
            <>
              {page === "dashboard" && <ExecutivePage api={api} token={session.access_token} modules={session.modules} onNavigate={(target,a,b)=>{if(a)setStart(a);if(b)setEnd(b);if(session.modules.includes(target))setPage(target);else setError("Your role cannot access that module.")}}/>}
              {BUSINESS_MODULES.includes(page)&&<BusinessPage key={page} module={page} start={start} end={end} token={session.access_token} role={session.role} api={api}/>}
              {page === "forecasting" && <PredictivePage api={api} token={session.access_token}/>}
              {page === "simulations" && <ScenarioPage api={api} token={session.access_token}/>}
              {page === "copilot" && <CopilotPage api={api} token={session.access_token}/>}
              {page === "reports" && <ReportsPage api={api} token={session.access_token}/>}
              {page === "admin" && <AdminPage api={api}/>}
            </>
          )}
          <footer>
            SMARTBIZ 360{" "}
            <span>
              Fictional company · Reproducible data · January 2024 – June 2026
            </span>
            <span>Reporting engine release 0.8</span>
          </footer>
        </main>
      </div>
      {modal && (
        <div className="modal-backdrop">
          <section
            className="panel modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="modal-title"
          >
            <div className="panel-head">
              <h2 id="modal-title">Add knowledge document</h2>
              <button
                className="icon"
                aria-label="Close dialog"
                onClick={() => setModal(false)}
              >
                <X />
              </button>
            </div>
            <form onSubmit={(e) => submit(e, "knowledge")}>
              <label>
                Title
                <input
                  name="title"
                  minLength={3}
                  maxLength={150}
                  required
                  autoFocus
                />
              </label>
              <label>
                Content
                <textarea
                  name="content"
                  minLength={10}
                  maxLength={10000}
                  rows={7}
                  required
                />
              </label>
              <button className="primary" disabled={busy}>
                Save document
              </button>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}
