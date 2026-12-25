import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { UploadDropzone } from '../components/spreadsheet/UploadDropzone'
import { DataPreview } from '../components/spreadsheet/DataPreview'
import { AnalysisResult } from '../components/analysis/AnalysisResult'
import { ChartRenderer } from '../components/charts/ChartRenderer'
import { QualityReport } from '../components/quality/QualityReport'
import { mockFetch, renderApp } from './helpers'

const csv = (name, size = 10) => new File(['x'.repeat(size)], name, { type: 'text/csv' })

describe('UploadDropzone', () => {
  it('rejects unsupported files without uploading', async () => {
    const onUpload = vi.fn()
    render(<UploadDropzone limits={{ max_upload_mb: 1, max_rows: 1000 }} onUpload={onUpload} progress={0} />)
    await userEvent.upload(screen.getByTestId('file-input'), new File(['a'], 'notes.txt', { type: 'text/plain' }), { applyAccept: false })
    expect(screen.getByRole('alert')).toHaveTextContent('Only .csv and .xlsx files are supported.')
    await userEvent.upload(screen.getByTestId('file-input'), csv('big.csv', 2 * 1024 * 1024))
    expect(screen.getByRole('alert')).toHaveTextContent('larger than the 1 MB limit')
    expect(onUpload).not.toHaveBeenCalled()
  })

  it('uploads a valid file and shows progress and server errors', async () => {
    const onUpload = vi.fn()
    const { rerender } = render(<UploadDropzone limits={{ max_upload_mb: 5 }} onUpload={onUpload} progress={0} />)
    const file = csv('sales.csv')
    await userEvent.upload(screen.getByTestId('file-input'), file)
    expect(screen.getByText('sales.csv')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Upload' }))
    expect(onUpload).toHaveBeenCalledWith(file)
    rerender(<UploadDropzone limits={{ max_upload_mb: 5 }} onUpload={onUpload} uploading progress={42} />)
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '42')
    expect(screen.getByText('Uploading 42%')).toBeInTheDocument()
    rerender(<UploadDropzone limits={{ max_upload_mb: 5 }} onUpload={onUpload} uploading progress={100} />)
    expect(screen.getByText('Reading and profiling the data...')).toBeInTheDocument()
    rerender(<UploadDropzone limits={{ max_upload_mb: 5 }} onUpload={onUpload} progress={0} error="The CSV file is malformed." />)
    expect(screen.getByRole('alert')).toHaveTextContent('The CSV file is malformed.')
  })
})

const previewPage = (page) => ({
  columns: [{ name: 'region', dtype: 'category' }, { name: 'sales', dtype: 'number' }],
  rows: page === 1 ? [['North', 1200.5], ['South', null]] : [['East', 99]],
  row_numbers: page === 1 ? [2, 3] : [52],
  page, page_size: 50, total_rows: 51, filtered_rows: 51, total_pages: 2,
})

describe('DataPreview', () => {
  it('renders rows with spreadsheet row numbers, paginates and sorts', async () => {
    const fetch = mockFetch({ 'GET /api/datasets/:id/preview': (url) => previewPage(Number(new URL(url, 'http://x').searchParams.get('page'))) })
    renderApp(<DataPreview datasetId={7} sheetId={3} />)
    expect(await screen.findByText('North')).toBeInTheDocument()
    expect(screen.getByText('1,200.50')).toBeInTheDocument()
    expect(screen.getByTitle('Empty')).toBeInTheDocument()
    expect(screen.getByText('Page 1 of 2')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /Next/ }))
    expect(await screen.findByText('East')).toBeInTheDocument()
    expect(fetch.calls.at(-1).url).toContain('page=2')
    await userEvent.click(screen.getByRole('button', { name: 'Sort by sales' }))
    await waitFor(() => expect(fetch.calls.at(-1).url).toContain('sort_by=sales'))
    expect(fetch.calls.at(-1).url).toContain('sheet_id=3')
  })

  it('shows an error state when the preview fails', async () => {
    mockFetch({ 'GET /api/datasets/:id/preview': { status: 404, body: { error: { code: 'not_found', message: 'Dataset not found.' } } } })
    renderApp(<DataPreview datasetId={9} />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Dataset not found.')
  })
})

const analysis = {
  id: 5, question: 'Which region performed best?', created_at: '2025-07-01T10:00:00Z', execution_status: 'completed',
  explanation_source: 'ai', structured_operation: { operation: 'group_aggregate', group_by: ['region'], metric: 'sales' },
  ai_explanation: { answer: 'North leads with 450.', findings: ['North: 450'], possible_explanations: ['More customers, maybe.'], recommendations: [], limitations: ['2 rows were left out.'] },
  computed_result: {
    summary: { 'Highest group': 'North', 'Share of total for North (%)': 56.25 },
    table: { columns: ['region', 'total sales'], rows: [['North', 450], ['South', 350]], total_rows: 2, truncated: false },
    chart: { type: 'bar', x_key: 'region', y_keys: ['total sales'], data: [{ region: 'North', 'total sales': 450 }] },
    calculation: ['Started with 7 rows.', "Grouped by 'region'."],
  },
}

describe('AnalysisResult', () => {
  it('links the question, verified figures, answer and calculation', async () => {
    const onCsv = vi.fn()
    render(<AnalysisResult analysis={analysis} onExportCsv={onCsv} />)
    expect(screen.getByRole('heading', { name: 'Which region performed best?' })).toBeInTheDocument()
    expect(screen.getByText('North leads with 450.')).toBeInTheDocument()
    expect(screen.getByText('56.25%')).toBeInTheDocument()
    expect(screen.getByText('AI explanation, figures checked')).toBeInTheDocument()
    expect(screen.getByText('(not verified)')).toBeInTheDocument()
    expect(screen.getByText("Grouped by 'region'.")).toBeInTheDocument()
    expect(screen.getByText('2 rows were left out.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Table' }))
    const table = screen.getByRole('table')
    expect(within(table).getByText('350')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'CSV' }))
    expect(onCsv).toHaveBeenCalled()
  })

  it('shows clarification and failures without fake numbers', () => {
    render(<AnalysisResult analysis={{ ...analysis, execution_status: 'clarification', computed_result: null, structured_operation: null, explanation_source: null,
      ai_explanation: { answer: 'Sales or profit?' } }} />)
    expect(screen.getByText('Needs clarification')).toBeInTheDocument()
    expect(screen.getByText('Sales or profit?')).toBeInTheDocument()
    expect(screen.queryByText('Verified figures')).not.toBeInTheDocument()
  })
})

describe('ChartRenderer', () => {
  it('renders nothing without data and a chart container with data', () => {
    const { container, rerender } = render(<ChartRenderer chart={{ type: 'bar', x_key: 'a', y_keys: ['b'], data: [] }} />)
    expect(container).toBeEmptyDOMElement()
    for (const type of ['bar', 'line', 'area', 'pie', 'scatter']) {
      rerender(<ChartRenderer chart={{ type, x_key: 'a', y_keys: ['b'], data: [{ a: 1, b: 2 }, { a: 2, b: 3 }] }} />)
      expect(screen.getByTestId('chart')).toBeInTheDocument()
    }
  })
})

describe('QualityReport', () => {
  const report = {
    summary: { score: 70, missing_cells: 3, missing_pct: 1.2, duplicate_rows: 2, issues_by_severity: { high: 0, medium: 1 } },
    issues: [
      { id: 'duplicates', severity: 'medium', title: '2 duplicate rows', description: 'Copies.', examples: [{ row: 4 }], suggestion: { action: 'remove_duplicates', label: 'Remove duplicate rows' } },
      { id: 'missing:x', severity: 'low', title: '3 missing values', description: 'Empty.', examples: [] },
    ],
  }
  it('applies only the fixes the user selects', async () => {
    const onApply = vi.fn()
    render(<QualityReport report={report} onApply={onApply} />)
    const apply = screen.getByRole('button', { name: /Apply/ })
    expect(apply).toBeDisabled()
    await userEvent.click(screen.getByRole('checkbox', { name: /Remove duplicate rows/ }))
    await userEvent.click(screen.getByRole('button', { name: /Apply 1 fix/ }))
    expect(onApply).toHaveBeenCalledWith([{ action: 'remove_duplicates', label: 'Remove duplicate rows' }])
    expect(screen.getByLabelText('Quality score 70 out of 100')).toBeInTheDocument()
  })
})
