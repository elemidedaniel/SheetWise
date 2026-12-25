import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import AnalysisPage from '../pages/AnalysisPage'
import { mockFetch, renderApp, USER } from './helpers'

const dataset = {
  id: 3, name: 'sales', original_filename: 'sales.csv', file_type: 'csv', file_size: 100, row_count: 7, column_count: 2,
  processing_status: 'ready', active_sheet_id: 1, created_at: '2025-01-01T00:00:00Z', sheets: [{ id: 1, sheet_name: 'Sheet1', sheet_index: 0, row_count: 7, column_count: 2 }],
  active_sheet: { id: 1, sheet_name: 'Sheet1', sheet_index: 0, row_count: 7, column_count: 2, quality_report: {},
    schema_metadata: { columns: [{ name: 'region', dtype: 'category', unique: 3 }, { name: 'sales', dtype: 'number', unique: 6 }] } },
}

const answered = {
  id: 11, dataset_id: 3, dataset_name: 'sales', sheet_name: 'Sheet1', conversation_id: 21, question: 'Which region sold most?',
  structured_operation: { operation: 'group_aggregate' }, computed_result: { summary: { 'Highest group': 'North' }, calculation: ['Grouped.'] },
  ai_explanation: { answer: 'North sold the most.' }, explanation_source: 'ai', execution_status: 'completed', error_message: null,
  model: 'm', prompt_tokens: 1, completion_tokens: 1, estimated_cost_usd: 0, latency_ms: 5, created_at: '2025-07-01T00:00:00Z',
}

function routes(extra = {}) {
  return {
    'GET /api/auth/me': USER,
    'GET /api/datasets': { items: [dataset], total: 1 },
    'GET /api/datasets/:id': dataset,
    'GET /api/analysis/status': { ai_enabled: true, model: 'm' },
    'GET /api/conversations': [],
    ...extra,
  }
}

describe('AnalysisPage', () => {
  it('asks a question and shows the verified answer', async () => {
    const fetch = mockFetch(routes({
      'POST /api/analysis/ask': answered,
      'GET /api/conversations/:id': { id: 21, dataset_id: 3, title: 'q', created_at: answered.created_at, updated_at: answered.created_at, analyses: [answered] },
      'GET /api/analyses/:id': answered,
    }))
    renderApp(<AnalysisPage />, { route: '/analysis?dataset=3', path: '/analysis', authed: true })
    const box = await screen.findByLabelText('Question')
    await userEvent.type(box, 'Which region sold most?{Enter}')
    expect((await screen.findAllByText('North sold the most.')).length).toBeGreaterThan(0)
    const ask = fetch.calls.find((c) => c.url.endsWith('/api/analysis/ask'))
    expect(ask.body).toEqual({ dataset_id: 3, question: 'Which region sold most?' })
    expect(box).toHaveValue('')
  })

  it('keeps the question when the AI service fails', async () => {
    mockFetch(routes({
      'POST /api/analysis/ask': { status: 503, body: { error: { code: 'ai_unavailable', message: "The AI service didn't respond in time. Your question was kept, so you can try again." } } },
    }))
    renderApp(<AnalysisPage />, { route: '/analysis?dataset=3', path: '/analysis', authed: true })
    const box = await screen.findByLabelText('Question')
    await userEvent.type(box, 'Total sales?{Enter}')
    expect(await screen.findByText(/didn't respond in time/)).toBeInTheDocument()
    expect(box).toHaveValue('Total sales?')
    expect(screen.getByRole('button', { name: 'Retry' })).toBeEnabled()
  })

  it('disables questions but offers quick analyses when AI is off', async () => {
    const fetch = mockFetch(routes({
      'GET /api/analysis/status': { ai_enabled: false },
      'POST /api/analysis/run': { operation: {}, result: {}, analysis_id: 11 },
      'GET /api/analyses/:id': answered,
    }))
    renderApp(<AnalysisPage />, { route: '/analysis?dataset=3', path: '/analysis', authed: true })
    expect(await screen.findByText("AI questions aren't configured")).toBeInTheDocument()
    expect(screen.getByLabelText('Question')).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'sales by region' }))
    await waitFor(() => expect(fetch.calls.some((c) => c.url.endsWith('/api/analysis/run'))).toBe(true))
    const run = fetch.calls.find((c) => c.url.endsWith('/api/analysis/run'))
    expect(run.body.operation).toEqual({ operation: 'group_aggregate', group_by: ['region'], metric: 'sales', aggregation: 'sum' })
    expect(await screen.findByText('North sold the most.')).toBeInTheDocument()
  })

  it('shows an empty state when the user has no datasets', async () => {
    mockFetch(routes({ 'GET /api/datasets': { items: [], total: 0 } }))
    renderApp(<AnalysisPage />, { route: '/analysis', path: '/analysis', authed: true })
    expect(await screen.findByText('Upload a dataset to start asking questions')).toBeInTheDocument()
  })
})
