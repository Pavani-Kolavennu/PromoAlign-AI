import React from 'react';
import { AlertCircle, RefreshCw } from 'lucide-react';

export default function ErrorMessage({
  title = 'Unable to load data',
  message = 'An error occurred while communicating with the backend service.',
  onRetry,
}) {
  return (
    <div className="state-container" role="alert">
      <div className="state-icon danger" aria-hidden="true">
        <AlertCircle size={22} />
      </div>
      <p className="state-title">{title}</p>
      <p className="state-message">{message}</p>
      {onRetry && (
        <button type="button" className="btn btn-primary" onClick={onRetry}>
          <RefreshCw size={15} />
          Retry Request
        </button>
      )}
    </div>
  );
}
