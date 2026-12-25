// Real output from SheetWise run on sample_data/retail_sales.csv (1,599 rows).
// Shown on the landing page as a product preview.

export const previewAnalysis = {
  id: 0,
  question: 'Which region performed best?',
  created_at: '2025-07-01T09:12:00Z',
  execution_status: 'completed',
  explanation_source: 'ai',
  structured_operation: { operation: 'group_aggregate', group_by: ['region'], metric: 'sales_amount', aggregation: 'sum', sort: 'desc', limit: 10 },
  ai_explanation: {
    answer: 'North performed best with total sales of 278,955.81, which is 33.03% of all sales. East follows with 252,361.14.',
    findings: ['North: 278,955.81 (33.03%)', 'East: 252,361.14 (29.88%)', 'West appears twice because 5 rows have a trailing space ("West ").'],
    limitations: ['"West" and "West " are counted separately. Merge them in the quality report for a combined total.'],
  },
  computed_result: {
    summary: {
      'Highest group': 'North',
      'Total sales_amount (North)': 278955.81,
      'Share of total for North (%)': 33.03,
      'Total across all groups': 844554.09,
    },
    chart: {
      type: 'bar',
      x_key: 'region',
      y_keys: ['total sales_amount'],
      data: [
        { region: 'North', 'total sales_amount': 278955.81 },
        { region: 'East', 'total sales_amount': 252361.14 },
        { region: 'South', 'total sales_amount': 169162.54 },
        { region: 'West', 'total sales_amount': 142745.14 },
        { region: 'West ', 'total sales_amount': 1329.46 },
      ],
    },
    table: {
      columns: ['region', 'total sales_amount', 'share of total (%)'],
      rows: [
        ['North', 278955.81, 33.03],
        ['East', 252361.14, 29.88],
        ['South', 169162.54, 20.03],
        ['West', 142745.14, 16.9],
        ['West ', 1329.46, 0.16],
      ],
      total_rows: 5,
      truncated: false,
    },
    calculation: ['Started with 1,599 rows.', "Grouped by 'region' (5 groups) and calculated the total of 'sales_amount'.", 'Sorted highest first.'],
  },
}

export const previewMonthly = {
  type: 'area',
  x_key: 'period',
  y_keys: ['total sales_amount'],
  data: [
    ['2024-01', 45253.3], ['2024-02', 36078.59], ['2024-03', 31340.75], ['2024-04', 33559.27], ['2024-05', 41034.13], ['2024-06', 59547.69],
    ['2024-07', 44788.74], ['2024-08', 48177.71], ['2024-09', 45533.74], ['2024-10', 41563.52], ['2024-11', 36428.35], ['2024-12', 44853.31],
    ['2025-01', 42060.99], ['2025-02', 51037.39], ['2025-03', 57795.81], ['2025-04', 49183.06], ['2025-05', 72985.84], ['2025-06', 63331.9],
  ].map(([period, v]) => ({ period, 'total sales_amount': v })),
}
