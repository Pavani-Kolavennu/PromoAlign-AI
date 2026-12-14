import React from 'react';
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';

const STATUS_COLORS = {
  'In Stock': '#059669',
  'Excess Stock': '#4f46e5',
  'Low Stock': '#d97706',
  'Out of Stock': '#dc2626',
};

export default function InventoryChart({ data = [] }) {
  const total = data.reduce((sum, item) => sum + (Number(item.count) || 0), 0);

  return (
    <div className="surface-card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Inventory Status</h2>
          <p className="card-subtitle">
            Stock health distribution across {total} SKUs
          </p>
        </div>
      </div>
      <div className="card-body">
        <div className="chart-box-sm">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={data}
                dataKey="count"
                nameKey="status"
                cx="50%"
                cy="50%"
                innerRadius={58}
                outerRadius={86}
                paddingAngle={3}
              >
                {data.map((entry) => (
                  <Cell
                    key={entry.status}
                    fill={entry.color || STATUS_COLORS[entry.status] || '#64748b'}
                  />
                ))}
              </Pie>
              <Tooltip
                formatter={(value, name) => [`${value} SKUs`, name]}
                contentStyle={{
                  backgroundColor: '#ffffff',
                  border: '1px solid #e2e8f0',
                  borderRadius: 10,
                  fontSize: 12.5,
                }}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <div className="donut-legend">
          {data.map((item) => {
            const pct = total ? ((item.count / total) * 100).toFixed(1) : '0.0';
            const color = item.color || STATUS_COLORS[item.status] || '#64748b';
            return (
              <div key={item.status} className="donut-legend-row">
                <span className="donut-legend-label">
                  <span
                    className="legend-swatch"
                    style={{ backgroundColor: color }}
                  />
                  {item.status}
                </span>
                <span className="tabular-nums" style={{ fontWeight: 600 }}>
                  {item.count} ({pct}%)
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
