import { useState } from "react";
import { ChartNoAxesCombined, Search } from "lucide-react";
import { money, title } from "./format";
export type Row = Record<string, string | number | boolean>;
export function Logo({ variant = "compact" }: { variant?: "compact" | "full" } = {}) {
  if (variant === "full") {
    return (
      <div className="logo logo-full">
        <img src="/assets/nexora-retail-intelligence.webp" alt="Nexora Retail Intelligence" />
      </div>
    );
  }
  return (
    <div className="logo">
      <span>
        <ChartNoAxesCombined size={25} />
      </span>
      <b>
        SMARTBIZ <em>360</em>
      </b>
    </div>
  );
}
export function Kpi({
  label,
  value,
  note,
  icon,
}: {
  label: string;
  value: string;
  note: string;
  icon?: React.ReactNode;
}) {
  return (
    <section className="kpi">
      <div>
        <span>{label}</span>
        {icon}
      </div>
      <strong>{value}</strong>
      <small>{note}</small>
    </section>
  );
}
export function DataTable({
  rows,
  compact = false,
}: {
  rows: Row[];
  compact?: boolean;
}) {
  const [search, setSearch] = useState(""),
    [sort, setSort] = useState(""),
    [asc, setAsc] = useState(true);
  const keys = Object.keys(rows[0] || {});
  const filtered = rows
    .filter((r) =>
      Object.values(r).join(" ").toLowerCase().includes(search.toLowerCase()),
    )
    .sort((a, b) =>
      typeof a[sort] === "number" && typeof b[sort] === "number"
        ? (Number(a[sort]) - Number(b[sort])) * (asc ? 1 : -1)
        : String(a[sort] ?? "").localeCompare(String(b[sort] ?? "")) *
          (asc ? 1 : -1),
    );
  return (
    <>
      {!compact && (
        <div className="table-search">
          <Search size={16} />
          <input
            aria-label="Search table"
            placeholder="Search records…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <span>{filtered.length} records</span>
        </div>
      )}
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              {keys.map((k) => (
                <th key={k}>
                  <button
                    onClick={() => {
                      setSort(k);
                      setAsc(sort === k ? !asc : true);
                    }}
                  >
                    {title(k)} {sort === k ? (asc ? "↑" : "↓") : ""}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered.map((r, i) => (
              <tr key={i}>
                {keys.map((k) => (
                  <td key={k}>
                    {typeof r[k] === "boolean" ? (
                      <span className="pill">{r[k] ? "Yes" : "No"}</span>
                    ) : typeof r[k] === "number" ? (
                      k.includes("revenue") ||
                      k.includes("profit") ||
                      k === "cost" ||
                      k === "salary" ||
                      k === "spend" ? (
                        money(Number(r[k]))
                      ) : (
                        Number(r[k]).toLocaleString("en-IN", {
                          maximumFractionDigits: 2,
                        })
                      )
                    ) : (
                      String(r[k])
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        {!filtered.length && (
          <div className="empty">No records match this view.</div>
        )}
      </div>
    </>
  );
}
