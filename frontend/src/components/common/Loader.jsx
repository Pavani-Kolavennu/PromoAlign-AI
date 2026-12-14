import React from 'react';

export default function Loader({ message = 'Loading analytics data...' }) {
  return (
    <div className="state-container" role="status" aria-live="polite">
      <div className="spinner" aria-hidden="true" />
      <p className="state-title">{message}</p>
      <p className="state-message">
        Syncing latest promotion alignment and inventory metrics.
      </p>
    </div>
  );
}
