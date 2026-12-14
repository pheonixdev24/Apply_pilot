import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";

import { ProfileContext } from "../hooks/profileContext";
import { useProfile } from "../hooks/useProfile";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/agent", label: "Agent Control", end: false },
  { to: "/profile", label: "My Profile & Resume", end: false },
  { to: "/jobs", label: "Discovered Jobs", end: false },
  { to: "/applications", label: "Applications", end: false },
  { to: "/logs", label: "Activity Logs", end: false },
  { to: "/settings", label: "Settings", end: false },
];

export default function AppLayout() {
  const state = useProfile();
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const needsOnboarding = !state.loading && !state.error && !state.profile?.confirmed;

  return (
    <ProfileContext.Provider value={state}>
      <div className="shell">
        <aside className={`sidebar ${sidebarOpen ? "" : "collapsed"}`} aria-hidden={!sidebarOpen}>
          <div className="sidebar-header">
            <span className="brand">Navigation</span>
            <button
              type="button"
              className="btn small"
              onClick={() => setSidebarOpen(false)}
              aria-label="Collapse navigation drawer"
            >
              Hide
            </button>
          </div>
          <nav className="nav" aria-label="Main">
            {NAV_ITEMS.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.end}>
                {item.label}
              </NavLink>
            ))}
          </nav>
        </aside>
        <div className="main-area">
          <div className="topbar">
            {!sidebarOpen ? (
              <button
                type="button"
                className="btn small"
                onClick={() => setSidebarOpen(true)}
                aria-label="Open navigation drawer"
              >
                ☰ Menu
              </button>
            ) : (
              <span />
            )}
          </div>
          <main className="content">
            {needsOnboarding && (
              <div className="banner" role="status">
                Your profile is not confirmed yet. Finish onboarding in <NavLink to="/profile">My Profile & Resume</NavLink> before anything else can run.
              </div>
            )}
            <Outlet />
          </main>
        </div>
      </div>
    </ProfileContext.Provider>
  );
}
