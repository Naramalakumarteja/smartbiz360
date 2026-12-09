import { useEffect, useMemo, useRef, useState } from "react";
import { Camera, CircleHelp, X, Upload, Check, ShieldCheck, Sparkles, Palette } from "lucide-react";
import { apiUrl } from "./apiUrl";

type Person = {
  id: number; email: string; role: string; avatar_key: string;
  has_custom_avatar: boolean; avatar_updated_at: string;
};
type PresenceResponse = { count: number; users: Person[] };
type Props = { token: string; email: string; role: string };

const PRESETS = [
  { key: "mint-fox", label: "Mint Fox", emoji: "🦊" },
  { key: "violet-panda", label: "Violet Panda", emoji: "🐼" },
  { key: "coral-cat", label: "Coral Cat", emoji: "🐱" },
  { key: "blue-robot", label: "Blue Robot", emoji: "🤖" },
  { key: "golden-tiger", label: "Golden Tiger", emoji: "🐯" },
  { key: "sky-axolotl", label: "Sky Axolotl", emoji: "🦎" },
  { key: "rose-unicorn", label: "Rose Unicorn", emoji: "🦄" },
  { key: "teal-octopus", label: "Teal Octopus", emoji: "🐙" },
] as const;
type PresetKey = typeof PRESETS[number]["key"];
type AdminEffect = "aurora" | "cosmic" | "ember";
const ADMIN_EFFECTS: { key: AdminEffect; label: string; detail: string }[] = [
  { key: "aurora", label: "Aurora", detail: "Northern lights" },
  { key: "cosmic", label: "Cosmic", detail: "Nebula glow" },
  { key: "ember", label: "Ember", detail: "Warm energy" },
];
function readAdminEffect(email: string): AdminEffect {
  try {
    const value = localStorage.getItem(`nexora-admin-profile-effect:${email.trim().toLowerCase()}`);
    return ADMIN_EFFECTS.some((effect) => effect.key === value) ? value as AdminEffect : "aurora";
  } catch { return "aurora"; }
}

function authHeaders(token: string) { return { Authorization: `Bearer ${token}` }; }

function Face({ person, urls, size = "normal" }: {
  person?: Person; urls: Record<number, string>; size?: "normal" | "small";
}) {
  const key = (PRESETS.some((item) => item.key === person?.avatar_key)
    ? person?.avatar_key : "mint-fox") as PresetKey;
  const preset = PRESETS.find((item) => item.key === key) || PRESETS[0];
  const src = person?.has_custom_avatar ? urls[person.id] : undefined;
  return (
    <span className={`presence-face presence-face--${key} presence-face--${size}`} aria-hidden="true">
      {src ? <img src={src} alt="" /> : <span>{preset.emoji}</span>}
    </span>
  );
}

async function responseJson(response: Response) {
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "The profile action failed.");
  return body;
}

async function resizeImage(file: File): Promise<string> {
  if (!file.type.match(/^image\/(png|jpeg|webp)$/i)) throw new Error("Choose a PNG, JPEG, or WebP image.");
  if (file.size > 5 * 1024 * 1024) throw new Error("Please choose an image smaller than 5 MB.");
  const objectUrl = URL.createObjectURL(file);
  try {
    const image = await new Promise<HTMLImageElement>((resolve, reject) => {
      const loaded = new Image();
      loaded.onload = () => resolve(loaded);
      loaded.onerror = () => reject(new Error("This image could not be opened."));
      loaded.src = objectUrl;
    });
    if (image.naturalWidth * image.naturalHeight > 20_000_000) throw new Error("That image has too many pixels.");
    const canvas = document.createElement("canvas");
    canvas.width = 160; canvas.height = 160;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Your browser could not prepare this image.");
    const scale = Math.max(160 / image.naturalWidth, 160 / image.naturalHeight);
    const cropWidth = 160 / scale, cropHeight = 160 / scale;
    context.drawImage(image, (image.naturalWidth - cropWidth) / 2, (image.naturalHeight - cropHeight) / 2,
      cropWidth, cropHeight, 0, 0, 160, 160);
    return canvas.toDataURL("image/webp", 0.8);
  } finally { URL.revokeObjectURL(objectUrl); }
}

export default function TeamPresence({ token, email, role }: Props) {
  const [users, setUsers] = useState<Person[]>([]);
  const [count, setCount] = useState(0);
  const [status, setStatus] = useState<"loading" | "ready" | "unavailable">("loading");
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);
  const avatarCache = useRef<Record<number, { version: string; url: string }>>({});
  const [avatarUrls, setAvatarUrls] = useState<Record<number, string>>({});
  const isAdmin = role.trim().toUpperCase() === "ADMIN";
  const [adminEffect, setAdminEffect] = useState<AdminEffect>(() => readAdminEffect(email));
  const me = users.find((person) => person.email.toLowerCase() === email.toLowerCase());
  const adminDisplayName = email.split("@")[0].replace(/[._-]+/g, " ").replace(/\b\w/g, (character) => character.toUpperCase()) || "Workspace Admin";
  useEffect(() => { setAdminEffect(readAdminEffect(email)); }, [email]);

  function chooseAdminEffect(effect: AdminEffect) {
    setAdminEffect(effect);
    try { localStorage.setItem(`nexora-admin-profile-effect:${email.trim().toLowerCase()}`, effect); }
    catch { /* The visual effect still works if local storage is disabled. */ }
  }

  const avatarSignature = useMemo(
    () => users.map((person) => `${person.id}:${person.has_custom_avatar ? person.avatar_updated_at : "preset"}`).sort().join("|"),
    [users],
  );

  useEffect(() => {
    let active = true, pending = false;
    const poll = async () => {
      if (pending) return;
      pending = true;
      try {
        const heartbeat = await fetch(apiUrl("/presence/heartbeat"), { method: "POST", headers: authHeaders(token) });
        await responseJson(heartbeat);
        const result = await fetch(apiUrl("/presence/online"), { headers: authHeaders(token) });
        const data = await responseJson(result) as PresenceResponse;
        if (active) {
          setUsers(data.users || []);
          setCount(Number(data.count) || 0);
          setStatus("ready");
        }
      } catch {
        if (active) setStatus("unavailable");
      } finally { pending = false; }
    };
    void poll();
    const timer = window.setInterval(poll, 20_000);
    return () => { active = false; window.clearInterval(timer); };
  }, [token]);

  useEffect(() => {
    let active = true;
    const targets = users.filter((person) => person.has_custom_avatar);
    const keepIds = new Set(targets.map((person) => person.id));
    for (const id of Object.keys(avatarCache.current).map(Number)) {
      if (!keepIds.has(id)) {
        URL.revokeObjectURL(avatarCache.current[id].url);
        delete avatarCache.current[id];
        setAvatarUrls((previous) => { const next = { ...previous }; delete next[id]; return next; });
      }
    }
    for (const person of targets) {
      if (avatarCache.current[person.id]?.version === person.avatar_updated_at) continue;
      void (async () => {
        try {
          const response = await fetch(apiUrl(`/presence/avatar/${person.id}`), { headers: authHeaders(token) });
          if (!response.ok) return;
          const url = URL.createObjectURL(await response.blob());
          if (!active) { URL.revokeObjectURL(url); return; }
          const old = avatarCache.current[person.id];
          avatarCache.current[person.id] = { version: person.avatar_updated_at, url };
          setAvatarUrls((previous) => ({ ...previous, [person.id]: url }));
          if (old) URL.revokeObjectURL(old.url);
        } catch { /* Use the animated preset if the saved photo cannot load. */ }
      })();
    }
    return () => { active = false; };
  }, [avatarSignature, token]);

  useEffect(() => () => {
    Object.values(avatarCache.current).forEach((entry) => URL.revokeObjectURL(entry.url));
    avatarCache.current = {};
  }, []);

  async function savePreset(key: PresetKey) {
    setSaving(true); setError(""); setMessage("");
    try {
      const response = await fetch(apiUrl("/presence/avatar"), {
        method: "PUT", headers: { ...authHeaders(token), "Content-Type": "application/json" },
        body: JSON.stringify({ avatar_key: key }),
      });
      const result = await responseJson(response);
      setUsers((previous) => previous.map((person) => person.email.toLowerCase() === email.toLowerCase()
        ? { ...person, avatar_key: key, has_custom_avatar: false, avatar_updated_at: result.avatar_updated_at }
        : person));
      setMessage("Avatar updated.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not update your avatar."); }
    finally { setSaving(false); }
  }

  async function uploadPhoto(file?: File) {
    if (!file) return;
    setSaving(true); setError(""); setMessage("");
    try {
      const imageData = await resizeImage(file);
      const response = await fetch(apiUrl("/presence/avatar"), {
        method: "PUT", headers: { ...authHeaders(token), "Content-Type": "application/json" },
        body: JSON.stringify({ avatar_key: me?.avatar_key || "mint-fox", image_data: imageData }),
      });
      const result = await responseJson(response);
      setUsers((previous) => previous.map((person) => person.email.toLowerCase() === email.toLowerCase()
        ? { ...person, has_custom_avatar: true, avatar_updated_at: result.avatar_updated_at }
        : person));
      setMessage("Your photo is saved in the workspace.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not upload your photo."); }
    finally { setSaving(false); if (fileInput.current) fileInput.current.value = ""; }
  }

  return (
    <div className="presence-control">
      <button data-testid="profile-trigger" className="presence-profile-trigger" type="button" aria-label="Open profile and avatar settings"
        aria-expanded={open} onClick={() => { setOpen((value) => !value); setError(""); setMessage(""); }}>
        <Face person={me} urls={avatarUrls} size="small" />
      </button>
      <button className="presence-count-trigger" type="button"
        aria-label={status === "ready" ? `${count} people online` : "Online presence status"}
        onClick={() => { setOpen((value) => !value); setError(""); setMessage(""); }}>
        <span className={`presence-live-dot ${status === "ready" ? "is-live" : ""}`} />
        {status === "ready" ? `${count} online` : status === "loading" ? "Connecting…" : "Presence unavailable"}
      </button>


      {open && isAdmin && (
        <div className="admin-profile-overlay" role="presentation" onClick={() => setOpen(false)}>
          <section
            className={`admin-profile-showcase admin-effect--${adminEffect}`}
            role="dialog"
            data-testid="admin-profile-studio"
            aria-modal="true"
            aria-label="Administrator profile studio"
            onClick={(event) => event.stopPropagation()}
          >
            <aside className="admin-profile-sidebar">
              <div className="admin-profile-sidebar-head">
                <div className="admin-studio-brand"><span className="admin-studio-brand-icon"><Palette size={17} /></span><span><b>Profile Studio</b><small>NEXORA ADMIN</small></span></div>
                <button type="button" className="admin-studio-close" aria-label="Close profile studio" onClick={() => setOpen(false)}><X size={18} /></button>
              </div>
              <div className="admin-studio-identity">
                <div className="admin-studio-avatar-wrap">
                  <Face person={me} urls={avatarUrls} />
                  <span className="admin-studio-online" title="Online" />
                </div>
                <div className="admin-studio-identity-copy"><b>{adminDisplayName}</b><span>{email}</span><small><ShieldCheck size={12} /> Administrator</small></div>
              </div>
              <div className="admin-studio-section-title"><span>PROFILE EFFECT</span><small>Admin only</small></div>
              <div className="admin-effect-options">
                {ADMIN_EFFECTS.map((effect) => (
                  <button key={effect.key} type="button" className={`admin-effect-option ${adminEffect === effect.key ? "selected" : ""}`}
                    aria-pressed={adminEffect === effect.key} onClick={() => chooseAdminEffect(effect.key)}>
                    <span className={`admin-effect-mini admin-effect-mini--${effect.key}`}><i /><i /><i /></span>
                    <span><b>{effect.label}</b><small>{effect.detail}</small></span>
                    {adminEffect === effect.key && <Check size={15} />}
                  </button>
                ))}
              </div>
              <div className="admin-studio-section-title"><span>AVATAR DECORATION</span><small>Choose a look</small></div>
              <div className="presence-avatar-grid admin-avatar-grid">
                {PRESETS.map((preset) => <button key={preset.key} type="button" className="presence-avatar-option"
                  disabled={saving} aria-pressed={!me?.has_custom_avatar && me?.avatar_key === preset.key}
                  title={preset.label} onClick={() => void savePreset(preset.key)}>
                  <span className={`presence-face presence-face--${preset.key}`}><span>{preset.emoji}</span></span>
                  <small>{preset.label.split(" ")[1]}</small>
                  {!me?.has_custom_avatar && me?.avatar_key === preset.key && <Check className="presence-selected" size={13} />}
                </button>)}
              </div>
              <input ref={fileInput} className="presence-file-input" type="file" accept="image/png,image/jpeg,image/webp"
                onChange={(event) => void uploadPhoto(event.currentTarget.files?.[0])} />
              <button type="button" className="admin-studio-upload" disabled={saving} onClick={() => fileInput.current?.click()}>
                {saving ? <span className="presence-spinner" /> : <Camera size={15} />}
                Upload profile picture
                <Upload size={14} />
              </button>
              <small className="admin-studio-note">PNG, JPG or WebP · square crop · stored in the workspace database</small>
              {message && <p className="presence-message" role="status">{message}</p>}
              {error && <p className="presence-error" role="alert">{error}</p>}
            </aside>
            <div className="admin-profile-stage">
              <div className="admin-stage-topline"><span><Sparkles size={15} /> MOTION PROFILE</span><span>LIVE PREVIEW</span></div>
              <div className="admin-stage-orb admin-stage-orb-one" />
              <div className="admin-stage-orb admin-stage-orb-two" />
              <div className="admin-stage-orb admin-stage-orb-three" />
              <div className="admin-profile-preview-card">
                <div className="admin-profile-cover">
                  <div className="admin-cover-stars"><i /><i /><i /><i /><i /><i /><i /><i /><i /></div>
                  <span className="admin-cover-tag"><Sparkles size={12} /> NEXORA ELITE</span>
                  <div className="admin-cover-wave" />
                </div>
                <div className="admin-preview-profile-body">
                  <div className="admin-preview-avatar-ring"><Face person={me} urls={avatarUrls} /></div>
                  <div className="admin-preview-action"><span className="admin-presence-pill"><i /> Online</span><span className="admin-role-badge"><ShieldCheck size={12} /> ADMIN</span></div>
                  <div className="admin-preview-nameplate"><b>{adminDisplayName}</b><span><Sparkles size={13} /> WORKSPACE GUARDIAN</span></div>
                  <p className="admin-preview-email">{email}</p>
                  <div className="admin-preview-divider" />
                  <div className="admin-preview-about"><span>ABOUT ME</span><p>Building a sharper view of the business, one insight at a time.</p></div>
                  <div className="admin-preview-stats"><span><b>{count}</b><small>TEAM ONLINE</small></span><span><b>ADMIN</b><small>ACCESS LEVEL</small></span><span><b>NEXORA</b><small>WORKSPACE</small></span></div>
                </div>
              </div>
              <div className="admin-profile-stage-footer"><span className="admin-motion-indicator"><i /> Motion is on</span><span>Special profile cosmetics are visible to administrators only.</span></div>
              <div className="admin-stage-online-strip">
                <div><b>Team presence</b><small>{status === "ready" ? `${count} online now` : status === "loading" ? "Connecting…" : "Presence unavailable"}</small></div>
                <div className="admin-stage-online-people">
                  {users.slice(0, 7).map((person) => <span className="admin-online-avatar" key={person.id} title={person.email}>
                    <Face person={person} urls={avatarUrls} size="small" />
                    <i />
                  </span>)}
                  {users.length > 7 && <span className="admin-online-overflow">+{users.length - 7}</span>}
                </div>
              </div>
            </div>
          </section>
        </div>
      )}
      {open && !isAdmin && <section data-testid="team-presence-popover" className="presence-popover" aria-label="Team presence and profile">
        <div className="presence-popover-head">
          <div><b>Team presence</b><small>{status === "ready" ? `${count} online now` : status === "loading" ? "Connecting to workspace…" : "Presence service unavailable"}</small></div>
          <button className="icon presence-close" type="button" aria-label="Close presence panel" onClick={() => setOpen(false)}><X size={17} /></button>
        </div>
        <div className="presence-me">
          <Face person={me} urls={avatarUrls} />
          <div className="presence-person-meta"><b>You</b><span>{email}</span><small>{role}</small></div>
        </div>
        <div className="presence-section-title"><span>Animated avatars</span><small>Choose one</small></div>
        <div className="presence-avatar-grid">
          {PRESETS.map((preset) => <button key={preset.key} type="button" className="presence-avatar-option"
            disabled={saving} aria-pressed={!me?.has_custom_avatar && me?.avatar_key === preset.key}
            title={preset.label} onClick={() => void savePreset(preset.key)}>
            <span className={`presence-face presence-face--${preset.key}`}><span>{preset.emoji}</span></span>
            <small>{preset.label.split(" ")[1]}</small>
            {!me?.has_custom_avatar && me?.avatar_key === preset.key && <Check className="presence-selected" size={13} />}
          </button>)}
        </div>
        <input ref={fileInput} className="presence-file-input" type="file" accept="image/png,image/jpeg,image/webp"
          onChange={(event) => void uploadPhoto(event.currentTarget.files?.[0])} />
        <button type="button" className="presence-upload-button" disabled={saving} onClick={() => fileInput.current?.click()}>
          {saving ? <span className="presence-spinner" /> : <Camera size={16} />}
          Upload your photo from this device <Upload size={14} />
        </button>
        <small className="presence-upload-note">PNG, JPG or WebP · cropped to a square · stored in the workspace database</small>
        {message && <p className="presence-message" role="status">{message}</p>}
        {error && <p className="presence-error" role="alert">{error}</p>}
        <div className="presence-section-title presence-online-heading"><span>Online now</span><small>{count}</small></div>
        {status === "ready" && users.length === 0 && <p className="presence-empty">No active users found.</p>}
        {status !== "ready" && <p className="presence-empty"><CircleHelp size={15} /> Online status appears after the backend update is deployed.</p>}
        {users.map((person) => <div key={person.id} className="presence-person">
          <Face person={person} urls={avatarUrls} size="small" />
          <div className="presence-person-meta">
            <b>{person.email.toLowerCase() === email.toLowerCase() ? "You" : person.email}</b>
            {person.email.toLowerCase() === email.toLowerCase() && <span>{person.email}</span>}
            <small>{person.role}</small>
          </div>
          <span className="presence-online-badge"><i /> Online</span>
        </div>)}
      </section>}
    </div>
  );
}
