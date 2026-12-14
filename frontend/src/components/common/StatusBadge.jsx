import React from 'react';

const STATUS_VARIANT_MAP = {
  'in stock': 'success',
  approved: 'success',
  active: 'success',
  low: 'success',
  completed: 'info',
  'low stock': 'warning',
  pending: 'warning',
  medium: 'warning',
  'out of stock': 'danger',
  rejected: 'danger',
  high: 'danger',
};

export default function StatusBadge({ status, variant }) {
  const normalized = String(status || '').trim().toLowerCase();
  const resolvedVariant = variant || STATUS_VARIANT_MAP[normalized] || 'neutral';

  return (
    <span className={`status-badge ${resolvedVariant}`}>
      <span className="status-dot" aria-hidden="true" />
      {status || 'Unknown'}
    </span>
  );
}
