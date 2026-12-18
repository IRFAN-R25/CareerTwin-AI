import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { BackendStatusContext } from '@/app/useBackendStatus';
import { fetchBackendHealth, fetchBackendVersion } from '@/services/healthService';
import type { BackendConnectionSnapshot } from '@/types/domain';

const initialSnapshot: BackendConnectionSnapshot = {
  state: 'checking',
  health: null,
  version: null,
  errorMessage: null,
  lastCheckedAt: null,
};

export function BackendStatusProvider({ children }: { children: ReactNode }) {
  const [snapshot, setSnapshot] = useState<BackendConnectionSnapshot>(initialSnapshot);

  const checkConnection = useCallback(async (signal?: AbortSignal) => {
    setSnapshot((prev) => ({
      ...prev,
      state: 'checking',
      errorMessage: null,
    }));

    try {
      const [health, version] = await Promise.all([
        fetchBackendHealth(signal),
        fetchBackendVersion(signal),
      ]);

      setSnapshot({
        state: 'connected',
        health,
        version,
        errorMessage: null,
        lastCheckedAt: new Date().toISOString(),
      });
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        return;
      }
      const message =
        error instanceof Error ? error.message : 'Unable to verify backend connection.';
      setSnapshot({
        state: 'disconnected',
        health: null,
        version: null,
        errorMessage: message,
        lastCheckedAt: new Date().toISOString(),
      });
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void checkConnection(controller.signal);
    return () => {
      controller.abort();
    };
  }, [checkConnection]);

  const refresh = useCallback(async () => {
    await checkConnection();
  }, [checkConnection]);

  const value = useMemo(() => ({ snapshot, refresh }), [snapshot, refresh]);

  return <BackendStatusContext.Provider value={value}>{children}</BackendStatusContext.Provider>;
}
