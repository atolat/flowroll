import { useMemo, useState } from 'react';
import { Group, Select, Text } from '@mantine/core';
import type { Section, SiteData } from '../types';
import { selEmpty, selLabels, type Sel } from '../sel';
import VideoRow from './VideoRow';

type SortKey = 'score' | 'n_recommender_posts' | 'n_months' | 'views';
type GiFilter = 'all' | 'gi' | 'nogi';

/** Which label values pass each gi filter. "both" content is watchable in
 *  either mode, so it matches both; "unknown" (not stated) matches none. */
const GI_MATCH: Record<Exclude<GiFilter, 'all'>, string[]> = {
  gi: ['gi', 'both'],
  nogi: ['nogi', 'both'],
};

/** Fallback for pre-section site.json exports (single source is now the exporter). */
const SECTIONS_FALLBACK: Section[] = [
  { id: 'mat', title: 'Techniques & positions', kinds: ['technique', 'position', 'drill'] },
  { id: 'match', title: 'Matches & highlights', kinds: ['match'] },
  { id: 'news', title: 'News & interviews', kinds: ['news'] },
  { id: 'community', title: 'Community, gear & other', kinds: ['community', 'gear', 'other'] },
];

const SORTS: { value: SortKey; label: string }[] = [
  { value: 'score', label: 'Rank: weighted' },
  { value: 'n_recommender_posts', label: 'Rank: most recommenders' },
  { value: 'n_months', label: 'Rank: longest-running' },
  { value: 'views', label: 'Rank: most views' },
];

export default function ListView({
  site,
  query,
  sel,
  onClear,
  onOpen,
}: {
  site: SiteData;
  query: string;
  sel: Sel;
  onClear: () => void;
  onOpen: (videoId: string) => void;
}) {
  const [sort, setSort] = useState<SortKey>('score');
  const [gi, setGi] = useState<GiFilter>('all');
  const sections = site.sections ?? SECTIONS_FALLBACK;

  const rendered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const rows = site.videos.filter((v) => {
      if (v.dead) return false; // dead videos excluded everywhere
      if (sel.pos && !(v.positions || []).includes(sel.pos)) return false;
      if (sel.tech && !(v.techniques || []).includes(sel.tech)) return false;
      if (gi !== 'all' && !GI_MATCH[gi].includes(v.gi)) return false;
      if (needle) {
        const hay = [v.title, v.channel, ...(v.techniques || []), ...(v.positions || [])]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(needle)) return false;
      }
      return true;
    });
    return sections
      .filter((s) => !sel.section || s.id === sel.section)
      .map((s) => ({
        ...s,
        videos: rows
          .filter((v) => s.kinds.includes(v.kind))
          .sort((a, b) => {
            // views sort: missing stats rank last
            const av = sort === 'views' ? (a.views ?? -1) : a[sort];
            const bv = sort === 'views' ? (b.views ?? -1) : b[sort];
            return bv - av || b.n_recommender_posts - a.n_recommender_posts;
          }),
      }))
      .filter((s) => s.videos.length > 0);
  }, [site, query, sort, sel, sections, gi]);

  const label = selLabels(sel, site.tree ?? []);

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
          data={[
            { value: 'all', label: 'Gi: all' },
            { value: 'gi', label: 'Gi' },
            { value: 'nogi', label: 'No-Gi' },
          ]}
          value={gi}
          onChange={(v) => v && setGi(v as GiFilter)}
          size="sm"
          w={130}
          aria-label="Gi filter"
        />
        {selEmpty(sel) ? null : (
          <div className="flex items-center gap-2">
            <span className="font-pixel text-[8px] text-ink-subtle">FILTER</span>
            <Text size="sm" className="max-w-[420px] truncate text-ink">
              {label}
            </Text>
            <button
              type="button"
              onClick={onClear}
              className="cursor-pointer rounded border border-line px-2 py-1 font-pixel text-[8px] text-ink-muted transition-colors hover:border-line-bright hover:text-ink"
            >
              CLEAR
            </button>
          </div>
        )}
      </Group>
      {rendered.length === 0 ? (
        <Text c="dimmed" my="md">
          No matches.
        </Text>
      ) : (
        rendered.map((s) => (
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
                <VideoRow
                  key={v.video_id}
                  video={v}
                  rank={s.id === 'mat' && !sel.pos && !sel.tech ? i + 1 : undefined}
                  onOpen={() => onOpen(v.video_id)}
                />
              ))}
            </div>
          </section>
        ))
      )}
    </div>
  );
}
