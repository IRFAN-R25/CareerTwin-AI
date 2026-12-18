import { createContext, useContext } from 'react';
import type { BackendConnectionSnapshot } from '@/types/domain';

export interface BackendStatusContextValue {
  snapshot: BackendConnectionSnapshot;
  refresh: () => Promise<void>;
}

export const BackendStatusContext = createContext<BackendStatusContextValue | undefined>(undefined);

export function useBackendStatus(): BackendStatusContextValue {
  const ctx = useContext(BackendStatusContext);
  if (!ctx) {
    throw new Error('useBackendStatus must be used within a BackendStatusProvider');
  }
  return ctx;
}
