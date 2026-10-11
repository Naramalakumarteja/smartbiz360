import { Activity, BookOpen, ChartNoAxesCombined, Compass, Database, Palette, ShieldCheck } from "lucide-react";

export type TutorialStep = { title: string; body: string; tips: string[] };
export type TutorialTrack = {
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
export const tutorialTracks: TutorialTrack[] = [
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
export type TutorialTrackId = (typeof tutorialTracks)[number]["id"];

export function tutorialStorageKey(email: string): string {
  return `nexora-tutorial-status:${email.trim().toLowerCase()}`;
}
