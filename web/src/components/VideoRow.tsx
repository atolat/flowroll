import { Badge, Card, Group } from '@mantine/core';
import { watchUrl } from '../data';
import type { Video } from '../types';

function compact(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1).replace(/\.0$/, '')}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1).replace(/\.0$/, '')}k`;
  return String(n);
}

/** The YouTube signals as separate, visible, labeled values — never a
 *  composite. Returns null when the video has no yt_stats row. */
function ytSignals(v: Video): string | null {
  const parts: string[] = [];
  if (v.views != null) parts.push(`${compact(v.views)} views`);
  if (v.likes != null) parts.push(`${compact(v.likes)} likes`);
  if (v.duration_hms) parts.push(v.duration_hms);
  if (v.published) parts.push(v.published.slice(0, 4));
  return parts.length ? parts.join(' · ') : null;
}

export default function VideoRow({
  video,
  rank,
  onOpen,
}: {
  video: Video;
  rank?: number;
  /** Open the site's detail view for this video (card is the click target;
   *  the title link still goes to YouTube). */
  onOpen?: () => void;
}) {
  const url = watchUrl(video.video_id);
  const yt = ytSignals(video);
  const baseChip = 'border-line bg-bg text-ink-muted';
  return (
    <Card
      withBorder
      radius="md"
      padding="md"
      className={`border-line bg-card transition-colors hover:border-line-bright hover:bg-card-hover ${
        onOpen ? 'cursor-pointer' : ''
      }`}
      onClick={onOpen}
    >
      <Group wrap="wrap" gap="md" align="start">
        {rank !== undefined && (
          <div className="w-7 shrink-0 pt-1 text-right text-sm font-semibold text-ink-subtle">
            {rank}
          </div>
        )}
        <div className="aspect-video w-full shrink-0 overflow-hidden rounded-md bg-black md:w-[168px]">
          <img src={video.thumb} alt="" loading="lazy" className="h-full w-full object-cover" />
        </div>
        <div className="min-w-[200px] flex-1 basis-full md:basis-auto">
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={(e) => e.stopPropagation()}
            className="block font-semibold leading-snug text-ink hover:text-violet"
          >
            {video.title}
          </a>
          <div className="mt-0.5 text-xs text-ink-muted">{video.channel}</div>
          {yt ? (
            <div className="mt-0.5 text-xs tabular-nums text-ink-subtle">{yt}</div>
          ) : null}
          <Group gap="xs" wrap="wrap" mt="xs">
            <Badge variant="light" className={baseChip} fw={400}>
              <b className="font-semibold text-amber">{video.n_recommender_posts}</b> separate
              posts recommend it
            </Badge>
            <Badge variant="light" className={baseChip} fw={400}>
              across {video.n_months} months
            </Badge>
            {video.gi && video.gi !== 'unknown' && (
              <Badge variant="light" className="border-sky/40 bg-bg text-sky" fw={400}>
                {video.gi === 'both' ? 'gi + no-gi' : video.gi}
              </Badge>
            )}
            {(video.positions || []).slice(0, 2).map((p) => (
              <Badge key={p} variant="light" className="border-mint/40 bg-bg text-mint" fw={400}>
                {p.replace(/-/g, ' ')}
              </Badge>
            ))}
            {(video.techniques || []).slice(0, 3).map((t) => (
              <Badge key={t} variant="light" className="border-violet/40 bg-bg text-violet" fw={400}>
                {t.replace(/-/g, ' ')}
              </Badge>
            ))}
          </Group>
          {video.sample_titles?.length ? (
            <div className="mt-1.5 line-clamp-2 text-xs text-ink-muted">
              “{video.sample_titles[0]}”
            </div>
          ) : null}
        </div>
      </Group>
    </Card>
  );
}
