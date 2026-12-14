import React from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';

export default function DemoBanner({ isDemo, reason, onRetry }) {
  if (!isDemo) return null;

  return (
    <div className="demo-banner" role="status">
      <div className="demo-banner-left">
        <span className="demo-pill">
          <AlertTriangle size={12} />
          DEMO DATA
        </span>
        <span>
          Backend API at <code>http://localhost:8000</code> is unreachable
          {reason ? ` (${reason})` : ''}. Displaying development fallback dataset.
        </span>
      </div>
      {onRetry && (
        <button type="button" className="btn btn-secondary btn-sm" onClick={onRetry}>
          <RefreshCw size={13} />
          Retry Live API
        </button>
      )}
    </div>
  );
}
