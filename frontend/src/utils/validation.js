const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function validateLogin({ email, password }) {
  const errors = {}
  if (!email.trim()) errors.email = 'Enter your email.'
  else if (!EMAIL_RE.test(email.trim())) errors.email = 'Enter a valid email address.'
  if (!password) errors.password = 'Enter your password.'
  return errors
}

export function validateRegister({ fullName, email, password }) {
  const errors = {}
  if (!fullName.trim()) errors.fullName = 'Enter your name.'
  if (!email.trim()) errors.email = 'Enter your email.'
  else if (!EMAIL_RE.test(email.trim())) errors.email = 'Enter a valid email address.'
  errors.password = passwordProblem(password)
  if (!errors.password) delete errors.password
  return errors
}

export function passwordProblem(password) {
  if (!password) return 'Choose a password.'
  if (password.length < 8) return 'Use at least 8 characters.'
  if (/^\d+$/.test(password) || /^[a-zA-Z]+$/.test(password)) return 'Use a mix of letters and numbers.'
  if (new TextEncoder().encode(password).length > 72) return 'Password is too long.'
  return null
}

export function validateUploadFile(file, limits) {
  if (!file) return 'Choose a file to upload.'
  const name = file.name.toLowerCase()
  if (name.endsWith('.xls')) return 'Old .xls files aren\'t supported. Save it as .xlsx or .csv first.'
  if (!name.endsWith('.csv') && !name.endsWith('.xlsx')) return 'Only .csv and .xlsx files are supported.'
  if (file.size === 0) return 'This file is empty.'
  const maxMb = limits?.max_upload_mb ?? 25
  if (file.size > maxMb * 1024 * 1024) return `This file is larger than the ${maxMb} MB limit.`
  return null
}

// Map backend field errors ({field, message}) onto form keys.
export function fieldErrorsFromApi(error, mapping = {}) {
  const out = {}
  for (const d of error?.details || []) {
    if (!d?.field) continue
    const key = mapping[d.field] || d.field
    out[key] = d.message
  }
  return out
}
