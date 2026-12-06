import { useEffect, useState } from 'react';
import {
  Alert,
  AppShell,
  Center,
  createTheme,
  Loader,
  MantineProvider,
  SegmentedControl,
  TextInput,
} from '@mantine/core';
import { loadGraphData, loadSiteData } from './data';
import type { GraphData, SiteData } from './types';
import BokehBackground from './components/BokehBackground';
import ListView from './components/ListView';
import GraphView from './components/GraphView';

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

export default function App() {
  const [view, setView] = useState<View>('list');
  const [query, setQuery] = useState('');
  const [site, setSite] = useState<SiteData | null>(null);
  const [graph, setGraph] = useState<GraphData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([loadSiteData(), loadGraphData()])
      .then(([s, g]) => {
        setSite(s);
        setGraph(g);
      })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  return (
    <MantineProvider theme={theme} defaultColorScheme="dark">
      <BokehBackground />
      <AppShell style={{ position: 'relative', zIndex: 1 }} padding="md">
        <AppShell.Header>
          <div
            style={{ height: 72, borderBottom: '1px solid var(--color-line)' }}
            className="flex items-center"
          >
            <div className="mx-auto flex w-full max-w-[1060px] flex-col gap-2 px-4 md:flex-row md:items-center md:gap-4">
              <a href="/" className="select-none" aria-label="FlowRoll home">
                <span className="font-pixel text-sm md:text-base" style={gradientText}>
                  FLOWROLL
                </span>
              </a>
              <div className="flex flex-1 flex-wrap items-center gap-3 md:justify-end">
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
                  className="min-w-[170px] flex-1 md:max-w-[320px] md:flex-none"
                />
              </div>
            </div>
          </div>
        </AppShell.Header>
        <AppShell.Main>
          <div className="mx-auto w-full max-w-[1060px]">
            {error ? (
              <Alert variant="light" color="red" title="Failed to load data">
                {error} — run `npm run build` in web/ (needs FLOWROLL_DATA set).
              </Alert>
            ) : !site || !graph ? (
              <Center py="xl">
                <Loader color="grape" />
              </Center>
            ) : view === 'list' ? (
              <ListView site={site} query={query} />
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
