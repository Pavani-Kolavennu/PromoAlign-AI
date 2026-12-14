import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useOutletContext } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  DollarSign,
  Megaphone,
  Package,
  RefreshCw,
  Users,
} from 'lucide-react';
import { getDashboardSummary } from '../services/api';
import PageHeader from '../components/common/PageHeader';
import DemoBanner from '../components/common/DemoBanner';
import MetricCard from '../components/common/MetricCard';
import StatusBadge from '../components/common/StatusBadge';
import Loader from '../components/common/Loader';
import ErrorMessage from '../components/common/ErrorMessage';
import EmptyState from '../components/common/EmptyState';
import SalesChart from '../components/charts/SalesChart';
import InventoryChart from '../components/charts/InventoryChart';
import CategoryChart from '../components/charts/CategoryChart';
import { formatCurrency, formatDate, formatNumber } from '../utils/formatters';

export default function Dashboard() {
  const { globalSearch = '' } = useOutletContext() || {};
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [demoState, setDemoState] = useState({ isDemo: false, reason: null });

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await getDashboardSummary();
      setSummary(result.data);
      setDemoState({ isDemo: result.isDemo, reason: result.errorReason });
    } catch (err) {
      setError(err.message || 'Failed to load dashboard overview.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const query = globalSearch.trim().toLowerCase();

  const filteredRecommendations = useMemo(() => {
    const list = summary?.recent_recommendations || [];
    if (!query) return list;
    return list.filter(
      (item) =>
        item.product_name?.toLowerCase().includes(query) ||
        item.status?.toLowerCase().includes(query)
    );
  }, [summary, query]);

  const filteredCampaigns = useMemo(() => {
    const list = summary?.recent_campaigns || [];
    if (!query) return list;
    return list.filter(
      (item) =>
        item.campaign_name?.toLowerCase().includes(query) ||
        item.status?.toLowerCase().includes(query)
    );
  }, [summary, query]);

  if (loading) {
    return <Loader message="Loading Overview Dashboard..." />;
  }

  if (error) {
    return (
      <ErrorMessage
        title="Dashboard Overview Unavailable"
        message={error}
        onRetry={loadDashboard}
      />
    );
  }

  if (!summary) {
    return (
      <EmptyState
        title="No dashboard metrics available"
        message="No overview analytics data was returned by the backend."
        action={
          <button type="button" className="btn btn-primary" onClick={loadDashboard}>
            <RefreshCw size={14} />
            Refresh Data
          </button>
        }
      />
    );
  }

  const kpis = summary.kpis || {};

  return (
    <div>
      <PageHeader
        title="Executive Overview"
        subtitle="Real-time alignment across revenue performance, stock health, AI promotion matches, and active campaigns."
        actions={
          <button type="button" className="btn btn-secondary" onClick={loadDashboard}>
            <RefreshCw size={14} />
            Refresh
          </button>
        }
      />

      <DemoBanner
        isDemo={demoState.isDemo}
        reason={demoState.reason}
        onRetry={loadDashboard}
      />

      <section className="kpi-grid-5" aria-label="Key Performance Indicators">
        <MetricCard
          label="Total Revenue"
          value={formatCurrency(kpis.total_revenue)}
          change={kpis.total_revenue_change}
          description="Gross retail & promo revenue"
          icon={DollarSign}
          tone="indigo"
        />
        <MetricCard
          label="Total Customers"
          value={formatNumber(kpis.total_customers)}
          change={kpis.total_customers_change}
          description="Segmented active shoppers"
          icon={Users}
          tone="blue"
        />
        <MetricCard
          label="Total Products"
          value={formatNumber(kpis.total_products)}
          change={kpis.total_products_change}
          description="Tracked catalog SKUs"
          icon={Package}
          tone="green"
        />
        <MetricCard
          label="Low Stock Alerts"
          value={formatNumber(kpis.low_stock_alerts)}
          change={kpis.low_stock_alerts_change}
          description="Below safety threshold"
          icon={AlertTriangle}
          tone="amber"
        />
        <MetricCard
          label="Active Campaigns"
          value={formatNumber(kpis.active_campaigns)}
          change={kpis.active_campaigns_change}
          description="Live aligned promotions"
          icon={Megaphone}
          tone="indigo"
        />
      </section>

      <section className="dashboard-charts-row" aria-label="Primary Analytics Charts">
        <SalesChart data={summary.sales_performance || []} />
        <InventoryChart data={summary.inventory_status || []} />
      </section>

      <section className="dashboard-bottom-grid" aria-label="Category & Activity Breakdown">
        <CategoryChart data={summary.category_performance || []} />

        <div className="surface-card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Recent AI Recommendations</h2>
              <p className="card-subtitle">Top inventory-matched discount proposals</p>
            </div>
            <Link
              to="/recommendations"
              className="btn btn-secondary btn-sm"
              style={{ textDecoration: 'none' }}
            >
              View All <ArrowRight size={13} />
            </Link>
          </div>
          {filteredRecommendations.length === 0 ? (
            <div className="card-body">
              <EmptyState
                title="No matching recommendations"
                message="Clear your quick filter or inspect the AI Recommendations page."
              />
            </div>
          ) : (
            <div className="activity-list">
              {filteredRecommendations.map((rec) => (
                <div key={rec.id} className="activity-row">
                  <div className="activity-main">
                    <span className="activity-title">{rec.product_name}</span>
                    <span className="activity-sub">
                      Suggested Discount: <strong>{rec.suggested_discount}%</strong> · Est.{' '}
                      {formatCurrency(rec.expected_revenue)}
                    </span>
                  </div>
                  <div className="activity-meta">
                    <StatusBadge status={rec.status} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="surface-card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Recent Campaign Activity</h2>
              <p className="card-subtitle">Latest promotion approvals &amp; launches</p>
            </div>
            <Link
              to="/campaigns"
              className="btn btn-secondary btn-sm"
              style={{ textDecoration: 'none' }}
            >
              Manage <ArrowRight size={13} />
            </Link>
          </div>
          {filteredCampaigns.length === 0 ? (
            <div className="card-body">
              <EmptyState
                title="No matching campaigns"
                message="Clear your quick filter or open Campaign Management."
              />
            </div>
          ) : (
            <div className="activity-list">
              {filteredCampaigns.map((cmp) => (
                <div key={cmp.id} className="activity-row">
                  <div className="activity-main">
                    <span className="activity-title">{cmp.campaign_name}</span>
                    <span className="activity-sub">{formatDate(cmp.date)}</span>
                  </div>
                  <div className="activity-meta">
                    <StatusBadge status={cmp.status} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
