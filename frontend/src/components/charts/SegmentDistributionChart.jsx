import React from 'react';
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';
import { formatNumber } from '../../utils/formatters';

const SEGMENT_COLORS = ['#4f46e5', '#2563eb', '#059669', '#d97706', '#64748b'];

export default function SegmentDistributionChart({ segments = [] }) {
  return (
    <div className="surface-card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Customer Distribution</h2>
          <p className="card-subtitle">Share of active customer base by segment</p>
        </div>
      </div>
      <div className="card-body">
        <div className="chart-box-sm">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={segments}
                dataKey="customer_count"
                nameKey="segment_name"
                cx="50%"
                cy="50%"
                innerRadius={56}
                outerRadius={84}
                paddingAngle={3}
              >
                {segments.map((seg, index) => (
                  <Cell
                    key={seg.segment_name}
                    fill={seg.color || SEGMENT_COLORS[index % SEGMENT_COLORS.length]}
                  />
                ))}
              </Pie>
              <Tooltip
                formatter={(value, name) => [
                  `${formatNumber(value)} customers`,
                  name,
                ]}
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
          {segments.map((seg, index) => (
            <div key={seg.segment_name} className="donut-legend-row">
              <span className="donut-legend-label">
                <span
                  className="legend-swatch"
                  style={{
                    backgroundColor:
                      seg.color || SEGMENT_COLORS[index % SEGMENT_COLORS.length],
                  }}
                />
                {seg.segment_name}
              </span>
              <span className="tabular-nums" style={{ fontWeight: 600 }}>
                {formatNumber(seg.customer_count)} ({seg.percentage}%)
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
