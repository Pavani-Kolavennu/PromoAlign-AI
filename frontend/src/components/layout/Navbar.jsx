import React, { useEffect, useRef, useState } from 'react';
import { Bell, Calendar, ChevronRight, Menu, Search, X } from 'lucide-react';

const DEFAULT_NOTIFICATIONS = [
  {
    id: 'n-1',
    title: 'Low Stock Threshold Alert',
    description: '14 SKUs are currently below target safety stock levels.',
  },
  {
    id: 'n-2',
    title: 'AI Alignment Batch Ready',
    description: 'New promotion matches generated for overstocked inventory.',
  },
  {
    id: 'n-3',
    title: 'Campaign Approval Pending',
    description: 'Review pending high-margin campaigns in Campaign Management.',
  },
];

export default function Navbar({
  pageTitle,
  breadcrumb,
  searchValue,
  onSearchChange,
  onOpenMobileMenu,
}) {
  const [notifOpen, setNotifOpen] = useState(false);
  const popoverRef = useRef(null);

  useEffect(() => {
    const handleClickOutside = (event) => {
      if (popoverRef.current && !popoverRef.current.contains(event.target)) {
        setNotifOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const todayFormatted = new Date().toLocaleDateString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });

  return (
    <header className="top-navbar">
      <div className="navbar-left">
        <button
          type="button"
          className="mobile-menu-btn"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
        >
          <Menu size={18} />
        </button>

        <div className="navbar-heading">
          <div className="navbar-breadcrumb" aria-label="Breadcrumb">
            <span>PromoAlign AI</span>
            <ChevronRight size={12} />
            <span>{breadcrumb || pageTitle}</span>
          </div>
          <div className="navbar-title">{pageTitle}</div>
        </div>
      </div>

      <div className="navbar-right">
        <div className="navbar-search">
          <Search size={15} className="navbar-search-icon" />
          <input
            type="search"
            className="navbar-search-input"
            placeholder="Quick filter current view..."
            aria-label="Quick filter current view"
            value={searchValue}
            onChange={(e) => onSearchChange(e.target.value)}
          />
          {searchValue && (
            <button
              type="button"
              onClick={() => onSearchChange('')}
              aria-label="Clear quick filter"
              style={{
                position: 'absolute',
                right: 8,
                border: 'none',
                background: 'transparent',
                color: 'var(--text-muted)',
                display: 'flex',
                padding: 2,
              }}
            >
              <X size={13} />
            </button>
          )}
        </div>

        <div className="navbar-date" title="Current Date">
          <Calendar size={14} />
          <span>{todayFormatted}</span>
        </div>

        <div className="notification-wrapper" ref={popoverRef}>
          <button
            type="button"
            className="navbar-icon-btn"
            onClick={() => setNotifOpen((prev) => !prev)}
            aria-label="Notifications"
            aria-expanded={notifOpen}
          >
            <Bell size={17} />
            <span className="notification-dot" aria-hidden="true" />
          </button>

          {notifOpen && (
            <div className="notification-popover" role="region" aria-label="Notifications">
              <div className="notification-popover-header">
                <span>Platform Alerts</span>
                <span style={{ fontSize: 11, color: 'var(--accent-primary)' }}>
                  {DEFAULT_NOTIFICATIONS.length} active
                </span>
              </div>
              <div className="notification-list">
                {DEFAULT_NOTIFICATIONS.map((item) => (
                  <div key={item.id} className="notification-item">
                    <span className="notification-item-title">{item.title}</span>
                    <span className="notification-item-desc">{item.description}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="navbar-user">
          <div className="profile-avatar" aria-hidden="true">
            AR
          </div>
          <div className="navbar-user-info">
            <span className="navbar-user-name">Alex Rivera</span>
            <span className="navbar-user-role">Retail Planner</span>
          </div>
        </div>
      </div>
    </header>
  );
}
