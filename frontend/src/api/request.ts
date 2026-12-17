// Keep the timeout active while reading the body as well as waiting for headers.
export async function requestWithTimeout<T>(
  url: string,
  options: RequestInit,
  readResponse: (response: Response) => Promise<T>,
  timeoutMs = 15000,
): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    const response = await fetch(url, { ...options, signal: controller.signal })
    return await readResponse(response)
  } catch (error) {
    if (controller.signal.aborted) throw new Error('Request timed out. Please try again.', { cause: error })
    throw error
  } finally {
    clearTimeout(timer)
  }
}
