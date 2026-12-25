import { forwardRef } from 'react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { CHART_COLORS } from '../../constants'
import { formatCompact, formatNumber } from '../../utils/format'

const axisProps = { tick: { fontSize: 11, fill: '#71717A' }, tickLine: false, axisLine: { stroke: '#E4E4E7' } }

function TooltipBox({ active, payload, label, xLabel }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-md border border-line bg-white px-3 py-2 text-xs shadow-pop">
      {label !== undefined && (
        <p className="mb-1 font-medium text-ink">
          {xLabel ? `${xLabel}: ` : ''}
          {String(label)}
        </p>
      )}
      {payload.map((p) => (
        <p key={p.dataKey ?? p.name} className="flex items-center gap-2 text-ink-soft">
          <span className="h-2 w-2 rounded-full" style={{ background: p.color || p.payload?.fill }} />
          <span>{p.name}:</span>
          <span className="num font-medium text-ink">{formatNumber(p.value)}</span>
        </p>
      ))}
    </div>
  )
}

function truncate(v, n = 14) {
  const s = String(v ?? '')
  return s.length > n ? `${s.slice(0, n - 1)}…` : s
}

export const ChartRenderer = forwardRef(function ChartRenderer({ chart, height = 320, typeOverride }, ref) {
  if (!chart || !chart.data?.length) return null
  const type = typeOverride || chart.type
  const { data, x_key: xKey, y_keys: yKeys = [] } = chart
  const many = data.length > 8
  const legend = yKeys.length > 1
  const common = { data, margin: { top: 8, right: 16, left: 4, bottom: many ? 40 : 8 } }
  const xAxis = (
    <XAxis
      dataKey={xKey}
      {...axisProps}
      interval={many ? 'preserveStartEnd' : 0}
      angle={many && type === 'bar' ? -35 : 0}
      textAnchor={many && type === 'bar' ? 'end' : 'middle'}
      height={many && type === 'bar' ? 60 : 30}
      tickFormatter={(v) => truncate(v)}
    />
  )
  const yAxis = <YAxis {...axisProps} width={56} tickFormatter={formatCompact} />
  const grid = <CartesianGrid stroke="#F0F0F2" vertical={false} />
  const tooltip = <Tooltip content={<TooltipBox />} cursor={{ fill: 'rgba(79,70,229,0.06)' }} />
  const legendEl = legend ? <Legend wrapperStyle={{ fontSize: 12 }} iconType="circle" iconSize={8} /> : null

  let body
  if (type === 'pie') {
    const yk = yKeys[0]
    body = (
      <PieChart>
        <Pie data={data} dataKey={yk} nameKey={xKey} innerRadius="45%" outerRadius="75%" paddingAngle={1} stroke="#fff" isAnimationActive={false}
          label={({ name, percent }) => (percent > 0.04 ? `${truncate(name, 12)} ${(percent * 100).toFixed(0)}%` : '')} labelLine={false} fontSize={11}>
          {data.map((_, i) => (
            <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
          ))}
        </Pie>
        <Tooltip content={<TooltipBox />} />
        <Legend wrapperStyle={{ fontSize: 12 }} iconType="circle" iconSize={8} />
      </PieChart>
    )
  } else if (type === 'scatter') {
    const yk = yKeys[0]
    body = (
      <ScatterChart margin={{ top: 8, right: 16, left: 4, bottom: 24 }}>
        {grid}
        <XAxis type="number" dataKey={xKey} name={xKey} {...axisProps} tickFormatter={formatCompact}
          label={{ value: xKey, position: 'insideBottom', offset: -12, fontSize: 11, fill: '#71717A' }} />
        <YAxis type="number" dataKey={yk} name={yk} {...axisProps} width={56} tickFormatter={formatCompact} />
        <Tooltip content={<TooltipBox />} cursor={{ strokeDasharray: '3 3' }} />
        <Scatter data={data} fill={CHART_COLORS[0]} fillOpacity={0.55} isAnimationActive={false} />
      </ScatterChart>
    )
  } else if (type === 'line') {
    body = (
      <LineChart {...common}>
        {grid}{xAxis}{yAxis}{tooltip}{legendEl}
        {yKeys.map((k, i) => (
          <Line key={k} type="monotone" dataKey={k} stroke={CHART_COLORS[i % CHART_COLORS.length]} strokeWidth={2} dot={data.length <= 24} isAnimationActive={false} connectNulls />
        ))}
      </LineChart>
    )
  } else if (type === 'area') {
    body = (
      <AreaChart {...common}>
        {grid}{xAxis}{yAxis}{tooltip}{legendEl}
        {yKeys.map((k, i) => (
          <Area key={k} type="monotone" dataKey={k} stroke={CHART_COLORS[i % CHART_COLORS.length]} fill={CHART_COLORS[i % CHART_COLORS.length]} fillOpacity={0.12} strokeWidth={2} isAnimationActive={false} connectNulls />
        ))}
      </AreaChart>
    )
  } else {
    body = (
      <BarChart {...common}>
        {grid}{xAxis}{yAxis}{tooltip}{legendEl}
        {yKeys.map((k, i) => (
          <Bar key={k} dataKey={k} fill={CHART_COLORS[i % CHART_COLORS.length]} radius={[3, 3, 0, 0]} maxBarSize={48} isAnimationActive={false} />
        ))}
      </BarChart>
    )
  }

  return (
    <div ref={ref} className="w-full" style={{ height }} data-testid="chart">
      <ResponsiveContainer width="100%" height="100%">
        {body}
      </ResponsiveContainer>
    </div>
  )
})
