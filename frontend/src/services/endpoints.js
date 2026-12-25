import { api, downloadFile, uploadWithProgress } from './api'

export const authApi = {
  login: (email, password) => api.post('/auth/login', { email, password }),
  register: (data) => api.post('/auth/register', data),
  me: () => api.get('/auth/me'),
  logout: () => api.post('/auth/logout'),
  updateProfile: (data) => api.patch('/auth/me', data),
  changePassword: (data) => api.post('/auth/change-password', data),
  deleteAccount: () => api.del('/auth/me'),
}

export const datasetsApi = {
  list: (params) => api.get('/datasets', params),
  limits: () => api.get('/datasets/limits'),
  get: (id, sheetId) => api.get(`/datasets/${id}`, { sheet_id: sheetId }),
  update: (id, data) => api.patch(`/datasets/${id}`, data),
  remove: (id) => api.del(`/datasets/${id}`),
  upload: (file, onProgress) => {
    const form = new FormData()
    form.append('file', file)
    return uploadWithProgress('/datasets', form, onProgress)
  },
  preview: (id, params) => api.get(`/datasets/${id}/preview`, params),
  applyCorrections: (id, body) => api.post(`/datasets/${id}/corrections`, body),
  downloadQualityPdf: (id, sheetId) => downloadFile(`/datasets/${id}/quality-report.pdf${sheetId ? `?sheet_id=${sheetId}` : ''}`, 'quality-report.pdf'),
}

export const analysisApi = {
  status: () => api.get('/analysis/status'),
  ask: (body) => api.post('/analysis/ask', body),
  run: (body) => api.post('/analysis/run', body),
  list: (params) => api.get('/analyses', params),
  get: (id) => api.get(`/analyses/${id}`),
  remove: (id) => api.del(`/analyses/${id}`),
  conversations: (datasetId) => api.get('/conversations', { dataset_id: datasetId }),
  conversation: (id) => api.get(`/conversations/${id}`),
  removeConversation: (id) => api.del(`/conversations/${id}`),
  downloadCsv: (id) => downloadFile(`/analyses/${id}/export.csv`, `analysis-${id}.csv`),
  downloadPdf: (id) => downloadFile(`/analyses/${id}/export.pdf`, `analysis-${id}.pdf`),
  downloadConversationPdf: (id) => downloadFile(`/conversations/${id}/export.pdf`, `conversation-${id}.pdf`),
}

export const chartsApi = {
  preview: (body) => api.post('/charts/preview', body),
  list: (datasetId) => api.get('/charts', { dataset_id: datasetId }),
  get: (id, refresh) => api.get(`/charts/${id}`, { refresh: refresh ? 'true' : undefined }),
  save: (body) => api.post('/charts', body),
  remove: (id) => api.del(`/charts/${id}`),
}

export const insightsApi = {
  get: (datasetId, sheetId) => api.get(`/datasets/${datasetId}/insights`, { sheet_id: sheetId }),
  refresh: (datasetId, sheetId) => api.post(`/datasets/${datasetId}/insights/refresh${sheetId ? `?sheet_id=${sheetId}` : ''}`),
  downloadPdf: (datasetId) => downloadFile(`/datasets/${datasetId}/insights/export.pdf`, 'insights.pdf'),
}

export const dashboardApi = {
  get: () => api.get('/dashboard'),
}
