import React, { useEffect, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import Sidebar from './Sidebar';
import Navbar from './Navbar';

const ROUTE_META = {
  '/dashboard': { title: 'Overview Dashboard', breadcrumb: 'Overview' },
  '/products': { title: 'Product Inventory', breadcrumb: 'Inventory' },
  '/customers': { title: 'Customer Insights', breadcrumb: 'Customers' },
  '/recommendations': {
    title: 'AI Promotion Recommendations',
    breadcrumb: 'Recommendations',
  },
  '/campaigns': { title: 'Campaign Management', breadcrumb: 'Campaigns' },
};

export default function DashboardLayout() {
  const location = useLocation();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [globalSearch, setGlobalSearch] = useState('');

  useEffect(() => {
    setGlobalSearch('');
    setMobileMenuOpen(false);
  }, [location.pathname]);

  const meta = ROUTE_META[location.pathname] || {
    title: 'PromoAlign AI',
    breadcrumb: 'Workspace',
  };

  return (
    <div className={`app-shell ${sidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
      <Sidebar
        collapsed={sidebarCollapsed}
        mobileOpen={mobileMenuOpen}
        onToggleCollapse={() => setSidebarCollapsed((prev) => !prev)}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <div className="main-wrapper">
        <Navbar
          pageTitle={meta.title}
          breadcrumb={meta.breadcrumb}
          searchValue={globalSearch}
          onSearchChange={setGlobalSearch}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
        />

        <main className="main-content">
          <Outlet context={{ globalSearch, setGlobalSearch }} />
        </main>
      </div>
    </div>
  );
}
