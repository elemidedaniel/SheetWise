import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { analysisApi, chartsApi, dashboardApi, datasetsApi, insightsApi } from '../services/endpoints'

export const keys = {
  dashboard: ['dashboard'],
  datasets: (params) => ['datasets', params || {}],
  dataset: (id, sheetId) => ['dataset', Number(id), sheetId || null],
  preview: (id, params) => ['preview', Number(id), params],
  limits: ['limits'],
  aiStatus: ['aiStatus'],
  analyses: (params) => ['analyses', params || {}],
  analysis: (id) => ['analysis', Number(id)],
  conversations: (datasetId) => ['conversations', datasetId || null],
  conversation: (id) => ['conversation', Number(id)],
  charts: ['charts'],
  chart: (id) => ['chart', Number(id)],
  insights: (id, sheetId) => ['insights', Number(id), sheetId || null],
}

export const useDashboard = () => useQuery({ queryKey: keys.dashboard, queryFn: dashboardApi.get })
export const useDatasets = (params) =>
  useQuery({ queryKey: keys.datasets(params), queryFn: () => datasetsApi.list(params), placeholderData: keepPreviousData })
export const useDataset = (id, sheetId) =>
  useQuery({ queryKey: keys.dataset(id, sheetId), queryFn: () => datasetsApi.get(id, sheetId), enabled: !!id })
export const usePreview = (id, params) =>
  useQuery({ queryKey: keys.preview(id, params), queryFn: () => datasetsApi.preview(id, params), enabled: !!id, placeholderData: keepPreviousData })
export const useLimits = () => useQuery({ queryKey: keys.limits, queryFn: datasetsApi.limits, staleTime: Infinity })
export const useAiStatus = () => useQuery({ queryKey: keys.aiStatus, queryFn: analysisApi.status, staleTime: 60_000 })
export const useAnalyses = (params) =>
  useQuery({ queryKey: keys.analyses(params), queryFn: () => analysisApi.list(params), placeholderData: keepPreviousData })
export const useAnalysis = (id) => useQuery({ queryKey: keys.analysis(id), queryFn: () => analysisApi.get(id), enabled: !!id })
export const useConversations = (datasetId) =>
  useQuery({ queryKey: keys.conversations(datasetId), queryFn: () => analysisApi.conversations(datasetId), enabled: !!datasetId })
export const useConversation = (id) =>
  useQuery({ queryKey: keys.conversation(id), queryFn: () => analysisApi.conversation(id), enabled: !!id })
export const useCharts = () => useQuery({ queryKey: keys.charts, queryFn: () => chartsApi.list() })
export const useChart = (id) => useQuery({ queryKey: keys.chart(id), queryFn: () => chartsApi.get(id), enabled: !!id })
export const useInsights = (id, sheetId) =>
  useQuery({ queryKey: keys.insights(id, sheetId), queryFn: () => insightsApi.get(id, sheetId), enabled: !!id, staleTime: 5 * 60_000 })

export function useInvalidate() {
  const qc = useQueryClient()
  return (...prefixes) => prefixes.forEach((p) => qc.invalidateQueries({ queryKey: [p] }))
}

export function useDeleteDataset() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (id) => datasetsApi.remove(id),
    onSuccess: () => invalidate('datasets', 'dashboard', 'analyses', 'charts', 'conversations'),
  })
}

export function useDeleteAnalysis() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (id) => analysisApi.remove(id),
    onSuccess: () => invalidate('analyses', 'dashboard', 'conversation', 'conversations'),
  })
}

export function useDeleteChart() {
  const invalidate = useInvalidate()
  return useMutation({ mutationFn: (id) => chartsApi.remove(id), onSuccess: () => invalidate('charts', 'dashboard') })
}
