import { describe, expect, it } from 'vitest'
import { formatBytes, formatFigure, formatNumber, initials } from '../utils/format'
import { passwordProblem, validateUploadFile } from '../utils/validation'
import { quickAnalyses, suggestedQuestions } from '../utils/suggestions'

describe('format', () => {
  it('formats numbers for display', () => {
    expect(formatNumber(1234567)).toBe('1,234,567')
    expect(formatNumber(1234.5)).toBe('1,234.50')
    expect(formatNumber(0.1234)).toBe('0.1234')
    expect(formatNumber(null)).toBe('-')
    expect(formatFigure('Change (%)', -13.23)).toBe('-13.23%')
    expect(formatFigure('Highest group', 'North')).toBe('North')
    expect(formatBytes(1536)).toBe('1.5 KB')
    expect(initials('Raheem Gaffar')).toBe('RG')
  })
})

describe('validation', () => {
  it('checks passwords and files like the backend does', () => {
    expect(passwordProblem('short1')).toMatch(/8 characters/)
    expect(passwordProblem('12345678')).toMatch(/letters and numbers/)
    expect(passwordProblem('secret123')).toBeNull()
    expect(validateUploadFile(new File(['a'], 'x.xls'))).toMatch(/xls/)
    expect(validateUploadFile(new File([], 'x.csv'))).toMatch(/empty/)
    expect(validateUploadFile(new File(['a'], 'x.CSV'))).toBeNull()
  })
})

describe('suggestions', () => {
  const schema = {
    columns: [
      { name: 'order_id', dtype: 'number', spec: { identifier: true } },
      { name: 'unit_price', dtype: 'number', spec: {} },
      { name: 'sales_amount', dtype: 'number', spec: {} },
      { name: 'region', dtype: 'category', unique: 4 },
      { name: 'order_date', dtype: 'date' },
    ],
  }
  it('prefers sales columns over price and IDs', () => {
    expect(suggestedQuestions(schema)[0]).toBe('What is the total sales_amount?')
    const ops = quickAnalyses(schema).map((q) => q.operation.operation)
    expect(ops).toEqual(['overview', 'summary_stat', 'group_aggregate', 'time_series', 'compare_periods', 'data_quality'])
  })
})
