export const DEFAULT_BASE_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
export const DEFAULT_REQUEST_TIMEOUT_MS = 20_000;

export async function parseApiResponse(response) {
  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const message =
      typeof payload === "string"
        ? payload
        : payload?.detail || payload?.message || "Something went wrong.";
    throw new Error(message);
  }

  return payload;
}

export async function apiRequest(targetBaseUrl, path, options = {}) {
  const normalizedBaseUrl = targetBaseUrl.replace(/\/+$/, "");
  const headers = new Headers(options.headers || {});
  const timeoutMs = options.timeoutMs ?? DEFAULT_REQUEST_TIMEOUT_MS;
  const controller = new AbortController();
  let timedOut = false;
  let timeoutId = null;
  let removeAbortListener = null;
  
  if (options.token) {
    headers.set("Authorization", `Bearer ${options.token}`);
  }

  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (options.signal) {
    if (options.signal.aborted) {
      controller.abort();
    } else {
      const abortRequest = () => controller.abort();
      options.signal.addEventListener("abort", abortRequest, { once: true });
      removeAbortListener = () => options.signal.removeEventListener("abort", abortRequest);
    }
  }

  if (Number.isFinite(timeoutMs) && timeoutMs > 0) {
    timeoutId = window.setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);
  }

  try {
    const response = await fetch(`${normalizedBaseUrl}${path}`, {
      method: options.method || "GET",
      headers,
      body: options.body instanceof FormData ? options.body : options.body ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });

    return parseApiResponse(response);
  } catch (error) {
    if (error?.name === "AbortError") {
      throw new Error(
        timedOut
          ? `Request timed out after ${Math.ceil(timeoutMs / 1000)} seconds.`
          : "Request was cancelled.",
      );
    }
    throw error;
  } finally {
    if (timeoutId !== null) {
      window.clearTimeout(timeoutId);
    }
    if (removeAbortListener) {
      removeAbortListener();
    }
  }
}
