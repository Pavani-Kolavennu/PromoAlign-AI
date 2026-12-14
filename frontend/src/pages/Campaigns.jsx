import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import {
  Check,
  Clock,
  DollarSign,
  Eye,
  Megaphone,
  RefreshCw,
  Search,
  TrendingUp,
  X,
  XCircle,
} from 'lucide-react';
import {
  approveCampaign,
  getCampaigns,
  rejectCampaign,
} from '../services/api';
import PageHeader from '../components/common/PageHeader';
import DemoBanner from '../components/common/DemoBanner';
import MetricCard from '../components/common/MetricCard';
import StatusBadge from '../components/common/StatusBadge';
import DataTable from '../components/common/DataTable';
import ConfirmModal from '../components/common/ConfirmModal';
import Loader from '../components/common/Loader';
import ErrorMessage from '../components/common/ErrorMessage';
import { useToast } from '../components/common/ToastNotification';
import {
  formatCurrency,
  formatDate,
  formatNumber,
} from '../utils/formatters';

export default function Campaigns() {
  const { globalSearch = '' } = useOutletContext() || {};
  const { addToast } = useToast();

  const [campaigns, setCampaigns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [demoState, setDemoState] = useState({ isDemo: false, reason: null });

  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [segmentFilter, setSegmentFilter] = useState('All');

  const [selectedCampaign, setSelectedCampaign] = useState(null);
  const [confirmState, setConfirmState] = useState({
    isOpen: false,
    action: null,
    item: null,
  });
  const [isSubmitting, setIsSubmitting] = useState(false);

  const loadCampaigns = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getCampaigns();
      const list = Array.isArray(res.data)
        ? res.data
        : res.data?.campaigns || [];
      setCampaigns(list);
      setDemoState({ isDemo: res.isDemo, reason: res.errorReason });
    } catch (err) {
      setError(err.message || 'Failed to load campaign management data.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCampaigns();
  }, [loadCampaigns]);

  const segments = useMemo(() => {
    const unique = Array.from(
      new Set(campaigns.map((c) => c.target_segment).filter(Boolean))
    );
    return ['All', ...unique];
  }, [campaigns]);

  const effectiveSearch = (searchQuery || globalSearch).trim().toLowerCase();

  const filteredCampaigns = useMemo(() => {
    return campaigns.filter((item) => {
      const matchesSearch =
        !effectiveSearch ||
        item.campaign_name?.toLowerCase().includes(effectiveSearch) ||
        item.product_name?.toLowerCase().includes(effectiveSearch) ||
        item.target_segment?.toLowerCase().includes(effectiveSearch);
      const matchesStatus =
        statusFilter === 'All' || item.status === statusFilter;
      const matchesSegment =
        segmentFilter === 'All' || item.target_segment === segmentFilter;

      return matchesSearch && matchesStatus && matchesSegment;
    });
  }, [campaigns, effectiveSearch, statusFilter, segmentFilter]);

  const stats = useMemo(() => {
    const total = campaigns.length;
    const active = campaigns.filter(
      (c) => c.status === 'Active' || c.status === 'Approved'
    ).length;
    const pending = campaigns.filter((c) => c.status === 'Pending').length;
    const expectedRevenue = campaigns
      .filter((c) => c.status !== 'Rejected')
      .reduce((acc, c) => acc + (Number(c.expected_revenue) || 0), 0);

    return { total, active, pending, expectedRevenue };
  }, [campaigns]);

  const openConfirm = (action, item) => {
    setConfirmState({ isOpen: true, action, item });
  };

  const closeConfirm = () => {
    if (!isSubmitting) {
      setConfirmState({ isOpen: false, action: null, item: null });
    }
  };

  const handleConfirmAction = async () => {
    const { action, item } = confirmState;
    if (!item || !action) return;

    setIsSubmitting(true);
    try {
      if (action === 'approve') {
        await approveCampaign(item.id);
      } else {
        await rejectCampaign(item.id);
      }

      const nextStatus = action === 'approve' ? 'Approved' : 'Rejected';
      setCampaigns((prev) =>
        prev.map((cmp) =>
          cmp.id === item.id ? { ...cmp, status: nextStatus } : cmp
        )
      );

      addToast({
        type: 'success',
        title: `Campaign ${nextStatus}`,
        message: `"${item.campaign_name}" is now marked as ${nextStatus}.`,
      });

      setConfirmState({ isOpen: false, action: null, item: null });
      await loadCampaigns();
    } catch (err) {
      addToast({
        type: 'error',
        title: `Failed to ${action} campaign`,
        message: `${err.message || 'Backend API error'}. Campaign status was not changed.`,
      });
      setConfirmState({ isOpen: false, action: null, item: null });
    } finally {
      setIsSubmitting(false);
    }
  };

  const columns = useMemo(
    () => [
      {
        key: 'campaign_name',
        label: 'Campaign Name',
        sortable: true,
        render: (row) => (
          <div>
            <div style={{ fontWeight: 600 }}>{row.campaign_name}</div>
            <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
              {row.product_name}
            </div>
          </div>
        ),
      },
      {
        key: 'target_segment',
        label: 'Target Segment',
        sortable: true,
      },
      {
        key: 'discount_percentage',
        label: 'Discount',
        sortable: true,
        render: (row) => (
          <strong className="tabular-nums">{row.discount_percentage}%</strong>
        ),
      },
      {
        key: 'expected_revenue',
        label: 'Expected Revenue',
        sortable: true,
        render: (row) => (
          <span className="tabular-nums">{formatCurrency(row.expected_revenue)}</span>
        ),
      },
      {
        key: 'expected_profit',
        label: 'Expected Profit',
        sortable: true,
        render: (row) => (
          <span
            className="tabular-nums"
            style={{ color: 'var(--success)', fontWeight: 600 }}
          >
            {formatCurrency(row.expected_profit)}
          </span>
        ),
      },
      {
        key: 'start_date',
        label: 'Start Date',
        sortable: true,
        render: (row) => <span>{formatDate(row.start_date)}</span>,
      },
      {
        key: 'end_date',
        label: 'End Date',
        sortable: true,
        render: (row) => <span>{formatDate(row.end_date)}</span>,
      },
      {
        key: 'status',
        label: 'Status',
        sortable: true,
        render: (row) => <StatusBadge status={row.status} />,
      },
      {
        key: 'actions',
        label: 'Actions',
        render: (row) => {
          const isFinalized =
            row.status === 'Completed' || row.status === 'Active';
          return (
            <div className="action-btn-group">
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setSelectedCampaign(row)}
              >
                <Eye size={13} />
                View
              </button>
              <button
                type="button"
                className="btn btn-ghost-success btn-sm"
                disabled={isFinalized || row.status === 'Approved'}
                onClick={() => openConfirm('approve', row)}
              >
                <Check size={13} />
                Approve
              </button>
              <button
                type="button"
                className="btn btn-ghost-danger btn-sm"
                disabled={isFinalized || row.status === 'Rejected'}
                onClick={() => openConfirm('reject', row)}
              >
                <XCircle size={13} />
                Reject
              </button>
            </div>
          );
        },
      },
    ],
    []
  );

  if (loading) {
    return <Loader message="Loading Campaign Management..." />;
  }

  if (error) {
    return (
      <ErrorMessage
        title="Campaign Management Unavailable"
        message={error}
        onRetry={loadCampaigns}
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Campaign Management"
        subtitle="Review, approve, and track AI-aligned promotional campaigns across customer cohorts."
        actions={
          <button type="button" className="btn btn-secondary" onClick={loadCampaigns}>
            <RefreshCw size={14} />
            Refresh
          </button>
        }
      />

      <DemoBanner
        isDemo={demoState.isDemo}
        reason={demoState.reason}
        onRetry={loadCampaigns}
      />

      <section className="kpi-grid-4" aria-label="Campaign Statistics">
        <MetricCard
          label="Total Campaigns"
          value={formatNumber(stats.total)}
          description="Planned & historical campaigns"
          icon={Megaphone}
          tone="indigo"
        />
        <MetricCard
          label="Active & Approved"
          value={formatNumber(stats.active)}
          description="Scheduled or running live"
          icon={TrendingUp}
          tone="green"
        />
        <MetricCard
          label="Pending Approval"
          value={formatNumber(stats.pending)}
          description="Awaiting planner review"
          icon={Clock}
          tone="amber"
        />
        <MetricCard
          label="Projected Revenue"
          value={formatCurrency(stats.expectedRevenue)}
          description="Excludes rejected campaigns"
          icon={DollarSign}
          tone="blue"
        />
      </section>

      <div className="surface-card">
        <div className="toolbar">
          <div className="toolbar-filters">
            <div className="input-search-wrap">
              <Search size={15} className="input-search-icon" />
              <input
                type="search"
                className="form-input with-icon"
                placeholder="Search campaign, product, or segment..."
                aria-label="Search campaigns"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>

            <select
              className="form-select"
              aria-label="Filter by campaign status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="All">All Statuses</option>
              <option value="Pending">Pending</option>
              <option value="Approved">Approved</option>
              <option value="Active">Active</option>
              <option value="Completed">Completed</option>
              <option value="Rejected">Rejected</option>
            </select>

            <select
              className="form-select"
              aria-label="Filter by target segment"
              value={segmentFilter}
              onChange={(e) => setSegmentFilter(e.target.value)}
            >
              {segments.map((seg) => (
                <option key={seg} value={seg}>
                  {seg === 'All' ? 'All Customer Segments' : seg}
                </option>
              ))}
            </select>
          </div>

          <span style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
            Showing <strong>{filteredCampaigns.length}</strong> of{' '}
            <strong>{campaigns.length}</strong> campaigns
          </span>
        </div>

        <DataTable
          columns={columns}
          data={filteredCampaigns}
          rowKey="id"
          pageSize={8}
          initialSortKey="start_date"
          initialSortDir="desc"
          emptyTitle="No campaigns match your filters"
          emptyMessage="Try clearing your search term, status, or segment filter."
          emptyAction={
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                setSearchQuery('');
                setStatusFilter('All');
                setSegmentFilter('All');
              }}
            >
              Reset Filters
            </button>
          }
        />
      </div>

      {/* Campaign Details Modal */}
      {selectedCampaign && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="campaign-detail-title"
          onClick={() => setSelectedCampaign(null)}
        >
          <div className="modal-card wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <h2 id="campaign-detail-title" className="modal-title">
                  {selectedCampaign.campaign_name}
                </h2>
                <span style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
                  Product: {selectedCampaign.product_name}
                </span>
              </div>
              <button
                type="button"
                className="modal-close-btn"
                onClick={() => setSelectedCampaign(null)}
                aria-label="Close campaign details"
              >
                <X size={18} />
              </button>
            </div>

            <div className="modal-body">
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <StatusBadge status={selectedCampaign.status} />
                <span style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                  Target Segment: <strong>{selectedCampaign.target_segment}</strong>
                </span>
              </div>

              <div className="detail-grid">
                <div className="detail-item">
                  <div className="detail-label">Discount Percentage</div>
                  <div className="detail-value">
                    {selectedCampaign.discount_percentage}%
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Expected Revenue</div>
                  <div className="detail-value">
                    {formatCurrency(selectedCampaign.expected_revenue)}
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Expected Profit</div>
                  <div className="detail-value">
                    {formatCurrency(selectedCampaign.expected_profit)}
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Campaign Window</div>
                  <div className="detail-value" style={{ fontSize: 13 }}>
                    {formatDate(selectedCampaign.start_date)} –{' '}
                    {formatDate(selectedCampaign.end_date)}
                  </div>
                </div>
              </div>
            </div>

            <div className="modal-footer">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setSelectedCampaign(null)}
              >
                Close
              </button>
              <button
                type="button"
                className="btn btn-ghost-danger"
                disabled={
                  selectedCampaign.status === 'Rejected' ||
                  selectedCampaign.status === 'Active' ||
                  selectedCampaign.status === 'Completed'
                }
                onClick={() => {
                  const target = selectedCampaign;
                  setSelectedCampaign(null);
                  openConfirm('reject', target);
                }}
              >
                Reject
              </button>
              <button
                type="button"
                className="btn btn-success"
                disabled={
                  selectedCampaign.status === 'Approved' ||
                  selectedCampaign.status === 'Active' ||
                  selectedCampaign.status === 'Completed'
                }
                onClick={() => {
                  const target = selectedCampaign;
                  setSelectedCampaign(null);
                  openConfirm('approve', target);
                }}
              >
                Approve
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Confirmation Dialog */}
      <ConfirmModal
        isOpen={confirmState.isOpen}
        title={
          confirmState.action === 'approve'
            ? 'Approve Promotional Campaign'
            : 'Reject Promotional Campaign'
        }
        message={
          confirmState.action === 'approve'
            ? `Approve campaign "${confirmState.item?.campaign_name}" (${confirmState.item?.discount_percentage}% discount on ${confirmState.item?.product_name})?`
            : `Reject campaign "${confirmState.item?.campaign_name}"?`
        }
        details={
          confirmState.item && (
            <span>
              Segment: <strong>{confirmState.item.target_segment}</strong> · Expected
              Revenue: <strong>{formatCurrency(confirmState.item.expected_revenue)}</strong>
            </span>
          )
        }
        confirmLabel={
          confirmState.action === 'approve' ? 'Approve Campaign' : 'Reject Campaign'
        }
        variant={confirmState.action === 'approve' ? 'success' : 'danger'}
        isSubmitting={isSubmitting}
        onConfirm={handleConfirmAction}
        onCancel={closeConfirm}
      />
    </div>
  );
}
