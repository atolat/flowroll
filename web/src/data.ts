import type { GraphData, SiteData } from './types';

async function fetchJson<T>(url: string): Promise<T> {
  const res = await fetch(url, { cache: 'no-cache' });
  if (!res.ok) throw new Error(`${url} -> HTTP ${res.status}`);
  return (await res.json()) as T;
}

/** Data loading is fetch('/data/site.json') + fetch('/data/graph.json') at
 *  runtime — both are generated into dist/data/ by the build-time export. */
export const loadSiteData = () => fetchJson<SiteData>('/data/site.json');
export const loadGraphData = () => fetchJson<GraphData>('/data/graph.json');

export const watchUrl = (videoId: string) =>
  `https://www.youtube.com/watch?v=${videoId}`;
