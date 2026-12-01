import { NavLink, Outlet } from "react-router-dom";
import { useEffect, useState } from "react";
import { api } from "../api/client";

export function AppShell() {
  const [online, setOnline] = useState(false);

  useEffect(() => {
    let alive = true;
    const ping = () => {
      void api<{ status: string }>("/health")
        .then(() => alive && setOnline(true))
        .catch(() => alive && setOnline(false));
    };
    ping();
    const id = window.setInterval(ping, 15000);
    return () => {
      alive = false;
      window.clearInterval(id);
    };
  }, []);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            智盾<span>Agent</span>
          </div>
          <div className="brand-sub">四川工商职业技术学院 · 网络安全运营平台</div>
        </div>
        <nav className="nav-links">
          <NavLink to="/" end>
            对话
          </NavLink>
          <NavLink to="/agents">Agent</NavLink>
          <NavLink to="/arsenal">工具库</NavLink>
          <NavLink to="/settings">设置</NavLink>
        </nav>
        <div className="topbar-meta">
          <span className={`status-dot ${online ? "" : "offline"}`} />
          <span>{online ? "服务正常" : "服务离线"}</span>
        </div>
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  );
}
