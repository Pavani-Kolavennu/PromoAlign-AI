import React from 'react';
import { Inbox } from 'lucide-react';

export default function EmptyState({
  title = 'No matching records found',
  message = 'Try adjusting your search query or clearing active filters.',
  action,
  icon: Icon = Inbox,
}) {
  return (
    <div className="state-container">
      <div className="state-icon neutral" aria-hidden="true">
        <Icon size={22} />
      </div>
      <p className="state-title">{title}</p>
      <p className="state-message">{message}</p>
      {action && <div>{action}</div>}
    </div>
  );
}
