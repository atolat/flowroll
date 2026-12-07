/** site.json row (pipeline/export_site_data.py). */
export interface Video {
  video_id: string;
  title: string;
  channel: string;
  dead: boolean;
  kind: string;
  positions: string[];
  techniques: string[];
  needs_manual: boolean;
  score: number;
  n_recommender_posts: number;
  n_months: number;
  sample_titles?: string[];
  thumb: string;
  // YouTube Data API v3 signals (null when the video has no yt_stats row)
  views: number | null;
  likes: number | null;
  published: string | null;
  duration_s: number | null;
  duration_hms: string | null;
}

/** site.json payload. */
export interface SiteData {
  generated_utc: string;
  n_videos: number;
  top_n: number;
  resolved: number;
  unresolved: number;
  /** 27-position controlled vocabulary, for the position filter. */
  positions: string[];
  /** When the YouTube engagement signals were fetched (null = none). */
  yt_fetched_utc: string | null;
  videos: Video[];
}

/** graph.json node (pipeline/graph.py: position or technique >= 2 videos). */
export interface GraphNode {
  id: string;
  label: string;
  type: 'position' | 'technique';
  count: number;
  /** top non-dead video ids (score order), capped at 25 by the exporter. */
  videos: string[];
}

export interface GraphEdge {
  source: string;
  target: string;
  weight: number;
}

/** graph.json payload. */
export interface GraphData {
  nodes: GraphNode[];
  edges: GraphEdge[];
  n_videos: number;
  min_technique_videos: number;
}
