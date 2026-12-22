import { useEffect, useRef, useState } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { api } from "../api";
import { useMe } from "../me";
import { Icon } from "./Icon";

export function TopBar() {
  const { me } = useMe();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => setOpen(false), [location.pathname]);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  async function signOut() {
    try { await api("/auth/logout", { method: "POST" }); } finally { window.location.assign("/"); }
  }

  const links = me ? (
    <>
      {me.is_organiser && <NavLink to="/sessions">Sessions</NavLink>}
      {me.is_admin && <NavLink to="/admin/people">People</NavLink>}
      <NavLink to="/my-attendance">My attendance</NavLink>
      <button type="button" onClick={signOut}>Sign out</button>
    </>
  ) : null;

  return (
    <header className="topbar">
      <Link className="brand" to="/">
        <span className="brand-mark"><Icon name="qr" /></span>QR Attendance
      </Link>
      {me && (
        <>
          <nav className="nav" aria-label="Main">{links}</nav>
          <button type="button" className="menu-btn" aria-expanded={open} aria-controls="main-menu"
            onClick={() => setOpen((o) => !o)}>
            <Icon name="menu" />Menu
          </button>
          {open && <div id="main-menu" className="menu-list" ref={menuRef}><nav aria-label="Main menu">{links}</nav></div>}
        </>
      )}
    </header>
  );
}
