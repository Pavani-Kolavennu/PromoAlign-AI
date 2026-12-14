import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  ChevronLeft,
  ChevronRight,
  LayoutDashboard,
  Megaphone,
  Package,
  Sparkles,
  Users,
  Zap,
} from 'lucide-react';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Overview', icon: LayoutDashboard },
  { to: '/products', label: 'Product Inventory', icon: Package },
  { to: '/customers', label: 'Customer Insights', icon: Users },
  { to: '/recommendations', label: 'AI Recommendations', icon: Sparkles },
  { to: '/campaigns', label: 'Campaign Management', icon: Megaphone },
];

export default function Sidebar({
  collapsed,
  mobileOpen,
  onToggleCollapse,
  onCloseMobile,
}) {
  return (
    <>
      {mobileOpen && (
        <div
          className="sidebar-backdrop"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}
      <aside
        className={`sidebar ${collapsed ? 'collapsed' : ''} ${
          mobileOpen ? 'mobile-open' : ''
        }`}
        aria-label="Primary Sidebar Navigation"
      >
        <div className="sidebar-header">
          <NavLink
            to="/dashboard"
            className="sidebar-brand"
            onClick={onCloseMobile}
          >
            <div className="brand-mark" aria-hidden="true">
              <Zap size={18} />
            </div>
            <div className="brand-text">
              <span className="brand-name">PromoAlign AI</span>
              <span className="brand-tagline">Retail Intelligence</span>
            </div>
          </NavLink>

          <button
            type="button"
            className="sidebar-collapse-btn"
            onClick={onToggleCollapse}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            <ChevronLeft size={16} />
          </button>
        </div>

        <nav className="sidebar-nav">
          <div className="sidebar-section-label">Analytics &amp; Planner</div>
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={onCloseMobile}
              title={collapsed ? label : undefined}
              className={({ isActive }) =>
                `nav-item ${isActive ? 'active' : ''}`
              }
            >
              <Icon size={18} className="nav-item-icon" />
              <span className="nav-item-label">{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="sidebar-expand-row">
            <button
              type="button"
              className="sidebar-collapse-btn"
              onClick={onToggleCollapse}
              aria-label="Expand sidebar"
              title="Expand sidebar"
            >
              <ChevronRight size={16} />
            </button>
          </div>

          <div className="sidebar-profile">
            <div className="profile-avatar" aria-hidden="true">
              AR
            </div>
            <div className="sidebar-profile-meta">
              <span className="sidebar-profile-name">Alex Rivera</span>
              <span className="sidebar-profile-role">VP Merchandising</span>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
