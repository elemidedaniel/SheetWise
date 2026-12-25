// Thin fetch wrapper: adds the auth token, parses JSON and turns error bodies
// into ApiError instances with a user-facing message.

const BASE = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
const TOKEN_KEY = 'sheetwise.token'

export class ApiError extends Error {
  constructor(message, { status = 0, code = 'error', details = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

let unauthorizedHandler = null
export function onUnauthorized(fn) {
  unauthorizedHandler = fn
}

export const tokenStore = {
  get: () => {
    try {
      return localStorage.getItem(TOKEN_KEY)
    } catch {
      return null
    }
  },
  set: (t) => {
    try {
      localStorage.setItem(TOKEN_KEY, t)
    } catch {
      /* storage unavailable */
    }
  },
  clear: () => {
    try {
      localStorage.removeItem(TOKEN_KEY)
    } catch {
      /* storage unavailable */
    }
  },
}

function buildUrl(path, params) {
  const url = `${BASE}${path}`
  if (!params) return url
  const qs = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') qs.append(k, v)
  })
  const s = qs.toString()
  return s ? `${url}?${s}` : url
}

async function parseError(res) {
  let body = null
  try {
    body = await res.json()
  } catch {
    /* not JSON */
  }
  const err = body?.error
  const fallback =
    res.status === 413 ? 'The file is too large.' : res.status >= 500 ? 'The server had a problem. Try again shortly.' : 'Request failed.'
  return new ApiError(err?.message || fallback, { status: res.status, code: err?.code || 'http_error', details: err?.details })
}

export async function request(path, { method = 'GET', body, params, raw = false, signal } = {}) {
  const headers = {}
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`
  let payload = body
  if (body !== undefined && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  let res
  try {
    res = await fetch(buildUrl(path, params), { method, headers, body: payload, signal })
  } catch (e) {
    if (e.name === 'AbortError') throw e
    throw new ApiError("Can't reach the SheetWise server. Check your connection.", { code: 'network_error' })
  }
  if (res.status === 401 && token && unauthorizedHandler) unauthorizedHandler()
  if (!res.ok) throw await parseError(res)
  if (raw) return res
  if (res.status === 204) return null
  return res.json()
}

export const api = {
  get: (path, params, opts) => request(path, { params, ...opts }),
  post: (path, body, opts) => request(path, { method: 'POST', body, ...opts }),
  patch: (path, body) => request(path, { method: 'PATCH', body }),
  del: (path) => request(path, { method: 'DELETE' }),
}

// Upload with progress (fetch has no upload progress events).
export function uploadWithProgress(path, formData, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', buildUrl(path))
    const token = tokenStore.get()
    if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`)
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) onProgress(Math.round((e.loaded / e.total) * 100))
    }
    xhr.onload = () => {
      let body = null
      try {
        body = JSON.parse(xhr.responseText)
      } catch {
        /* ignore */
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body)
      else {
        if (xhr.status === 401 && unauthorizedHandler) unauthorizedHandler()
        reject(
          new ApiError(body?.error?.message || (xhr.status === 413 ? 'The file is too large.' : 'Upload failed.'), {
            status: xhr.status,
            code: body?.error?.code,
            details: body?.error?.details,
          }),
        )
      }
    }
    xhr.onerror = () => reject(new ApiError('The upload was interrupted. Check your connection and try again.', { code: 'network_error' }))
    xhr.onabort = () => reject(new ApiError('Upload cancelled.', { code: 'aborted' }))
    xhr.send(formData)
  })
}

export async function downloadFile(path, fallbackName) {
  const res = await request(path, { raw: true })
  const blob = await res.blob()
  const cd = res.headers.get('Content-Disposition') || ''
  const match = cd.match(/filename="?([^";]+)"?/)
  const name = match ? match[1] : fallbackName
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = name
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
