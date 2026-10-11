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
  Palette,
  Check,
  Database,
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
import { getDailyQuote, getLocalDateKey, getQuoteStorageKey, type DailyQuote } from "./dailyQuote";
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

const themes = [
 {id:"nexora",name:"Nexora Light",family:"Signature",dark:false,bg:"#f5f7f6",surface:"#ffffff",line:"#e5ebe7",text:"#263f36",muted:"#7a8983",accent:"#215d46",strong:"#174d3e",soft:"#eaf3ed"},
 {id:"midnight",name:"Midnight",family:"Deep dark",dark:true,bg:"#0b1220",surface:"#111b2e",line:"#27354d",text:"#e6edf7",muted:"#9caec5",accent:"#4f8cff",strong:"#243d78",soft:"#192b4a"},
 {id:"vscode",name:"VS Code Dark+",family:"Editor classic",dark:true,bg:"#1e1e1e",surface:"#252526",line:"#3c3c3c",text:"#d4d4d4",muted:"#9da3ac",accent:"#3794ff",strong:"#005a9e",soft:"#1f3545"},
 {id:"dracula",name:"Dracula",family:"Purple night",dark:true,bg:"#282a36",surface:"#343746",line:"#44475a",text:"#f8f8f2",muted:"#bdc0d0",accent:"#bd93f9",strong:"#8f65cf",soft:"#44405a"},
 {id:"nord",name:"Nord",family:"Arctic blue",dark:true,bg:"#2e3440",surface:"#3b4252",line:"#4c566a",text:"#eceff4",muted:"#b2bdcf",accent:"#88c0d0",strong:"#5e9eaf",soft:"#434d60"},
 {id:"solarized",name:"Solarized Dark",family:"Low-glare",dark:true,bg:"#002b36",surface:"#073642",line:"#164853",text:"#eee8d5",muted:"#93a1a1",accent:"#2aa198",strong:"#147e77",soft:"#104650"},
 {id:"monokai",name:"Monokai",family:"High energy",dark:true,bg:"#272822",surface:"#30312a",line:"#494a40",text:"#f8f8f2",muted:"#c0c0ad",accent:"#a6e22e",strong:"#7aa51a",soft:"#414736"},
 {id:"warm-sand",name:"Warm Sand",family:"Soft light",dark:false,bg:"#f4efe7",surface:"#fffaf2",line:"#e4d8c7",text:"#493b2d",muted:"#877664",accent:"#c06a3a",strong:"#97502c",soft:"#f5e1d2"},
 {id:"high-contrast",name:"High Contrast",family:"Accessibility",dark:true,bg:"#000000",surface:"#0c0c0c",line:"#777777",text:"#ffffff",muted:"#e0e0e0",accent:"#ffeb3b",strong:"#ffeb3b",soft:"#303000"},
] as const;
type ThemeId=(typeof themes)[number]["id"];

type TutorialStep = { title: string; body: string; tips: string[] };
type TutorialTrack = {
  id: string;
  label: string;
  subtitle: string;
  length: string;
  icon: typeof BookOpen;
  adminOnly?: boolean;
  steps: TutorialStep[];
};
function tutorialStorageKey(email: string): string {
  return `nexora-tutorial-status:${email.trim().toLowerCase()}`;
}
const tutorialTracks: TutorialTrack[] = [
  {
    id: "start", label: "Getting started", subtitle: "Learn the workspace in a few minutes", length: "4 steps", icon: Compass,
    steps: [
      { title: "Welcome to Nexora", body: "SMARTBIZ 360 brings business performance, analysis and team tools together in one workspace. Think of the left sidebar as your table of contents.", tips: ["Use the sidebar to move between modules.", "The page heading tells you where you are.", "Your role determines which business modules are available."] },
      { title: "Start at the Overview", body: "Overview is the executive landing page. It summarizes key business indicators so you can spot what deserves attention before opening a detailed module.", tips: ["Read KPIs in context rather than in isolation.", "Use any available drill-downs to inspect a metric.", "The included company and business records are synthetic demo data."] },
      { title: "Explore a module", body: "Open a section such as Sales, Customers or Finance to explore its tables, trends and operational details. Some sections are visible only to specific roles.", tips: ["Use date filters when a module provides them.", "Export options appear only where your role and the page support them.", "If you see Access denied, ask an administrator to review your permissions."] },
      { title: "Make it yours", body: "Set your preferred appearance, review your profile and use the daily quote as a quick reset. You can reopen this tutorial from the header any time.", tips: ["Settings has nine built-in themes.", "Open your avatar to manage profile appearance and team presence.", "Choose Finish to remember that you completed this path."] },
    ],
  },
  {
    id: "business", label: "Business & reports", subtitle: "Sales, customers, finance and daily decisions", length: "4 steps", icon: ChartNoAxesCombined,
    steps: [
      { title: "Find the right business area", body: "Use Sales for performance trends, Customers for customer-related records, Finance for money and profitability, and Operations or Supply Chain for execution and stock flow.", tips: ["Start with the question you need answered.", "Use the module title to confirm the context.", "Module availability depends on your assigned role."] },
      { title: "Read the detail", body: "Look at totals and trends together. A high total can hide a falling trend, and an average can hide differences between products, customers or channels.", tips: ["Compare like-for-like date ranges.", "Check the units and labels before comparing numbers.", "Treat synthetic demo data as a way to learn the workflow, not as a real company report."] },
      { title: "Ask for a second view", body: "Business Copilot offers guided prompts for questions about sales, inventory, forecasts and customer signals. Use it to explore, then confirm important conclusions in the relevant module.", tips: ["Begin with a focused business question.", "Verify suggestions against the page’s underlying data.", "Do not treat generated guidance as a substitute for review."] },
      { title: "Share findings", body: "Use Reports and any available export options to prepare a view for review. Make the date range, assumptions and data source clear when sharing a result.", tips: ["Check totals before exporting.", "Use PDF/report actions where enabled.", "Ask an administrator if you need a module or export you cannot access."] },
    ],
  },
  {
    id: "analytics", label: "Analytics & forecasting", subtitle: "Explore predictions, scenarios and reports", length: "4 steps", icon: Activity,
    steps: [
      { title: "Open Predictive analytics", body: "Forecasting provides a model-driven view of possible future performance. Treat it as an estimate with uncertainty, not a guarantee.", tips: ["Review the historical period behind the estimate.", "Look for trend direction and unusual changes.", "Remember that this version uses the built-in synthetic dataset."] },
      { title: "Try a Scenario", body: "The Scenario simulator helps you explore what-if changes. Adjust assumptions deliberately and compare the projected outcome with its baseline.", tips: ["Change one or two assumptions at a time.", "Keep a note of the scenario inputs.", "A simulated result is not proof that the real business will respond exactly that way."] },
      { title: "Use reports to communicate", body: "Reports are useful for turning analysis into a reviewable output. Make sure the reader can understand the date range, assumptions and limitations.", tips: ["Keep the question and takeaway clear.", "Check the output before sharing.", "Use the business module for detailed follow-up."] },
      { title: "Validate before acting", body: "A model can be useful and still be wrong. Compare forecasts with new actual data as it arrives and revisit assumptions when conditions change.", tips: ["Watch for gaps between predicted and actual outcomes.", "Escalate important decisions for human review.", "Databricks integration currently previews tables; it has not yet replaced the demo data in these modules."] },
    ],
  },
  {
    id: "personalize", label: "Profile & appearance", subtitle: "Themes, avatars, daily quote and presence", length: "4 steps", icon: Palette,
    steps: [
      { title: "Choose your workspace theme", body: "Open Settings and pick a theme from the preview gallery. The change applies immediately and the choice is saved separately for your account in this browser.", tips: ["Try Nexora Light for a clean light workspace.", "Try VS Code Dark+, Dracula, Nord, Solarized Dark or Monokai for editor-inspired dark palettes.", "Theme preferences do not currently sync across devices."] },
      { title: "Your daily quote", body: "After your login is verified, the Quote of the Day appears once per local calendar day for your account. Dismiss it with the close button, by clicking outside, or with Escape.", tips: ["The same account sees the same quote throughout the day.", "A new quote is selected on the next local calendar day.", "Use the header Tutorial button to revisit any learning path."] },
      { title: "Update your profile", body: "Open the avatar beside the online-presence indicator to view profile options. The profile panel lets you choose an avatar preset or upload a picture.", tips: ["Use a square or clear image for the best avatar crop.", "The profile photo is resized before it is saved.", "A slow presence service may show a connecting state while it refreshes."] },
      { title: "Understand the motion profile", body: "Administrators see a special Profile Studio with animated cover, avatar ring and Aurora, Cosmic and Ember effects. Non-admin roles retain the regular profile panel.", tips: ["The admin-only visuals do not grant extra permissions.", "Role/module access is enforced separately by the application.", "Choose a motion effect to preview it."] },
    ],
  },
  {
    id: "admin", label: "Admin & team", subtitle: "User roles, permissions, profile studio and presence", length: "4 steps", icon: ShieldCheck, adminOnly: true,
    steps: [
      { title: "Manage access carefully", body: "Administration is for authorized users who manage workspace accounts and module permissions. Give each user only the access needed for their work.", tips: ["Check the selected account before changing a role.", "Use least privilege rather than enabling every module.", "Never share an administrator password."] },
      { title: "Understand role-based modules", body: "The sidebar is filtered by the signed-in user’s assigned modules. A hidden section or Access denied message means the current account may not have that permission.", tips: ["Confirm the user’s role before troubleshooting visibility.", "Do not bypass authentication to make tests pass.", "Ask users to sign out and back in after access changes if needed."] },
      { title: "Use the admin Profile Studio", body: "Administrators can open the avatar control to get the Discord-inspired motion profile. Choose Aurora, Cosmic or Ember and customize the avatar within the studio.", tips: ["These are visual preferences, not security privileges.", "Only the ADMIN role sees the special studio.", "Reduced-motion preferences are respected."] },
      { title: "Keep the workspace healthy", body: "Team presence is heartbeat-based, so its online count is an activity estimate rather than an exact live attendance record. Review account access and health issues through the appropriate admin tools.", tips: ["Online means recent activity, not proof of active work.", "Use the documented deployment and integration notes for technical troubleshooting.", "Do not store secrets in code, frontend variables or screenshots."] },
    ],
  },
  {
    id: "databricks", label: "Databricks connection", subtitle: "Set up a read-only workspace connection", length: "4 steps", icon: Database,
    steps: [
      { title: "Prepare a service principal", body: "In your Databricks workspace, create a service principal and OAuth secret for the integration. Grant only the warehouse and catalog/schema permissions required for reading data.", tips: ["Avoid admin, write or DDL permissions.", "Use a non-production warehouse for initial tests.", "Never paste workspace secrets into chat or source control."] },
      { title: "Enter connection details", body: "Open Settings → Databricks workspace. Enter the HTTPS workspace URL, SQL warehouse HTTP Path, catalog/schema, client ID and OAuth secret.", tips: ["Check the HTTP Path from the SQL warehouse settings.", "The OAuth secret is encrypted server-side and not returned to the browser.", "A Databricks SQL warehouse may incur charges in your Databricks account."] },
      { title: "Test and preview", body: "Save the connection and run Test connection. After it succeeds, browse available tables and preview up to 50 rows from a table in the selected schema.", tips: ["The table list is capped to 250 entries.", "The preview is read-only and capped at 50 rows.", "If the test fails, check URL, HTTP Path, OAuth credentials and SELECT permissions."] },
      { title: "Know the current boundary", body: "The connector currently verifies access and previews tables. The Sales, Finance, Forecasting, Reports and other business modules still use the built-in synthetic dataset until explicit customer-table mappings are implemented.", tips: ["Do not assume connecting means dashboard data was switched.", "Each login account currently owns its own connection; shared company/tenant membership is future work.", "Use docs/DATABRICKS_INTEGRATION.md for the setup and limits."] },
    ],
  },
] as const;
type TutorialTrackId = (typeof tutorialTracks)[number]["id"];
function themeStorageKey(email:string):string {
 return "smartbiz-theme-v2:user:"+email.trim().toLowerCase();
}
function initialTheme(email?:string):ThemeId {
 try {
  const userSaved=email?localStorage.getItem(themeStorageKey(email)):null;
  const saved=userSaved||localStorage.getItem("smartbiz-theme-v2");
  if(saved&&themes.some(t=>t.id===saved))return saved as ThemeId;
  return localStorage.getItem("smartbiz-theme")==="dark"?"midnight":"nexora";
 } catch { return "nexora"; }
}
type DatabricksInfo = { configured: boolean; workspace_url?: string; http_path?: string; catalog?: string; schema_name?: string; client_id?: string; status?: string; last_tested_at?: string | null };
type AppApi = (path:string, method?:string, body?:unknown)=>Promise<any>;
function ThemeSettings({activeTheme,onThemeChange,api}:{activeTheme:ThemeId;onThemeChange:(theme:ThemeId)=>void;api:AppApi}) {
 const selected=themes.find(t=>t.id===activeTheme)??themes[0];
 const [connection,setConnection]=useState<DatabricksInfo|null>(null);
 const [workspaceUrl,setWorkspaceUrl]=useState("");
 const [httpPath,setHttpPath]=useState("");
 const [catalog,setCatalog]=useState("main");
 const [schemaName,setSchemaName]=useState("default");
 const [clientId,setClientId]=useState("");
 const [clientSecret,setClientSecret]=useState("");
 const [connectionBusy,setConnectionBusy]=useState(false);
 const [connectionError,setConnectionError]=useState("");
 const [connectionMessage,setConnectionMessage]=useState("");
 const [tables,setTables]=useState<string[]>([]);
 const [selectedTable,setSelectedTable]=useState("");
 const [preview,setPreview]=useState<any>(null);
 useEffect(()=>{let live=true;api("/integrations/databricks").then((data)=>{if(!live)return;setConnection(data.configured?data:null);if(data.configured){setWorkspaceUrl(data.workspace_url||"");setHttpPath(data.http_path||"");setCatalog(data.catalog||"main");setSchemaName(data.schema_name||"default");setClientId(data.client_id||"");}}).catch((e)=>{if(live)setConnectionError((e as Error).message)}).finally(()=>{if(live)setConnectionBusy(false)});return()=>{live=false};},[api]);
 async function saveConnection(event:FormEvent<HTMLFormElement>){event.preventDefault();setConnectionBusy(true);setConnectionError("");setConnectionMessage("");setTables([]);setPreview(null);try{const saved=await api("/integrations/databricks","PUT",{workspace_url:workspaceUrl,http_path:httpPath,catalog,schema_name:schemaName,client_id:clientId,client_secret:clientSecret||undefined});setConnection(saved);setClientSecret("");setConnectionMessage("Configuration saved. Test the connection before browsing tables.");}catch(e){setConnectionError((e as Error).message)}finally{setConnectionBusy(false)}}
 async function testConnection(){setConnectionBusy(true);setConnectionError("");setConnectionMessage("");try{const data=await api("/integrations/databricks/test","POST");setConnection(data);setConnectionMessage("Connected successfully. You can now browse tables in the selected schema.");}catch(e){setConnectionError((e as Error).message)}finally{setConnectionBusy(false)}}
 async function browseTables(){setConnectionBusy(true);setConnectionError("");setPreview(null);try{const data=await api("/integrations/databricks/tables");setTables(data.tables||[]);setSelectedTable(data.tables?.[0]||"");setConnectionMessage(data.truncated?"Showing the first 250 tables.":"Table list loaded.");}catch(e){setConnectionError((e as Error).message)}finally{setConnectionBusy(false)}}
 async function previewTable(){if(!selectedTable)return;setConnectionBusy(true);setConnectionError("");try{setPreview(await api("/integrations/databricks/tables/"+encodeURIComponent(selectedTable)+"/preview"));}catch(e){setConnectionError((e as Error).message)}finally{setConnectionBusy(false)}}
 async function removeConnection(){setConnectionBusy(true);setConnectionError("");try{await api("/integrations/databricks","DELETE");setConnection(null);setWorkspaceUrl("");setHttpPath("");setCatalog("main");setSchemaName("default");setClientId("");setClientSecret("");setTables([]);setPreview(null);setConnectionMessage("Databricks workspace disconnected.");}catch(e){setConnectionError((e as Error).message)}finally{setConnectionBusy(false)}}
 return <div className="settings-layout">
  <section className="panel settings-panel">
   <div className="panel-head"><div><h2>Appearance</h2><p>Choose a workspace look. Your selection applies immediately.</p></div><span className="pill">{selected.name}</span></div>
   <div className="theme-grid">{themes.map(theme=><button type="button" key={theme.id} data-testid={`theme-${theme.id}`} className={`theme-card ${activeTheme===theme.id?"active":""}`} aria-pressed={activeTheme===theme.id} onClick={()=>onThemeChange(theme.id)}>
    <span className="theme-preview" style={{background:theme.bg,borderColor:theme.line,color:theme.text}}>
     <span className="theme-preview-top" style={{borderColor:theme.line}}><i style={{background:"#ff6b6b"}}/><i style={{background:"#f6c453"}}/><i style={{background:"#52c788"}}/><span style={{background:theme.surface,borderColor:theme.line}}/></span>
     <span className="theme-preview-body"><span className="theme-preview-sidebar" style={{background:theme.surface,borderColor:theme.line}}><i style={{background:theme.accent}}/><i/><i/><i/></span><span className="theme-preview-content"><i className="theme-preview-line" style={{background:theme.muted,width:"50%"}}/><i className="theme-preview-line" style={{background:theme.line,width:"80%"}}/><i className="theme-preview-chart" style={{background:theme.accent}}/><i className="theme-preview-line" style={{background:theme.line,width:"65%"}}/></span></span>
    </span>
    <span className="theme-card-footer"><span><b>{theme.name}</b><small>{theme.family}</small></span><span className="theme-swatches" aria-hidden="true"><i style={{background:theme.bg,borderColor:theme.line}}/><i style={{background:theme.surface,borderColor:theme.line}}/><i style={{background:theme.accent,borderColor:theme.accent}}/></span>{activeTheme===theme.id&&<span className="theme-check"><Check size={13}/></span>}</span>
   </button>)}</div>
   <p className="settings-footnote">Theme preferences are saved separately for each signed-in account in this browser. The gallery requires no external packages.</p>
  </section>
  <section className="panel connector-panel">
   <div className="panel-head"><div><h2>Databricks workspace</h2><p>Connect a workspace owned by your organization.</p></div><Database size={21}/></div>
   <p className="connector-note">This connection belongs to the signed-in account. Use a Databricks service principal configured for read-only access to your SQL warehouse and selected catalog/schema. The OAuth secret is encrypted on the server and never returned to the browser. SQL warehouse usage may incur charges in your Databricks account. This first stage tests the connection and previews table data; existing dashboard modules still use the built-in synthetic dataset until explicit customer-table mappings are added.</p>
   <form className="databricks-form" onSubmit={saveConnection}>
    <label>Workspace URL<input type="url" required placeholder="https://adb-…azuredatabricks.net" value={workspaceUrl} onChange={e=>setWorkspaceUrl(e.target.value)} autoComplete="url"/></label>
    <label>SQL warehouse HTTP Path<input required placeholder="/sql/1.0/warehouses/…" value={httpPath} onChange={e=>setHttpPath(e.target.value)}/></label>
    <div className="databricks-form-row"><label>Catalog<input required value={catalog} onChange={e=>setCatalog(e.target.value)}/></label><label>Schema<input required value={schemaName} onChange={e=>setSchemaName(e.target.value)}/></label></div>
    <label>Service-principal OAuth client ID<input required value={clientId} onChange={e=>setClientId(e.target.value)} autoComplete="off"/></label>
    <label>OAuth client secret<input type="password" required={!connection} value={clientSecret} onChange={e=>setClientSecret(e.target.value)} placeholder={connection?"Saved securely · enter only to rotate":"Paste the service-principal secret"} autoComplete="new-password"/><small>{connection?"Leave blank to keep the existing secret. The secret is write-only.":"The secret is sent only to this app's HTTPS API and is encrypted before storage."}</small></label>
    <div className="connector-actions"><button className="primary" type="submit" disabled={connectionBusy}>{connectionBusy?"Saving…":connection?"Save changes":"Save connection"}</button>{connection&&<><button type="button" disabled={connectionBusy} onClick={testConnection}>Test connection</button><button type="button" disabled={connectionBusy} onClick={removeConnection}>Disconnect</button></>}</div>
   </form>
   {connectionError&&<p className="connector-message connector-error" role="alert">{connectionError}</p>}
   {connectionMessage&&<p className="connector-message" role="status">{connectionMessage}</p>}
   {connection&&<div className="connector-status"><span className={`connector-state ${connection.status==="connected"?"":"pending"}`}>{connection.status==="connected"?"Connected":connection.status==="failed"?"Connection failed":"Saved · not tested"}</span><small>Workspace: {connection.workspace_url} · Catalog/schema: {connection.catalog}.{connection.schema_name}</small>{connection.last_tested_at&&<small>Last checked: {new Date(connection.last_tested_at).toLocaleString()}</small>}</div>}
   {connection?.status==="connected"&&<div className="table-browser"><div className="connector-actions"><button type="button" disabled={connectionBusy} onClick={browseTables}>Browse tables</button>{tables.length>0&&<><select aria-label="Table to preview" value={selectedTable} onChange={e=>{setSelectedTable(e.target.value);setPreview(null)}}>{tables.map(t=><option key={t} value={t}>{t}</option>)}</select><button type="button" disabled={connectionBusy||!selectedTable} onClick={previewTable}>Preview 50 rows</button></>}</div>
   {tables.length>0&&<small>{tables.length} table(s) listed · preview capped at 50 rows</small>}
   {preview&&<div className="table-scroll databricks-preview"><table><thead><tr>{preview.columns.map((column:string)=><th key={column}>{column}</th>)}</tr></thead><tbody>{preview.rows.map((row:Record<string,unknown>,index:number)=><tr key={index}>{preview.columns.map((column:string)=><td key={column}>{row[column]===null||row[column]===undefined?"—":String(row[column])}</td>)}</tr>)}</tbody></table><small>Read-only preview · maximum {preview.limit} rows</small></div>}</div>}
  </section>
 </div>;
}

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
  ["settings", "Settings", Palette],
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
    [activeTheme, setActiveTheme] = useState<ThemeId>(()=>initialTheme(session?.email)),
    [themeOwnerEmail, setThemeOwnerEmail] = useState<string | null>(()=>session?.email?.trim().toLowerCase() ?? null),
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
  const [dailyQuote, setDailyQuote] = useState<DailyQuote | null>(null);
  const [dailyQuoteReady, setDailyQuoteReady] = useState(false);
  const [tutorialOpen, setTutorialOpen] = useState(false);
  const [tutorialTrackId, setTutorialTrackId] = useState<TutorialTrackId | null>(null);
  const [tutorialStep, setTutorialStep] = useState(0);
  useEffect(()=>{window.history.replaceState(null,"",`#/${page}`)},[page]);
  useEffect(() => {
    const nextOwner = session?.email?.trim().toLowerCase() ?? null;
    if (nextOwner === themeOwnerEmail) return;
    try {
      const saved = nextOwner ? localStorage.getItem(themeStorageKey(nextOwner)) : localStorage.getItem("smartbiz-theme-v2");
      if (saved && themes.some((theme) => theme.id === saved)) setActiveTheme(saved as ThemeId);
      else setActiveTheme(localStorage.getItem("smartbiz-theme") === "dark" ? "midnight" : "nexora");
    } catch { setActiveTheme("nexora"); }
    setThemeOwnerEmail(nextOwner);
  }, [session?.email, themeOwnerEmail]);
  useEffect(() => {
    const currentOwner = session?.email?.trim().toLowerCase() ?? null;
    if (currentOwner !== themeOwnerEmail) return;
    try {
      localStorage.setItem("smartbiz-theme-v2", activeTheme);
      if (currentOwner) localStorage.setItem(themeStorageKey(currentOwner), activeTheme);
      localStorage.setItem("smartbiz-theme", themes.find((theme) => theme.id === activeTheme)?.dark ? "dark" : "light");
    } catch {/* Storage can be disabled by browser policy. */}
  }, [activeTheme, session?.email, themeOwnerEmail]);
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
  // Show one quote for each authenticated account once per local calendar day.
  useEffect(() => {
    if (!session || verifiedToken !== session.access_token) {
      setDailyQuote(null);
      setDailyQuoteReady(false);
      return;
    }
    setDailyQuoteReady(false);
    const email = session.email.trim().toLowerCase();
    const today = getLocalDateKey();
    try {
      if (localStorage.getItem(getQuoteStorageKey(email)) === today) {
        setDailyQuote(null);
        setDailyQuoteReady(true);
        return;
      }
      // Mark it before opening so refreshing or dismissing won't repeatedly interrupt the user.
      localStorage.setItem(getQuoteStorageKey(email), today);
    } catch {
      // Still show today's quote when browser storage is disabled.
    }
    setDailyQuote(getDailyQuote(email));
    setDailyQuoteReady(true);
  }, [session?.access_token, session?.email, verifiedToken]);

  // The first-time tutorial appears only after the daily quote has been handled.
  useEffect(() => {
    if (!session || verifiedToken !== session.access_token || !dailyQuoteReady || dailyQuote) return;
    const key = tutorialStorageKey(session.email);
    try {
      if (localStorage.getItem(key)) return;
    } catch { /* Keep onboarding available if browser storage is disabled. */ }
    setTutorialTrackId(null);
    setTutorialStep(0);
    setTutorialOpen(true);
  }, [session?.access_token, session?.email, verifiedToken, dailyQuoteReady, dailyQuote]);

  function closeTutorial(status: "completed" | "dismissed" = "dismissed") {
    if (session) {
      try { localStorage.setItem(tutorialStorageKey(session.email), status); }
      catch { /* The guide can still be closed when storage is unavailable. */ }
    }
    setTutorialOpen(false);
    setTutorialTrackId(null);
    setTutorialStep(0);
  }

  function openTutorial() {
    setTutorialTrackId(null);
    setTutorialStep(0);
    setTutorialOpen(true);
  }

  function selectTutorialTrack(trackId: TutorialTrackId) {
    setTutorialTrackId(trackId);
    setTutorialStep(0);
  }

  useEffect(() => {
    if (!dailyQuote) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDailyQuote(null);
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [dailyQuote]);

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
  const selectedTheme = themes.find((theme) => theme.id === activeTheme) ?? themes[0];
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
          <form data-testid="login-form" onSubmit={login}>
            <label>
              Work email
              <input
                data-testid="login-email"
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
                data-testid="login-password"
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
            <button data-testid="login-submit" className="primary" disabled={busy}>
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
    <div className={`app theme-${activeTheme}${selectedTheme.dark ? " dark" : ""}`}>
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
            .filter((n) => n[0] === "settings" || session.modules.includes(n[0]))
            .map(([id, name, Icon], i) => (
              <button
                key={id}
                data-testid={`nav-${id}`}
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
            <button data-testid="tutorial-open" className="tutorial-trigger" type="button" onClick={openTutorial} aria-label="Open newcomer tutorial">
              <BookOpen size={16} /> <span>Tutorial</span>
            </button>
            <button
              className="icon"
              aria-label="Toggle color theme"
              onClick={() => setActiveTheme(selectedTheme.dark ? "nexora" : "midnight")}
            >
              {selectedTheme.dark ? <Sun size={19} /> : <Moon size={19} />}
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
              {session.modules.includes("reports") && !BUSINESS_MODULES.includes(page) && !["reports","dashboard","forecasting","simulations","copilot","admin","settings"].includes(page) && (
                <button onClick={() => download("pdf")} disabled={busy}>
                  <Download size={16} /> Export report
                </button>
              )}
            </div>
          </div>
          <div className="filterbar" style={["dashboard","reports","admin","settings"].includes(page) ? {display:"none"} : undefined}>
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
          {!session.modules.includes(page) && page !== "settings" ? (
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
              {page === "settings" && <ThemeSettings activeTheme={activeTheme} onThemeChange={setActiveTheme} api={api} />}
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
      {tutorialOpen && session && (() => {
        const selectedTrack = tutorialTracks.find((track) => track.id === tutorialTrackId);
        const step = selectedTrack?.steps[tutorialStep];
        const stepCount = selectedTrack?.steps.length ?? 0;
        const isLastStep = Boolean(selectedTrack && tutorialStep === selectedTrack.steps.length - 1);
        return (
          <div className="tutorial-backdrop" onClick={() => closeTutorial("dismissed")}>
            <section className="tutorial-dialog" role="dialog" data-testid="newcomer-tutorial" aria-modal="true" aria-labelledby="tutorial-title" onClick={(event) => event.stopPropagation()}>
              <div className="tutorial-accent" />
              <header className="tutorial-dialog-header">
                <div className="tutorial-brand"><span><BookOpen size={18} /></span><div><b>Nexora Learning Center</b><small>SMARTBIZ 360 · NEW USER GUIDE</small></div></div>
                <button data-testid="tutorial-close" type="button" className="tutorial-close" aria-label="Close tutorial" onClick={() => closeTutorial("dismissed")}><X size={18} /></button>
              </header>
              {!selectedTrack ? (
                <div className="tutorial-choice-screen">
                  <span className="tutorial-eyebrow">START HERE, GO ANYWHERE</span>
                  <h2 id="tutorial-title">Welcome to Nexora. What would you like to learn?</h2>
                  <p className="tutorial-intro">Choose a path that fits your work. You can switch paths or reopen this guide whenever you need it.</p>
                  <div className="tutorial-track-grid">
                    {tutorialTracks.map((track) => {
                      const TrackIcon = track.icon;
                      const locked = Boolean(track.adminOnly && session.role.trim().toUpperCase() !== "ADMIN");
                      return (
                        <button type="button" key={track.id} data-testid={`tutorial-track-${track.id}`} className={`tutorial-track-card ${locked ? "locked" : ""}`} onClick={() => selectTutorialTrack(track.id)}>
                          <span className="tutorial-track-icon"><TrackIcon size={19} /></span>
                          <span className="tutorial-track-copy"><b>{track.label}</b><small>{track.subtitle}</small><em>{track.length}{locked ? " · ADMIN ACCESS REQUIRED" : ""}</em></span>
                          <ChevronRight size={17} />
                        </button>
                      );
                    })}
                  </div>
                  <div className="tutorial-dialog-footer"><span>About 3–5 minutes per path</span><button type="button" className="tutorial-secondary" data-testid="tutorial-skip" onClick={() => closeTutorial("dismissed")}>Skip for now</button></div>
                </div>
              ) : (
                <div className="tutorial-step-screen">
                  <button type="button" className="tutorial-backlink" onClick={() => { setTutorialTrackId(null); setTutorialStep(0); }}><ChevronRight size={15} /> All learning paths</button>
                  <div className="tutorial-step-progress-top"><span>{selectedTrack.label}</span><span>STEP {tutorialStep + 1} OF {stepCount}</span></div>
                  <div className="tutorial-progress"><i style={{ width: `${((tutorialStep + 1) / stepCount) * 100}%` }} /></div>
                  <div className="tutorial-step-content">
                    <span className="tutorial-step-number">{String(tutorialStep + 1).padStart(2, "0")}</span>
                    <h2 id="tutorial-title">{step?.title}</h2>
                    <p className="tutorial-step-body">{step?.body}</p>
                    <div className="tutorial-tip-list">
                      {step?.tips.map((tip, index) => <div className="tutorial-tip" key={tip}><span>{index + 1}</span><p>{tip}</p></div>)}
                    </div>
                  </div>
                  <div className="tutorial-dialog-footer tutorial-navigation">
                    <button type="button" className="tutorial-secondary" data-testid="tutorial-skip" onClick={() => closeTutorial("dismissed")}>Skip tutorial</button>
                    <div className="tutorial-nav-buttons">
                      <button type="button" className="tutorial-secondary" data-testid="tutorial-back" disabled={tutorialStep === 0} onClick={() => setTutorialStep((current) => Math.max(0, current - 1))}>Back</button>
                      {isLastStep ? (
                        <button type="button" className="tutorial-primary" data-testid="tutorial-finish" onClick={() => closeTutorial("completed")}>Finish guide <Check size={16} /></button>
                      ) : (
                        <button type="button" className="tutorial-primary" data-testid="tutorial-next" onClick={() => setTutorialStep((current) => Math.min(stepCount - 1, current + 1))}>Next step <ArrowUpRight size={16} /></button>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </section>
          </div>
        );
      })()}
      {dailyQuote && (
        <div className="daily-quote-backdrop" onClick={() => setDailyQuote(null)}>
          <section
            className="daily-quote-card"
            role="dialog"
            aria-modal="true"
            data-testid="daily-quote-dialog"
            aria-labelledby="daily-quote-title"
            aria-describedby="daily-quote-text"
            onClick={(event) => event.stopPropagation()}
          >
            <button data-testid="quote-dismiss" className="daily-quote-close" type="button" aria-label="Close quote of the day" onClick={() => setDailyQuote(null)}>
              <X size={18} />
            </button>
            <div className="daily-quote-mark"><Sparkles size={18} /></div>
            <span className="daily-quote-kicker">YOUR DAILY RESET · {getLocalDateKey()}</span>
            <h2 id="daily-quote-title">Quote of the Day</h2>
            <div className="daily-quote-glyph" aria-hidden="true">“</div>
            <blockquote id="daily-quote-text">{dailyQuote.text}</blockquote>
            <div className="daily-quote-rule"><span /></div>
            <p className="daily-quote-footer">A Nexora Daily Insight</p>
            <button className="daily-quote-continue" type="button" onClick={() => setDailyQuote(null)}>
              Let’s get started <ArrowUpRight size={16} />
            </button>
          </section>
        </div>
      )}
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
