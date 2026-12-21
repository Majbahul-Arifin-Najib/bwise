export class ApiError extends Error {
  constructor(message, status, fields = {}) {
    super(message)
    this.status = status
    this.fields = fields
  }
}

const UNREACHABLE = 'Cannot reach the server. Check that it is running, then try again.'

/** Sends `body` as JSON, or as it is when it is FormData, such as a file upload. */
export async function api(method, path, body, signal) {
  const isForm = body instanceof FormData
  let response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: {
        'X-Requested-With': 'fetch',
        ...(body && !isForm && { 'Content-Type': 'application/json' }),
      },
      body: body && (isForm ? body : JSON.stringify(body)),
      signal,
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError(UNREACHABLE, 0)
  }
  if (response.status === 204) return null

  // A proxy that cannot reach Flask answers with something other than JSON.
  const data = await response.json().catch(() => undefined)
  if (data === undefined) throw new ApiError(UNREACHABLE, response.status)
  if (!response.ok) throw new ApiError(data.error, response.status, data.fields)
  return data
}
