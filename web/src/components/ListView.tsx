import { useMemo, useState } from 'react';
import { Group, Select, Text } from '@mantine/core';
import type { SiteData } from '../types';
import VideoRow from './VideoRow';

type SortKey = 'score' | 'n_recommender_posts' | 'n_months' | 'views';

const SECTIONS: { id: string; title: string; kinds: readonly string[] }[] = [
  { id: 'mat', title: 'Techniques & positions', kinds: ['technique', 'position', 'drill'] },
  { id: 'match', title: 'Matches & highlights', kinds: ['match'] },
  { id: 'news', title: 'News & interviews', kinds: ['news'] },
  { id: 'community', title: 'Community, gear & other', kinds: ['community', 'gear', 'other'] },
] as const;

const SORTS: { value: SortKey; label: string }[] = [
  { value: 'score', label: 'Rank: weighted' },
  { value: 'n_recommender_posts', label: 'Rank: most recommenders' },
  { value: 'n_months', label: 'Rank: longest-running' },
  { value: 'views', label: 'Rank: most views' },
];

export default function ListView({ site, query }: { site: SiteData; query: string }) {
  const [sort, setSort] = useState<SortKey>('score');
  const [pos, setPos] = useState('');

  const posOptions = useMemo(() => {
    const counts = new Map<string, number>(site.positions.map((p) => [p, 0]));
    for (const v of site.videos) {
      if (v.dead) continue;
      for (const p of v.positions) counts.set(p, (counts.get(p) || 0) + 1);
    }
    return [...counts.entries()]
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
      .map(([p, c]) => ({ value: p, label: `${p.replace(/-/g, ' ')} (${c})` }));
  }, [site]);

  const sections = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const rows = site.videos.filter((v) => {
      if (v.dead) return false; // dead videos excluded everywhere
      if (needle) {
        const hay = [v.title, v.channel, ...(v.techniques || []), ...(v.positions || [])]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(needle)) return false;
      }
      if (pos && !(v.positions || []).includes(pos)) return false;
      return true;
    });
    return SECTIONS.map((s) => ({
      ...s,
      videos: rows
        .filter((v) => s.kinds.includes(v.kind))
        .sort((a, b) => {
          // views sort: missing stats rank last
          const av = sort === 'views' ? (a.views ?? -1) : a[sort];
          const bv = sort === 'views' ? (b.views ?? -1) : b[sort];
          return bv - av || b.n_recommender_posts - a.n_recommender_posts;
        }),
    })).filter((s) => s.videos.length > 0);
  }, [site, query, sort, pos]);

  return (
    <div>
      <Group gap="xs" wrap="wrap" mt="md" mb="md">
        <Select
          data={SORTS}
          value={sort}
          onChange={(v) => v && setSort(v as SortKey)}
          size="sm"
          w={215}
          aria-label="Sort"
        />
        <Select
          data={[{ value: '', label: 'Position: all' }, ...posOptions]}
          value={pos}
          onChange={(v) => setPos(v ?? '')}
          size="sm"
          w={240}
          searchable
          allowDeselect
          aria-label="Position filter"
        />
      </Group>
      {sections.length === 0 ? (
        <Text c="dimmed" my="md">
          No matches.
        </Text>
      ) : (
        sections.map((s) => (
          <section key={s.id} className="mt-5">
            <div className="mb-2.5 flex items-baseline gap-3">
              <h2 className="m-0 font-heading text-base font-semibold text-ink md:text-lg">
                {s.title}
              </h2>
              <span className="font-pixel text-[8px] text-ink-subtle">
                {s.videos.length} VIDEOS
              </span>
            </div>
            <div className="flex flex-col gap-3">
              {s.videos.map((v, i) => (
                <VideoRow key={v.video_id} video={v} rank={s.id === 'mat' ? i + 1 : undefined} />
              ))}
            </div>
          </section>
        ))
      )}
    </div>
  );
}
