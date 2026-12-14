import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Layers, RefreshCw, Repeat, ShoppingBag, Users } from 'lucide-react';
import { getCustomers } from '../services/api';
import PageHeader from '../components/common/PageHeader';
import DemoBanner from '../components/common/DemoBanner';
import MetricCard from '../components/common/MetricCard';
import SegmentDistributionChart from '../components/charts/SegmentDistributionChart';
import DataTable from '../components/common/DataTable';
import Loader from '../components/common/Loader';
import ErrorMessage from '../components/common/ErrorMessage';
import EmptyState from '../components/common/EmptyState';
import {
  formatCurrencyPrecise,
  formatNumber,
  formatPercent,
} from '../utils/formatters';

export default function Customers() {
  const { globalSearch = '' } = useOutletContext() || {};
  const [customerData, setCustomerData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [demoState, setDemoState] = useState({ isDemo: false, reason: null });

  const loadCustomers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getCustomers();
      setCustomerData(res.data);
      setDemoState({ isDemo: res.isDemo, reason: res.errorReason });
    } catch (err) {
      setError(err.message || 'Failed to load customer insights.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCustomers();
  }, [loadCustomers]);

  const segments = useMemo(() => {
    if (!customerData) return [];
    return Array.isArray(customerData.segments)
      ? customerData.segments
      : Array.isArray(customerData)
      ? customerData
      : [];
  }, [customerData]);

  const filteredSegments = useMemo(() => {
    const q = globalSearch.trim().toLowerCase();
    if (!q) return segments;
    return segments.filter(
      (seg) =>
        seg.segment_name?.toLowerCase().includes(q) ||
        seg.preferred_categories?.some((c) => c.toLowerCase().includes(q)) ||
        seg.promo_responsiveness?.toLowerCase().includes(q)
    );
  }, [segments, globalSearch]);

  const columns = useMemo(
    () => [
      {
        key: 'segment_name',
        label: 'Customer Segment',
        sortable: true,
        render: (row) => (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span
              className="legend-swatch"
              style={{ backgroundColor: row.color || '#4f46e5' }}
            />
            <strong>{row.segment_name}</strong>
          </div>
        ),
      },
      {
        key: 'customer_count',
        label: 'Customer Count',
        sortable: true,
        render: (row) => (
          <span className="tabular-nums">{formatNumber(row.customer_count)}</span>
        ),
      },
      {
        key: 'percentage',
        label: 'Segment Share',
        sortable: true,
        render: (row) => (
          <span className="tabular-nums">{formatPercent(row.percentage)}</span>
        ),
      },
      {
        key: 'purchase_frequency',
        label: 'Purchase Frequency',
        sortable: true,
        render: (row) => (
          <span className="tabular-nums">{row.purchase_frequency}x / qtr</span>
        ),
      },
      {
        key: 'average_order_value',
        label: 'Avg Order Value',
        sortable: true,
        render: (row) => (
          <span className="tabular-nums">
            {formatCurrencyPrecise(row.average_order_value)}
          </span>
        ),
      },
      {
        key: 'preferred_categories',
        label: 'Preferred Categories',
        render: (row) => (
          <span>{(row.preferred_categories || []).join(', ') || '—'}</span>
        ),
      },
      {
        key: 'promo_responsiveness',
        label: 'Promo Responsiveness',
        sortable: true,
      },
    ],
    []
  );

  if (loading) {
    return <Loader message="Loading Customer Insights..." />;
  }

  if (error) {
    return (
      <ErrorMessage
        title="Customer Analytics Unavailable"
        message={error}
        onRetry={loadCustomers}
      />
    );
  }

  if (!customerData) {
    return (
      <EmptyState
        title="No customer analytics data"
        message="No customer segmentation data was returned by the backend."
      />
    );
  }

  const summary = customerData.summary || {};
  const totalCustomers =
    summary.total_customers ??
    segments.reduce((acc, s) => acc + (Number(s.customer_count) || 0), 0);

  return (
    <div>
      <PageHeader
        title="Customer Insights"
        subtitle="Aggregate behavioral segmentation, purchase cadence, and category affinity without exposing PII."
        actions={
          <button type="button" className="btn btn-secondary" onClick={loadCustomers}>
            <RefreshCw size={14} />
            Refresh
          </button>
        }
      />

      <DemoBanner
        isDemo={demoState.isDemo}
        reason={demoState.reason}
        onRetry={loadCustomers}
      />

      <section className="kpi-grid-4" aria-label="Customer Summary KPIs">
        <MetricCard
          label="Total Customers"
          value={formatNumber(totalCustomers)}
          description="Aggregated active profiles"
          icon={Users}
          tone="indigo"
        />
        <MetricCard
          label="Average Order Value"
          value={
            summary.average_order_value
              ? formatCurrencyPrecise(summary.average_order_value)
              : '—'
          }
          description="Blended basket value"
          icon={ShoppingBag}
          tone="blue"
        />
        <MetricCard
          label="Repeat Purchase Rate"
          value={
            summary.repeat_purchase_rate
              ? formatPercent(summary.repeat_purchase_rate)
              : '—'
          }
          description="90-day cohort retention"
          icon={Repeat}
          tone="green"
        />
        <MetricCard
          label="Customer Segments"
          value={formatNumber(summary.active_segments ?? segments.length)}
          description="Behavioral targeting cohorts"
          icon={Layers}
          tone="amber"
        />
      </section>

      <section className="segment-cards-grid" aria-label="Customer Segments">
        {segments.map((seg) => (
          <div key={seg.id || seg.segment_name} className="segment-card">
            <div className="segment-card-header">
              <span className="segment-name">{seg.segment_name}</span>
              <span className="segment-share">{seg.percentage}%</span>
            </div>
            <div className="segment-count">{formatNumber(seg.customer_count)}</div>
            <div className="segment-bar-track">
              <div
                className="segment-bar-fill"
                style={{
                  width: `${Math.min(100, Number(seg.percentage) || 0)}%`,
                  backgroundColor: seg.color || '#4f46e5',
                }}
              />
            </div>
            <div className="segment-meta">
              Freq: <strong>{seg.purchase_frequency}x/qtr</strong> ·{' '}
              {(seg.preferred_categories || []).slice(0, 2).join(', ')}
            </div>
          </div>
        ))}
      </section>

      <section className="customers-charts-grid" aria-label="Customer Charts">
        <SegmentDistributionChart segments={segments} />

        <div className="surface-card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Customer Purchase Behaviour</h2>
              <p className="card-subtitle">
                Monthly order volume across primary targeting cohorts
              </p>
            </div>
          </div>
          <div className="card-body">
            <div className="chart-box">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={customerData.purchase_behaviour || []}
                  margin={{ top: 8, right: 14, left: 0, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis
                    dataKey="month"
                    tick={{ fontSize: 12, fill: '#64748b' }}
                    axisLine={{ stroke: '#e2e8f0' }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fontSize: 12, fill: '#64748b' }}
                    axisLine={false}
                    tickLine={false}
                    width={46}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#ffffff',
                      border: '1px solid #e2e8f0',
                      borderRadius: 10,
                      fontSize: 12.5,
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: 12.5, paddingTop: 8 }} />
                  <Line
                    type="monotone"
                    dataKey="high_value"
                    name="High Value"
                    stroke="#4f46e5"
                    strokeWidth={2.2}
                    dot={{ r: 3 }}
                  />
                  <Line
                    type="monotone"
                    dataKey="regular"
                    name="Regular"
                    stroke="#2563eb"
                    strokeWidth={2.2}
                    dot={{ r: 3 }}
                  />
                  <Line
                    type="monotone"
                    dataKey="discount_seekers"
                    name="Discount Seekers"
                    stroke="#059669"
                    strokeWidth={2.2}
                    dot={{ r: 3 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </section>

      <section style={{ marginBottom: 20 }} aria-label="Preferred Product Categories">
        <div className="surface-card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Preferred Product Categories</h2>
              <p className="card-subtitle">
                Cross-segment category affinity index (0–100)
              </p>
            </div>
          </div>
          <div className="card-body">
            <div className="chart-box-sm">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={customerData.preferred_categories || []}
                  margin={{ top: 8, right: 14, left: 0, bottom: 4 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis
                    dataKey="category"
                    tick={{ fontSize: 12, fill: '#64748b' }}
                    axisLine={{ stroke: '#e2e8f0' }}
                    tickLine={false}
                  />
                  <YAxis
                    domain={[0, 100]}
                    tick={{ fontSize: 12, fill: '#64748b' }}
                    axisLine={false}
                    tickLine={false}
                    width={42}
                  />
                  <Tooltip
                    formatter={(value) => [`${value} / 100`, 'Affinity Score']}
                    contentStyle={{
                      backgroundColor: '#ffffff',
                      border: '1px solid #e2e8f0',
                      borderRadius: 10,
                      fontSize: 12.5,
                    }}
                  />
                  <Bar
                    dataKey="affinity_score"
                    name="Affinity Score"
                    fill="#2563eb"
                    radius={[6, 6, 0, 0]}
                    maxBarSize={48}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </section>

      <section className="surface-card" aria-label="Segment Activity Table">
        <div className="card-header">
          <div>
            <h2 className="card-title">Customer Activity &amp; Segment Metrics</h2>
            <p className="card-subtitle">
              Aggregated engagement and promotion responsiveness by cohort
            </p>
          </div>
        </div>
        <DataTable
          columns={columns}
          data={filteredSegments}
          rowKey="id"
          pageSize={6}
          initialSortKey="customer_count"
          initialSortDir="desc"
          emptyTitle="No matching segments"
          emptyMessage="Clear the navbar search filter to view all customer segments."
        />
      </section>
    </div>
  );
}
