/** site.json row (pipeline/export_site_data.py). */
export interface Video {
  video_id: string;
  title: string;
  channel: string;
  dead: boolean;
  kind: string;
  /** gi | nogi | both | unknown (labeler field; unknown = not stated). */
  gi: string;
  positions: string[];
  techniques: string[];
  needs_manual: boolean;
  /** Reddit-side stance from the labeler (positive|neutral|negative|null). */
  sentiment: string | null;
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

/** site.json kind section (pipeline/export_site_data.py: SECTIONS). */
export interface Section {
  id: string;
  title: string;
  kinds: string[];
}

/** site.json navigation tree nodes (kind -> position -> technique). */
export interface TreeTech {
  id: string;
  label: string;
  count: number;
}

export interface TreePos {
  id: string;
  label: string;
  count: number;
  techniques: TreeTech[];
}

export interface TreeSec {
  id: string;
  label: string;
  count: number;
  positions: TreePos[];
}

/** site.json payload. */
export interface SiteData {
  generated_utc: string;
  n_videos: number;
  top_n: number;
  resolved: number;
  unresolved: number;
  /** Total nominated before the curation pass; equals n_videos pre-curation. */
  n_total_recommended?: number;
  /** Videos removed by the curation pass (off-topic / MMA). */
  n_curation_excluded?: number;
  /** 27-position controlled vocabulary, for the position filter. */
  positions: string[];
  /** kind sections; undefined on pre-section site.json exports. */
  sections?: Section[];
  /** kind -> position -> technique navigation tree. */
  tree?: TreeSec[];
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
