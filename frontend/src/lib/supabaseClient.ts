import { createClient, type SupabaseClient } from '@supabase/supabase-js';
import { env } from '@/config/env';

let cachedClient: SupabaseClient | null = null;

export function getSupabaseClient(): SupabaseClient | null {
  if (!env.supabaseConfigured) {
    return null;
  }
  if (cachedClient === null) {
    cachedClient = createClient(env.supabaseUrl, env.supabasePublicKey, {
      auth: {
        persistSession: true,
        autoRefreshToken: true,
        detectSessionInUrl: true,
      },
    });
  }
  return cachedClient;
}
