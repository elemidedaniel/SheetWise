export const CHART_COLORS = ['#4F46E5', '#0EA5E9', '#F59E0B', '#10B981', '#EC4899', '#8B5CF6', '#64748B', '#EF4444']

export const DTYPE_LABELS = {
  number: 'Number',
  date: 'Date',
  category: 'Category',
  text: 'Text',
  boolean: 'Yes/No',
  empty: 'Empty',
}

export const SEVERITY_STYLES = {
  high: { label: 'High', badge: 'red', dot: 'bg-red-500' },
  medium: { label: 'Medium', badge: 'amber', dot: 'bg-amber-500' },
  low: { label: 'Low', badge: 'zinc', dot: 'bg-zinc-400' },
  info: { label: 'Info', badge: 'blue', dot: 'bg-sky-500' },
}

export const STATUS_STYLES = {
  completed: { label: 'Answered', badge: 'green' },
  clarification: { label: 'Needs clarification', badge: 'amber' },
  unanswerable: { label: "Can't answer", badge: 'zinc' },
  failed: { label: 'Failed', badge: 'red' },
}

export const OPERATION_LABELS = {
  row_count: 'Row count',
  summary_stat: 'Single figure',
  group_aggregate: 'Grouped totals',
  top_n: 'Top / bottom',
  filter_rows: 'Matching records',
  time_series: 'Over time',
  compare_periods: 'Period comparison',
  trend_by_group: 'Trend by group',
  distribution: 'Distribution',
  correlation: 'Correlation',
  ratio: 'Ratio',
  data_quality: 'Data quality',
  overview: 'Overview',
}

export const AGGREGATIONS = [
  { value: 'sum', label: 'Sum' },
  { value: 'mean', label: 'Average' },
  { value: 'median', label: 'Median' },
  { value: 'min', label: 'Minimum' },
  { value: 'max', label: 'Maximum' },
  { value: 'count', label: 'Count rows' },
  { value: 'nunique', label: 'Count distinct' },
]

export const CHART_TYPES = [
  { value: 'bar', label: 'Bar' },
  { value: 'line', label: 'Line' },
  { value: 'area', label: 'Area' },
  { value: 'pie', label: 'Pie' },
  { value: 'scatter', label: 'Scatter' },
]

export const GRANULARITIES = [
  { value: 'day', label: 'Day' },
  { value: 'week', label: 'Week' },
  { value: 'month', label: 'Month' },
  { value: 'quarter', label: 'Quarter' },
  { value: 'year', label: 'Year' },
]

export const ACTIVE_DATASET_KEY = 'sheetwise.activeDataset'
