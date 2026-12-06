import { Badge, Card, Group } from '@mantine/core';
import { watchUrl } from '../data';
import type { Video } from '../types';

export default function VideoRow({ video, rank }: { video: Video; rank?: number }) {
  const url = watchUrl(video.video_id);
  const baseChip = 'border-line bg-bg text-ink-muted';
  return (
    <Card
      withBorder
      radius="md"
      padding="md"
      className="border-line bg-card transition-colors hover:border-line-bright hover:bg-card-hover"
    >
      <Group wrap="wrap" gap="md" align="start">
        {rank !== undefined && (
          <div className="w-7 shrink-0 pt-1 text-right text-sm font-semibold text-ink-subtle">
            {rank}
          </div>
        )}
        <a
          href={url}
          target="_blank"
          rel="noopener noreferrer"
          className="block aspect-video w-full shrink-0 overflow-hidden rounded-md bg-black md:w-[168px]"
        >
          <img src={video.thumb} alt="" loading="lazy" className="h-full w-full object-cover" />
        </a>
        <div className="min-w-[200px] flex-1 basis-full md:basis-auto">
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="block font-semibold leading-snug text-ink hover:text-violet"
          >
            {video.title}
          </a>
          <div className="mt-0.5 text-xs text-ink-muted">{video.channel}</div>
          <Group gap="xs" wrap="wrap" mt="xs">
            <Badge variant="light" className={baseChip} fw={400}>
              <b className="font-semibold text-amber">{video.n_recommender_posts}</b> separate
              posts recommend it
            </Badge>
            <Badge variant="light" className={baseChip} fw={400}>
              across {video.n_months} months
            </Badge>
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
