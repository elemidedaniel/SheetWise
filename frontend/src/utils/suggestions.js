// Build suggested questions and no-AI quick analyses from a sheet's schema.

const MONEY = [/revenue/i, /sales/i, /turnover/i, /income/i, /amount/i, /total/i, /value/i, /price/i]

export function pickMetric(schema) {
  const nums = (schema?.columns || []).filter((c) => c.dtype === 'number' && !c.spec?.identifier)
  for (const re of MONEY) {
    const hit = nums.find((c) => re.test(c.name) && !/profit|margin/i.test(c.name))
    if (hit) return hit.name
  }
  return nums[0]?.name || null
}

export function pickDimension(schema) {
  const cats = (schema?.columns || [])
    .filter((c) => c.dtype === 'category' && c.unique >= 2 && c.unique <= 40)
    .sort((a, b) => a.unique - b.unique)
  return cats.find((c) => !/name|customer|email/i.test(c.name))?.name || cats[0]?.name || null
}

export function pickDate(schema) {
  return (schema?.columns || []).find((c) => c.dtype === 'date')?.name || null
}

export function suggestedQuestions(schema) {
  const metric = pickMetric(schema)
  const dim = pickDimension(schema)
  const date = pickDate(schema)
  const out = []
  if (metric) out.push(`What is the total ${metric}?`)
  if (metric && dim) out.push(`Which ${dim} has the highest ${metric}?`)
  if (metric && date) out.push(`Show ${metric} by month`)
  if (metric && date) out.push(`Compare ${metric} this month with last month`)
  if (metric && dim && date) out.push(`Which ${dim} values had declining ${metric}?`)
  out.push('Are there missing values or unusual records?')
  return out.slice(0, 6)
}

export function quickAnalyses(schema) {
  const metric = pickMetric(schema)
  const dim = pickDimension(schema)
  const date = pickDate(schema)
  const list = [{ label: 'Dataset overview', operation: { operation: 'overview' } }]
  if (metric) list.push({ label: `Total ${metric}`, operation: { operation: 'summary_stat', metric, aggregation: 'sum' } })
  if (metric && dim)
    list.push({ label: `${metric} by ${dim}`, operation: { operation: 'group_aggregate', group_by: [dim], metric, aggregation: 'sum' } })
  if (metric && date)
    list.push({
      label: `${metric} by month`,
      operation: { operation: 'time_series', date_column: date, granularity: 'month', metric, aggregation: 'sum' },
    })
  if (metric && date)
    list.push({
      label: 'Latest month vs previous',
      operation: { operation: 'compare_periods', date_column: date, granularity: 'month', metric, aggregation: 'sum' },
    })
  list.push({ label: 'Data quality summary', operation: { operation: 'data_quality' } })
  return list
}
