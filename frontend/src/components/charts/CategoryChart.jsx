import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { formatCurrency } from '../../utils/formatters';

export default function CategoryChart({ data = [] }) {
  return (
    <div className="surface-card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Category Performance</h2>
          <p className="card-subtitle">Revenue contribution by product category</p>
        </div>
      </div>
      <div className="card-body">
        <div className="chart-box-sm">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={data}
              margin={{ top: 8, right: 12, left: 4, bottom: 10 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis
                dataKey="category"
                tick={{ fontSize: 11.5, fill: '#64748b' }}
                axisLine={{ stroke: '#e2e8f0' }}
                tickLine={false}
                interval={0}
                angle={-15}
                textAnchor="end"
                height={48}
              />
              <YAxis
                tickFormatter={(val) => `$${Math.round(val / 1000)}k`}
                tick={{ fontSize: 11.5, fill: '#64748b' }}
                axisLine={false}
                tickLine={false}
                width={50}
              />
              <Tooltip
                formatter={(value) => [formatCurrency(value), 'Revenue']}
                contentStyle={{
                  backgroundColor: '#ffffff',
                  border: '1px solid #e2e8f0',
                  borderRadius: 10,
                  fontSize: 12.5,
                }}
              />
              <Bar
                dataKey="revenue"
                name="Revenue"
                fill="#4f46e5"
                radius={[6, 6, 0, 0]}
                maxBarSize={42}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
