import { Card, Group, ScrollArea, Text, UnstyledButton } from '@mantine/core';
import { watchUrl } from '../data';
import type { GraphNode, Video } from '../types';

/** Clicked-node panel: side card on desktop, bottom sheet on mobile. */
export default function NodePanel({
  node,
  videoById,
  onClose,
}: {
  node: GraphNode;
  videoById: Map<string, Video>;
  onClose: () => void;
}) {
  const rows = node.videos
    .slice(0, 10)
    .map((id) => ({ id, v: videoById.get(id) }))
    .filter((r): r is { id: string; v: Video } => Boolean(r.v));
  return (
    <div className="absolute inset-x-0 bottom-0 z-10 overflow-hidden rounded-t-xl border border-line-bright bg-card md:inset-x-auto md:top-3 md:right-3 md:bottom-3 md:h-auto md:w-[300px] md:rounded-lg">
      <Card withBorder={false} padding="sm">
        <Group justify="space-between" align="start" mb="xs">
          <div>
            <div className="font-heading text-base font-semibold text-ink">{node.label}</div>
            <div className="text-[11px] text-ink-muted">
              {node.type} · {node.count} {node.count === 1 ? 'video' : 'videos'} in graph
            </div>
          </div>
          <UnstyledButton
            onClick={onClose}
            aria-label="Close"
            className="text-lg leading-none text-ink-muted hover:text-ink"
          >
            ×
          </UnstyledButton>
        </Group>
        <ScrollArea.Autosize mah={340} type="scroll">
          <div className="flex flex-col">
            {rows.map((r, i) => (
              <div key={r.id} className="border-b border-line py-2 last:border-b-0">
                <a
                  className="line-clamp-2 text-[13px] font-semibold leading-snug text-ink hover:text-violet"
                  href={watchUrl(r.id)}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {i + 1}. {r.v.title}
                </a>
                <div className="mt-0.5 text-[11px] text-ink-muted">
                  {r.v.channel} · <b className="text-mint">{r.v.n_recommender_posts}</b> posts ·{' '}
                  {r.v.n_months} mo
                </div>
              </div>
            ))}
            {rows.length === 0 && (
              <Text size="xs" c="dimmed">
                No live videos for this node.
              </Text>
            )}
          </div>
        </ScrollArea.Autosize>
      </Card>
    </div>
  );
}
