import { Badge, Button, Card, Group } from '@mantine/core';
import { watchUrl } from '../data';
import type { GraphData, GraphNode, Video } from '../types';

function compact(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1).replace(/\.0$/, '')}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1).replace(/\.0$/, '')}k`;
  return String(n);
}

const SENTIMENT_CHIP: Record<string, string> = {
  positive: 'border-mint/40 bg-bg text-mint',
  negative: 'border-pink/40 bg-bg text-pink',
  neutral: 'border-line bg-bg text-ink-muted',
  unknown: 'border-line bg-bg text-ink-subtle',
};

function NodeChip({
  node,
  extra,
  onClick,
}: {
  node: GraphNode;
  extra?: string;
  onClick: () => void;
}) {
  const cls =
    node.type === 'position' ? 'border-mint/40 bg-bg text-mint'
      : 'border-violet/40 bg-bg text-violet';
  return (
    <button
      type="button"
      onClick={onClick}
      title={`${node.type} · ${node.count} ${node.count === 1 ? 'video' : 'videos'} — open filtered list`}
      className={`cursor-pointer rounded-full border px-2.5 py-1 text-xs transition-colors hover:border-line-bright ${cls}`}
    >
      {node.label}
      {extra ? <span className="text-ink-subtle"> · {extra}</span> : null}
    </button>
  );
}

/** Detail view for one video: community signals, YouTube signals,
 *  Reddit-side sentiment, mentioning posts (sample) and graph neighbors.
 *  Every signal stays a separate labeled value — no composite. */
export default function VideoDetail({
  video,
  graph,
  onBack,
  onPickNode,
}: {
  video: Video;
  graph: GraphData | null;
  onBack: () => void;
  /** Pick a graph node -> back to the list filtered by it. */
  onPickNode: (node: GraphNode) => void;
}) {
  const url = watchUrl(video.video_id);
  // graph nodes this video belongs to
  const own = graph
    ? graph.nodes.filter((n) => n.videos.includes(video.video_id))
    : [];
  const ownIds = new Set(own.map((n) => n.id));
  const byId = new Map((graph?.nodes ?? []).map((n) => [n.id, n]));
  // adjacent nodes, summed over shared edges, best first
  const weight = new Map<string, number>();
  for (const e of graph?.edges ?? []) {
    if (ownIds.has(e.source) && !ownIds.has(e.target))
      weight.set(e.target, (weight.get(e.target) ?? 0) + e.weight);
    else if (ownIds.has(e.target) && !ownIds.has(e.source))
      weight.set(e.source, (weight.get(e.source) ?? 0) + e.weight);
  }
  const neighbors = [...weight.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, 6)
    .map(([id, w]) => ({ node: byId.get(id), w }))
    .filter((r): r is { node: GraphNode; w: number } => Boolean(r.node));

  const sentiment = video.sentiment ?? 'unknown';
  const yt =
    video.views != null ||
    video.likes != null ||
    video.duration_hms != null ||
    video.published != null;

  return (
    <div className="mt-6">
      <button
        type="button"
        onClick={onBack}
        className="cursor-pointer rounded border border-line px-2.5 py-1.5 font-pixel text-[9px] text-ink-muted transition-colors hover:border-line-bright hover:text-ink"
      >
        ← BACK TO LIST
      </button>
      <Card withBorder radius="md" padding="lg" className="mt-3 border-line bg-card">
        <div className="flex flex-col gap-5 md:flex-row">
          <div className="shrink-0 md:w-[300px]">
            <div className="aspect-video overflow-hidden rounded-md bg-black">
              <img src={video.thumb} alt="" className="h-full w-full object-cover" />
            </div>
            <Button
              component="a"
              href={url}
              target="_blank"
              rel="noopener noreferrer"
              size="xs"
              mt="xs"
              w="100%"
              variant="light"
              className="border-line bg-bg text-ink"
            >
              Watch on YouTube ↗
            </Button>
          </div>
          <div className="min-w-0 flex-1">
            <h1 className="m-0 font-heading text-xl font-bold leading-snug text-ink md:text-2xl">
              {video.title}
            </h1>
            <div className="mt-1 text-sm text-ink-muted">{video.channel}</div>
            <Group gap="xs" wrap="wrap" mt="md">
              <Badge variant="light" className="border-line bg-bg text-ink-muted" fw={400}>
                <b className="font-semibold text-amber">{video.n_recommender_posts}</b> separate
                posts recommend it
              </Badge>
              <Badge variant="light" className="border-line bg-bg text-ink-muted" fw={400}>
                across {video.n_months} months
              </Badge>
              <Badge variant="light" className="border-line bg-bg text-ink-muted" fw={400}>
                community score {video.score}
              </Badge>
            </Group>
            {yt ? (
              <Group gap="xs" wrap="wrap" mt="xs">
                {video.views != null && (
                  <Badge variant="light" className="border-sky/40 bg-bg text-sky" fw={400}>
                    {compact(video.views)} views
                  </Badge>
                )}
                {video.likes != null && (
                  <Badge variant="light" className="border-sky/40 bg-bg text-sky" fw={400}>
                    {compact(video.likes)} likes
                  </Badge>
                )}
                {video.duration_hms && (
                  <Badge variant="light" className="border-sky/40 bg-bg text-sky" fw={400}>
                    {video.duration_hms}
                  </Badge>
                )}
                {video.published && (
                  <Badge variant="light" className="border-sky/40 bg-bg text-sky" fw={400}>
                    uploaded {video.published.slice(0, 10)}
                  </Badge>
                )}
              </Group>
            ) : null}
            <Group gap="xs" wrap="wrap" mt="xs">
              <Badge
                variant="light"
                className={SENTIMENT_CHIP[sentiment]}
                fw={400}
                title="Stance of the mentioning r/bjj posts toward this video (model-labeled)"
              >
                in the recommending posts: {sentiment}
              </Badge>
              {(video.positions || []).map((p) => (
                <Badge key={p} variant="light" className="border-mint/40 bg-bg text-mint" fw={400}>
                  {p.replace(/-/g, ' ')}
                </Badge>
              ))}
              {(video.techniques || []).map((t) => (
                <Badge key={t} variant="light" className="border-violet/40 bg-bg text-violet" fw={400}>
                  {t.replace(/-/g, ' ')}
                </Badge>
              ))}
            </Group>
          </div>
        </div>

        {video.sample_titles?.length ? (
          <div className="mt-6 border-t border-line pt-4">
            <div className="mb-2 font-pixel text-[8px] text-ink-subtle">
              WHAT THE RECOMMENDERS POSTED (SAMPLE)
            </div>
            <ul className="m-0 flex list-none flex-col gap-1.5 p-0">
              {video.sample_titles.map((t) => (
                <li key={t} className="text-xs leading-relaxed text-ink-muted">
                  “{t}”
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {own.length > 0 ? (
          <div className="mt-6 border-t border-line pt-4">
            <div className="mb-2 font-pixel text-[8px] text-ink-subtle">
              ALSO APPEARS IN THE GRAPH
            </div>
            <Group gap="xs" wrap="wrap">
              {own.map((n) => (
                <NodeChip key={n.id} node={n} onClick={() => onPickNode(n)} />
              ))}
            </Group>
          </div>
        ) : null}

        {neighbors.length > 0 ? (
          <div className="mt-6 border-t border-line pt-4">
            <div className="mb-2 font-pixel text-[8px] text-ink-subtle">
              OFTEN PAIRED WITH (SHARED VIDEOS)
            </div>
            <Group gap="xs" wrap="wrap">
              {neighbors.map(({ node, w }) => (
                <NodeChip
                  key={node.id}
                  node={node}
                  extra={`${w}`}
                  onClick={() => onPickNode(node)}
                />
              ))}
            </Group>
          </div>
        ) : null}
      </Card>
    </div>
  );
}
