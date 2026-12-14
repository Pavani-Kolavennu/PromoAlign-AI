import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import {
  Check,
  Eye,
  RefreshCw,
  Search,
  Sparkles,
  X,
  XCircle,
} from 'lucide-react';
import {
  approveCampaign,
  getRecommendations,
  rejectCampaign,
} from '../services/api';
import PageHeader from '../components/common/PageHeader';
import DemoBanner from '../components/common/DemoBanner';
import StatusBadge from '../components/common/StatusBadge';
import DataTable from '../components/common/DataTable';
import ConfirmModal from '../components/common/ConfirmModal';
import Loader from '../components/common/Loader';
import ErrorMessage from '../components/common/ErrorMessage';
import EmptyState from '../components/common/EmptyState';
import { useToast } from '../components/common/ToastNotification';
import { formatCurrency, formatNumber } from '../utils/formatters';

export default function Recommendations() {
  const { globalSearch = '' } = useOutletContext() || {};
  const { addToast } = useToast();

  const [recommendations, setRecommendations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [demoState, setDemoState] = useState({ isDemo: false, reason: null });

  const [searchQuery, setSearchQuery] = useState('');
  const [riskFilter, setRiskFilter] = useState('All');
  const [segmentFilter, setSegmentFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');
  const [viewMode, setViewMode] = useState('cards');

  const [selectedRec, setSelectedRec] = useState(null);
  const [confirmState, setConfirmState] = useState({
    isOpen: false,
    action: null,
    item: null,
  });
  const [isSubmitting, setIsSubmitting] = useState(false);

  const loadRecommendations = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getRecommendations();
      const list = Array.isArray(res.data)
        ? res.data
        : res.data?.recommendations || [];
      setRecommendations(list);
      setDemoState({ isDemo: res.isDemo, reason: res.errorReason });
    } catch (err) {
      setError(err.message || 'Failed to load AI promotion recommendations.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRecommendations();
  }, [loadRecommendations]);

  const segments = useMemo(() => {
    const unique = Array.from(
      new Set(recommendations.map((r) => r.recommended_segment).filter(Boolean))
    );
    return ['All', ...unique];
  }, [recommendations]);

  const effectiveSearch = (searchQuery || globalSearch).trim().toLowerCase();

  const filteredRecommendations = useMemo(() => {
    return recommendations.filter((item) => {
      const matchesSearch =
        !effectiveSearch ||
        item.product_name?.toLowerCase().includes(effectiveSearch) ||
        item.product_category?.toLowerCase().includes(effectiveSearch) ||
        item.recommended_segment?.toLowerCase().includes(effectiveSearch);
      const matchesRisk =
        riskFilter === 'All' || item.risk_level === riskFilter;
      const matchesSegment =
        segmentFilter === 'All' || item.recommended_segment === segmentFilter;
      const matchesStatus =
        statusFilter === 'All' || item.status === statusFilter;

      return matchesSearch && matchesRisk && matchesSegment && matchesStatus;
    });
  }, [
    recommendations,
    effectiveSearch,
    riskFilter,
    segmentFilter,
    statusFilter,
  ]);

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

    const targetId = item.campaign_id ?? item.id;
    setIsSubmitting(true);

    try {
      if (action === 'approve') {
        await approveCampaign(targetId);
      } else {
        await rejectCampaign(targetId);
      }

      const nextStatus = action === 'approve' ? 'Approved' : 'Rejected';
      setRecommendations((prev) =>
        prev.map((rec) =>
          rec.id === item.id ? { ...rec, status: nextStatus } : rec
        )
      );

      addToast({
        type: 'success',
        title: `Recommendation ${nextStatus}`,
        message: `${item.product_name} (${item.suggested_discount}% off) has been ${nextStatus.toLowerCase()}.`,
      });

      setConfirmState({ isOpen: false, action: null, item: null });
      await loadRecommendations();
    } catch (err) {
      addToast({
        type: 'error',
        title: `Failed to ${action} recommendation`,
        message: `${err.message || 'Backend API error'}. No changes were saved.`,
      });
      setConfirmState({ isOpen: false, action: null, item: null });
    } finally {
      setIsSubmitting(false);
    }
  };

  const columns = useMemo(
    () => [
      {
        key: 'product_name',
        label: 'Product',
        sortable: true,
        render: (row) => (
          <div>
            <div style={{ fontWeight: 600 }}>{row.product_name}</div>
            <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
              {row.product_category}
            </div>
          </div>
        ),
      },
      {
        key: 'recommended_segment',
        label: 'Target Segment',
        sortable: true,
      },
      {
        key: 'suggested_discount',
        label: 'Discount',
        sortable: true,
        render: (row) => (
          <strong className="tabular-nums">{row.suggested_discount}%</strong>
        ),
      },
      {
        key: 'estimated_revenue',
        label: 'Est. Revenue',
        sortable: true,
        render: (row) => (
          <span className="tabular-nums">
            {formatCurrency(row.estimated_revenue)}
          </span>
        ),
      },
      {
        key: 'estimated_profit',
        label: 'Est. Profit',
        sortable: true,
        render: (row) => (
          <span className="tabular-nums" style={{ color: 'var(--success)', fontWeight: 600 }}>
            {formatCurrency(row.estimated_profit)}
          </span>
        ),
      },
      {
        key: 'risk_level',
        label: 'Risk',
        sortable: true,
        render: (row) => <StatusBadge status={row.risk_level} />,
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
        render: (row) => (
          <div className="action-btn-group">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setSelectedRec(row)}
            >
              <Eye size={13} />
              View
            </button>
            <button
              type="button"
              className="btn btn-ghost-success btn-sm"
              disabled={row.status === 'Approved'}
              onClick={() => openConfirm('approve', row)}
            >
              <Check size={13} />
              Approve
            </button>
            <button
              type="button"
              className="btn btn-ghost-danger btn-sm"
              disabled={row.status === 'Rejected'}
              onClick={() => openConfirm('reject', row)}
            >
              <XCircle size={13} />
              Reject
            </button>
          </div>
        ),
      },
    ],
    []
  );

  if (loading) {
    return <Loader message="Loading AI Promotion Recommendations..." />;
  }

  if (error) {
    return (
      <ErrorMessage
        title="Recommendations Unavailable"
        message={error}
        onRetry={loadRecommendations}
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="AI Promotion Recommendations"
        subtitle="Inventory-aligned discount proposals matched to customer elasticity and margin guardrails."
        actions={
          <>
            <div className="view-toggle-group" role="group" aria-label="View mode">
              <button
                type="button"
                className={`view-toggle-btn ${viewMode === 'cards' ? 'active' : ''}`}
                onClick={() => setViewMode('cards')}
              >
                Cards
              </button>
              <button
                type="button"
                className={`view-toggle-btn ${viewMode === 'table' ? 'active' : ''}`}
                onClick={() => setViewMode('table')}
              >
                Table
              </button>
            </div>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={loadRecommendations}
            >
              <RefreshCw size={14} />
              Refresh
            </button>
          </>
        }
      />

      <DemoBanner
        isDemo={demoState.isDemo}
        reason={demoState.reason}
        onRetry={loadRecommendations}
      />

      <div className="surface-card">
        <div className="toolbar">
          <div className="toolbar-filters">
            <div className="input-search-wrap">
              <Search size={15} className="input-search-icon" />
              <input
                type="search"
                className="form-input with-icon"
                placeholder="Search products or segments..."
                aria-label="Search recommendations"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>

            <select
              className="form-select"
              aria-label="Filter by risk level"
              value={riskFilter}
              onChange={(e) => setRiskFilter(e.target.value)}
            >
              <option value="All">All Risk Levels</option>
              <option value="Low">Low Risk</option>
              <option value="Medium">Medium Risk</option>
              <option value="High">High Risk</option>
            </select>

            <select
              className="form-select"
              aria-label="Filter by customer segment"
              value={segmentFilter}
              onChange={(e) => setSegmentFilter(e.target.value)}
            >
              {segments.map((seg) => (
                <option key={seg} value={seg}>
                  {seg === 'All' ? 'All Customer Segments' : seg}
                </option>
              ))}
            </select>

            <select
              className="form-select"
              aria-label="Filter by approval status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="All">All Statuses</option>
              <option value="Pending">Pending</option>
              <option value="Approved">Approved</option>
              <option value="Rejected">Rejected</option>
            </select>
          </div>

          <span style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
            <strong>{filteredRecommendations.length}</strong> recommendations
          </span>
        </div>

        {viewMode === 'table' ? (
          <DataTable
            columns={columns}
            data={filteredRecommendations}
            rowKey="id"
            pageSize={8}
            initialSortKey="estimated_revenue"
            initialSortDir="desc"
            emptyTitle="No matching recommendations"
            emptyMessage="Try clearing your search or risk/segment filters."
            emptyAction={
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  setSearchQuery('');
                  setRiskFilter('All');
                  setSegmentFilter('All');
                  setStatusFilter('All');
                }}
              >
                Reset Filters
              </button>
            }
          />
        ) : filteredRecommendations.length === 0 ? (
          <div style={{ padding: 20 }}>
            <EmptyState
              title="No matching recommendations"
              message="Try adjusting your search query, risk level, or segment filter."
              action={
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => {
                    setSearchQuery('');
                    setRiskFilter('All');
                    setSegmentFilter('All');
                    setStatusFilter('All');
                  }}
                >
                  Reset Filters
                </button>
              }
            />
          </div>
        ) : (
          <div className="recommendations-cards-grid">
            {filteredRecommendations.map((rec) => (
              <article key={rec.id} className="rec-card">
                <div className="rec-card-header">
                  <div>
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 6,
                        fontSize: 12,
                        color: 'var(--accent-primary)',
                        fontWeight: 600,
                        marginBottom: 4,
                      }}
                    >
                      <Sparkles size={13} />
                      {rec.product_category} · {rec.recommended_segment}
                    </div>
                    <h3 style={{ fontSize: 15.5, fontWeight: 600, color: 'var(--text-primary)' }}>
                      {rec.product_name}
                    </h3>
                  </div>

                  <div className="rec-card-badges">
                    <StatusBadge status={`${rec.risk_level} Risk`} variant={
                      rec.risk_level === 'Low'
                        ? 'success'
                        : rec.risk_level === 'Medium'
                        ? 'warning'
                        : 'danger'
                    } />
                    <StatusBadge status={rec.status} />
                  </div>
                </div>

                <div className="rec-metrics-strip">
                  <div>
                    <div className="rec-metric-label">Suggested Discount</div>
                    <div className="rec-metric-val" style={{ color: 'var(--accent-primary)' }}>
                      {rec.suggested_discount}% OFF
                    </div>
                  </div>
                  <div>
                    <div className="rec-metric-label">Estimated Revenue</div>
                    <div className="rec-metric-val">
                      {formatCurrency(rec.estimated_revenue)}
                    </div>
                  </div>
                  <div>
                    <div className="rec-metric-label">Estimated Profit</div>
                    <div className="rec-metric-val" style={{ color: 'var(--success)' }}>
                      {formatCurrency(rec.estimated_profit)}
                    </div>
                  </div>
                </div>

                <p className="rec-reason">{rec.reason}</p>

                <div className="rec-card-actions">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => setSelectedRec(rec)}
                  >
                    <Eye size={13} />
                    Details
                  </button>

                  <div className="action-btn-group">
                    <button
                      type="button"
                      className="btn btn-ghost-danger btn-sm"
                      disabled={rec.status === 'Rejected'}
                      onClick={() => openConfirm('reject', rec)}
                    >
                      <XCircle size={13} />
                      Reject
                    </button>
                    <button
                      type="button"
                      className="btn btn-success btn-sm"
                      disabled={rec.status === 'Approved'}
                      onClick={() => openConfirm('approve', rec)}
                    >
                      <Check size={13} />
                      Approve
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>

      {/* Recommendation Details Modal */}
      {selectedRec && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="rec-detail-title"
          onClick={() => setSelectedRec(null)}
        >
          <div className="modal-card wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <h2 id="rec-detail-title" className="modal-title">
                  {selectedRec.product_name}
                </h2>
                <span style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
                  {selectedRec.product_category} · Target: {selectedRec.recommended_segment}
                </span>
              </div>
              <button
                type="button"
                className="modal-close-btn"
                onClick={() => setSelectedRec(null)}
                aria-label="Close recommendation details"
              >
                <X size={18} />
              </button>
            </div>

            <div className="modal-body">
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <StatusBadge status={selectedRec.status} />
                <StatusBadge
                  status={`${selectedRec.risk_level} Risk`}
                  variant={
                    selectedRec.risk_level === 'Low'
                      ? 'success'
                      : selectedRec.risk_level === 'Medium'
                      ? 'warning'
                      : 'danger'
                  }
                />
              </div>

              <div className="detail-grid">
                <div className="detail-item">
                  <div className="detail-label">Suggested Discount</div>
                  <div className="detail-value">{selectedRec.suggested_discount}%</div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Estimated Revenue</div>
                  <div className="detail-value">
                    {formatCurrency(selectedRec.estimated_revenue)}
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Estimated Profit</div>
                  <div className="detail-value">
                    {formatCurrency(selectedRec.estimated_profit)}
                  </div>
                </div>
                <div className="detail-item">
                  <div className="detail-label">Available Stock</div>
                  <div className="detail-value">
                    {selectedRec.available_stock !== undefined
                      ? `${formatNumber(selectedRec.available_stock)} units`
                      : '—'}
                  </div>
                </div>
              </div>

              <div>
                <div className="detail-label" style={{ marginBottom: 4 }}>
                  AI Alignment Rationale
                </div>
                <p style={{ fontSize: 13.5, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                  {selectedRec.reason}
                </p>
              </div>
            </div>

            <div className="modal-footer">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setSelectedRec(null)}
              >
                Close
              </button>
              <button
                type="button"
                className="btn btn-ghost-danger"
                disabled={selectedRec.status === 'Rejected'}
                onClick={() => {
                  const target = selectedRec;
                  setSelectedRec(null);
                  openConfirm('reject', target);
                }}
              >
                Reject
              </button>
              <button
                type="button"
                className="btn btn-success"
                disabled={selectedRec.status === 'Approved'}
                onClick={() => {
                  const target = selectedRec;
                  setSelectedRec(null);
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
            ? 'Approve AI Promotion Recommendation'
            : 'Reject AI Promotion Recommendation'
        }
        message={
          confirmState.action === 'approve'
            ? `Approve a ${confirmState.item?.suggested_discount}% promotion for "${confirmState.item?.product_name}" targeting ${confirmState.item?.recommended_segment}?`
            : `Reject the AI recommendation for "${confirmState.item?.product_name}"?`
        }
        details={
          confirmState.item && (
            <span>
              Expected Revenue: <strong>{formatCurrency(confirmState.item.estimated_revenue)}</strong>{' '}
              · Expected Profit:{' '}
              <strong>{formatCurrency(confirmState.item.estimated_profit)}</strong>
            </span>
          )
        }
        confirmLabel={
          confirmState.action === 'approve' ? 'Confirm Approval' : 'Confirm Rejection'
        }
        variant={confirmState.action === 'approve' ? 'success' : 'danger'}
        isSubmitting={isSubmitting}
        onConfirm={handleConfirmAction}
        onCancel={closeConfirm}
      />
    </div>
  );
}
