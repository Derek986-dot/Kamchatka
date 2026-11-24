export interface Health {
  status: string;
  api_version: string;
  default_engine: string;
  engines: string[];
  hgs?: { available: boolean; path: string | null };
}

export async function fetchHealth(): Promise<Health | null> {
  try {
    const response = await fetch("/api/health");
    if (!response.ok) return null;
    return (await response.json()) as Health;
  } catch {
    return null;
  }
}
