import React from 'react';
import { TrendingDown, TrendingUp } from 'lucide-react';

export default function MetricCard({
  label,
  value,
  change,
  description,
  icon: Icon,
  tone = 'indigo',
}) {
  const hasChange = change !== undefined && change !== null && change !== '';
  const numericChange = hasChange ? Number(String(change).replace('%', '')) : 0;
  const changeClass =
    !hasChange || Number.isNaN(numericChange) || numericChange === 0
      ? 'neutral'
      : numericChange > 0
      ? 'positive'
      : 'negative';

  const formattedChange =
    hasChange && !String(change).includes('%')
      ? `${numericChange > 0 ? '+' : ''}${numericChange}%`
      : change;

  return (
    <div className="metric-card">
      <div className="metric-card-top">
        <span className="metric-label">{label}</span>
        {Icon && (
          <div className={`metric-icon ${tone}`} aria-hidden="true">
            <Icon size={18} />
          </div>
        )}
      </div>

      <div className="metric-value-row">
        <span className="metric-value">{value}</span>
        {hasChange && (
          <span className={`metric-change ${changeClass}`}>
            {numericChange > 0 && <TrendingUp size={12} />}
            {numericChange < 0 && <TrendingDown size={12} />}
            {formattedChange}
          </span>
        )}
      </div>

      {description && <span className="metric-description">{description}</span>}
    </div>
  );
}
