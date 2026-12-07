import { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  AppShell,
  Center,
  Drawer,
  MantineProvider,
  SegmentedControl,
  TextInput,
  createTheme,
} from '@mantine/core';
import { useMediaQuery } from '@mantine/hooks';
import { loadGraphData, loadSiteData } from './data';
import type { GraphData, SiteData } from './types';
import { type Sel } from './sel';
import BokehBackground from './components/BokehBackground';
import ListView from './components/ListView';
import GraphView from './components/GraphView';
import PositionGrid from './components/PositionGrid';
import TreeNav from './components/TreeNav';
import VideoDetail from './components/VideoDetail';
import type { GraphNode } from './types';

type View = 'list' | 'graph';

const theme = createTheme({
  fontFamily: 'var(--font-body)',
  headings: { fontFamily: 'var(--font-heading)', fontWeight: '700' },
});

const gradientText = {
  display: 'inline-block',
  background: 'linear-gradient(135deg, #a78bfa, #7dd3fc, #6ee7b7)',
  WebkitBackgroundClip: 'text',
  backgroundClip: 'text',
  color: 'transparent',
} as const;

function Footer({ site }: { site: SiteData }) {
  const mat = site.videos.filter(
    (v) => !v.dead && ['technique', 'position', 'drill'].includes(v.kind),
  ).length;
  return (
    <div className="border-t border-line px-4 py-4 text-xs text-ink-muted">
      <div className="mx-auto max-w-[1060px]">
        Main list: top {mat} technique/position/drill videos of {site.n_videos}{' '}
        found in r/bjj. Data cutoff:{' '}
        {site.generated_utc ? new Date(site.generated_utc).toUTCString() : 'unknown'}.
        Community score = weighted recommenders across months; labels are
        model-generated (controlled vocabulary, human-reviewed top rows).
      </div>
    </div>
  );
}

function Hero({ site }: { site: SiteData }) {
  const curated = (site.n_curation_excluded ?? 0) > 0;
  const total = site.n_total_recommended ?? site.n_videos;
  return (
    <div className="mt-6">
      <h1
        className="m-0 font-heading text-[26px] font-bold leading-tight md:text-3xl"
        style={gradientText}
      >
        What the BJJ community keeps recommending
      </h1>
      <p className="mt-2 max-w-[640px] text-sm leading-relaxed text-ink-muted">
        {curated
          ? `${total} videos nominated in r/bjj threads; ${site.n_videos} pass curation (${site.n_curation_excluded} off-topic or MMA removed). `
          : `${site.n_videos} videos nominated in r/bjj threads. `}
        {site.resolved} of them labeled and community-ranked. Organized by
        position, technique and kind — pick a position below or open the
        browse menu to go straight to what you want to watch.
      </p>
    </div>
  );
}

export default function App() {
  const [view, setView] = useState<View>('list');
  const [query, setQuery] = useState('');
  const [sel, setSel] = useState<Sel>({});
  const [detailId, setDetailId] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [site, setSite] = useState<SiteData | null>(null);
  const [graph, setGraph] = useState<GraphData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const isDesktop = useMediaQuery('(min-width: 768px)');

  useEffect(() => {
    Promise.all([loadSiteData(), loadGraphData()])
      .then(([s, g]) => {
        setSite(s);
        setGraph(g);
      })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  const tree = site?.tree ?? [];
  const mat = tree.find((t) => t.id === 'mat');
  const videoById = useMemo(
    () => new Map((site?.videos ?? []).map((v) => [v.video_id, v])),
    [site],
  );
  const detailVideo = detailId ? videoById.get(detailId) : undefined;

  const pickPosition = (posId: string) =>
    setSel((s) => (s.pos === posId ? {} : { section: 'mat', pos: posId }));

  // graph neighbor / node pick -> back to the list filtered by that node
  const pickGraphNode = (node: GraphNode) => {
    setSel(node.type === 'position'
      ? { section: 'mat', pos: node.id }
      : { section: 'mat', tech: node.id });
    setDetailId(null);
  };

  return (
    <MantineProvider theme={theme} defaultColorScheme="dark">
      <BokehBackground />
      <AppShell style={{ position: 'relative', zIndex: 1 }} padding="md">
        <AppShell.Header>
          <div
            style={{ height: 64, borderBottom: '1px solid var(--color-line)' }}
            className="flex items-center"
          >
            <div className="mx-auto flex w-full max-w-[1060px] items-center gap-3 px-4">
              {!isDesktop && site?.tree && (
                <button
                  type="button"
                  onClick={() => setDrawerOpen(true)}
                  aria-label="Open browse menu"
                  className="cursor-pointer rounded border border-line px-2.5 py-1.5 font-pixel text-[9px] text-ink-muted transition-colors hover:border-line-bright hover:text-ink"
                >
                  MENU
                </button>
              )}
              <a href="/" className="select-none" aria-label="FlowRoll home">
                <span className="font-pixel text-sm md:text-base" style={gradientText}>
                  FLOWROLL
                </span>
              </a>
              <div className="ml-auto flex items-center gap-2 md:gap-3">
                <SegmentedControl
                  size="sm"
                  value={view}
                  onChange={(v) => v && setView(v as View)}
                  data={[
                    { label: 'List', value: 'list' },
                    { label: 'Graph', value: 'graph' },
                  ]}
                  className="max-w-[210px]"
                />
                <TextInput
                  size="sm"
                  value={query}
                  onChange={(e) => setQuery(e.currentTarget.value)}
                  placeholder={
                    view === 'list'
                      ? 'Search title, channel, technique…'
                      : 'Search nodes… (dims non-matches)'
                  }
                  className="w-[46vw] min-w-[120px] md:w-[300px]"
                />
              </div>
            </div>
          </div>
        </AppShell.Header>
        {isDesktop && site?.tree && (
          <AppShell.Navbar p="xs" w={264}>
            <div className="sticky top-[76px]">
              <span className="mb-1 block px-2 font-pixel text-[8px] text-ink-subtle">
                BROWSE
              </span>
              <TreeNav tree={tree} sel={sel} onSelect={setSel} />
            </div>
          </AppShell.Navbar>
        )}
        {!isDesktop && site?.tree && (
          <Drawer
            position="left"
            opened={drawerOpen}
            onClose={() => setDrawerOpen(false)}
            title="Browse"
            size="xs"
          >
            <TreeNav
              tree={tree}
              sel={sel}
              onSelect={(s) => {
                setSel(s);
                setDrawerOpen(false);
              }}
            />
          </Drawer>
        )}
        <AppShell.Main>
          <div className="mx-auto w-full max-w-[1060px]">
            {error ? (
              <Alert variant="light" color="red" title="Failed to load data">
                {error} — run `npm run build` in web/ (needs FLOWROLL_DATA set).
              </Alert>
            ) : !site || !graph ? (
              <Center py="xl" className="h-64">
                <span className="font-pixel text-[10px] text-ink-subtle">
                  LOADING
                </span>
              </Center>
            ) : view === 'list' ? (
              detailVideo ? (
                <VideoDetail
                  video={detailVideo}
                  graph={graph}
                  onBack={() => setDetailId(null)}
                  onPickNode={pickGraphNode}
                />
              ) : (
                <>
                  <Hero site={site} />
                  {mat && <PositionGrid mat={mat} sel={sel} onPick={pickPosition} />}
                  <ListView
                    site={site}
                    query={query}
                    sel={sel}
                    onClear={() => setSel({})}
                    onOpen={setDetailId}
                  />
                </>
              )
            ) : (
              <GraphView graph={graph} videos={site.videos} query={query} />
            )}
          </div>
        </AppShell.Main>
        {site && <AppShell.Footer><Footer site={site} /></AppShell.Footer>}
      </AppShell>
    </MantineProvider>
  );
}
