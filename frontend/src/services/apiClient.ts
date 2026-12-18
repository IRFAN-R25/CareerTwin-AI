import { env } from '@/config/env';

export const SESSION_EXPIRED_EVENT = 'careertwin:session-expired';

type AccessTokenProvider = () => string | null;

let tokenProvider: AccessTokenProvider = () => null;

export function setAuthAccessTokenProvider(provider: AccessTokenProvider): void {
  tokenProvider = provider;
}

export function getAuthAccessToken(): string | null {
  return tokenProvider();
}

export class ApiClientError extends Error {
  public readonly statusCode: number;
  public readonly code: string;

  constructor(message: string, statusCode = 0, code = 'NETWORK_ERROR') {
    super(message);
    this.name = 'ApiClientError';
    this.statusCode = statusCode;
    this.code = code;
  }
}

interface ApiErrorShape {
  error?: {
    code?: string;
    message?: string;
  };
}

interface RequestOptions {
  signal?: AbortSignal;
  headers?: Record<string, string>;
  skipAuthHeader?: boolean;
}

function resolveAuthHeader(skipAuthHeader?: boolean): Record<string, string> {
  if (skipAuthHeader) {
    return {};
  }
  const token = tokenProvider();
  if (!token) {
    return {};
  }
  return { Authorization: `Bearer ${token}` };
}

async function handleResponse<T>(path: string, response: Response): Promise<T> {
  if (!response.ok) {
    let errorCode = `HTTP_${String(response.status)}`;
    let errorMessage = `Backend responded with status ${String(response.status)}.`;

    try {
      const parsed = (await response.json()) as ApiErrorShape;
      if (parsed.error?.code) {
        errorCode = parsed.error.code;
      }
      if (parsed.error?.message) {
        errorMessage = parsed.error.message;
      }
    } catch {
      // Keep generic HTTP error message if body is non-JSON.
    }

    if (
      response.status === 401 &&
      !path.startsWith('/api/v1/auth/') &&
      typeof window !== 'undefined'
    ) {
      window.dispatchEvent(new CustomEvent(SESSION_EXPIRED_EVENT));
    }

    throw new ApiClientError(errorMessage, response.status, errorCode);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

async function sendRequest<T>(
  method: 'GET' | 'POST' | 'PUT' | 'DELETE',
  path: string,
  body?: unknown,
  options?: RequestOptions,
): Promise<T> {
  const url = `${env.apiBaseUrl}${path}`;

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers: {
        Accept: 'application/json',
        ...resolveAuthHeader(options?.skipAuthHeader),
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        ...options?.headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: options?.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw err;
    }
    throw new ApiClientError(
      'Unable to reach the CareerTwin AI backend service. Verify the FastAPI server is running.',
      0,
      'BACKEND_UNREACHABLE',
    );
  }

  return handleResponse<T>(path, response);
}

export async function apiGet<T>(path: string, options?: RequestOptions | AbortSignal): Promise<T> {
  const resolvedOptions: RequestOptions =
    options instanceof AbortSignal ? { signal: options } : (options ?? {});
  return sendRequest<T>('GET', path, undefined, resolvedOptions);
}

export async function apiPost<TResponse>(
  path: string,
  body?: unknown,
  options?: RequestOptions,
): Promise<TResponse> {
  return sendRequest<TResponse>('POST', path, body, options);
}

export async function apiPostFormData<TResponse>(
  path: string,
  formData: FormData,
  options?: RequestOptions,
): Promise<TResponse> {
  const url = `${env.apiBaseUrl}${path}`;

  let response: Response;
  try {
    response = await fetch(url, {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        ...resolveAuthHeader(options?.skipAuthHeader),
        ...options?.headers,
      },
      body: formData,
      signal: options?.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw err;
    }
    throw new ApiClientError(
      'Unable to reach the CareerTwin AI backend service. Verify the FastAPI server is running.',
      0,
      'BACKEND_UNREACHABLE',
    );
  }

  return handleResponse<TResponse>(path, response);
}

export async function apiPut<TResponse>(
  path: string,
  body: unknown,
  options?: RequestOptions,
): Promise<TResponse> {
  return sendRequest<TResponse>('PUT', path, body, options);
}

export async function apiDelete<TResponse = void>(
  path: string,
  body?: unknown,
  options?: RequestOptions,
): Promise<TResponse> {
  return sendRequest<TResponse>('DELETE', path, body, options);
}
