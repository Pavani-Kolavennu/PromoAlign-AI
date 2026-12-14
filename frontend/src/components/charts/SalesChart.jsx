import React from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { formatCurrency } from '../../utils/formatters';

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;

  return (
    <div
      style={{
        backgroundColor: '#ffffff',
        border: '1px solid #e2e8f0',
        borderRadius: 10,
        padding: '10px 12px',
        boxShadow: '0 4px 12px rgba(15, 23, 42, 0.08)',
        fontSize: 12.5,
      }}
    >
      <div style={{ fontWeight: 600, color: '#0f172a', marginBottom: 6 }}>
        {label}
      </div>
      {payload.map((entry) => (
        <div
          key={entry.dataKey}
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 14,
            color: '#475569',
            marginBottom: 2,
          }}
        >
          <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span
              style={{
                width: 8,
                height: 8,
                borderRadius: 99,
                backgroundColor: entry.color,
              }}
            />
            {entry.name}
          </span>
          <strong style={{ color: '#0f172a' }}>
            {entry.dataKey === 'orders'
              ? entry.value.toLocaleString()
              : formatCurrency(entry.value)}
          </strong>
        </div>
      ))}
    </div>
  );
}

export default function SalesChart({ data = [] }) {
  return (
    <div className="surface-card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Sales Performance</h2>
          <p className="card-subtitle">
            Monthly total revenue versus promotion-attributed sales
          </p>
        </div>
      </div>
      <div className="card-body">
        <div className="chart-box">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
              <defs>
                <linearGradient id="revenueFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#4f46e5" stopOpacity={0.2} />
                  <stop offset="95%" stopColor="#4f46e5" stopOpacity={0.01} />
                </linearGradient>
                <linearGradient id="promoFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#2563eb" stopOpacity={0.18} />
                  <stop offset="95%" stopColor="#2563eb" stopOpacity={0.01} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis
                dataKey="period"
                tick={{ fontSize: 12, fill: '#64748b' }}
                axisLine={{ stroke: '#e2e8f0' }}
                tickLine={false}
              />
              <YAxis
                tickFormatter={(val) => `$${Math.round(val / 1000)}k`}
                tick={{ fontSize: 12, fill: '#64748b' }}
                axisLine={false}
                tickLine={false}
                width={52}
              />
              <Tooltip content={<CustomTooltip />} />
              <Legend wrapperStyle={{ fontSize: 12.5, paddingTop: 8 }} />
              <Area
                type="monotone"
                dataKey="revenue"
                name="Total Revenue"
                stroke="#4f46e5"
                strokeWidth={2.2}
                fillOpacity={1}
                fill="url(#revenueFill)"
              />
              <Area
                type="monotone"
                dataKey="promo_sales"
                name="Promo Sales"
                stroke="#2563eb"
                strokeWidth={2}
                fillOpacity={1}
                fill="url(#promoFill)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
