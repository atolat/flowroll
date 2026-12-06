import { useEffect, useMemo, useRef, useState } from 'react';
import CytoscapeComponent from 'react-cytoscapejs';
import type * as cytoscape from 'cytoscape';
import { Text } from '@mantine/core';
import type { GraphData, GraphNode, Video } from '../types';
import NodePanel from './NodePanel';

/** Position ⇄ technique co-occurrence graph (graph.json) — Cytoscape.js
 *  (react-cytoscapejs), cose layout; no hand-rolled canvas or physics. */
export default function GraphView({
  graph,
  videos,
  query,
}: {
  graph: GraphData;
  videos: Video[];
  query: string;
}) {
  const cyRef = useRef<cytoscape.Core | null>(null);
  const [selected, setSelected] = useState<GraphNode | null>(null);

  const videoById = useMemo(() => new Map(videos.map((v) => [v.video_id, v])), [videos]);
  const nodeById = useMemo(() => new Map(graph.nodes.map((n) => [n.id, n])), [graph]);

  const elements = useMemo(
    () => [
      ...graph.nodes.map((n) => ({
        data: {
          id: n.id,
          label: n.label,
          type: n.type,
          count: n.count,
          // node font-size / size ∝ video count
          nodeW: n.type === 'position' ? 36 + 7 * Math.sqrt(n.count) : 24 + 7 * Math.sqrt(n.count),
          nodeH: 22 + 4 * Math.sqrt(n.count),
          fontSize: 10 + Math.min(12, 1.6 * Math.sqrt(n.count)),
        },
      })),
      ...graph.edges.map((e, i) => ({
        // edge line-width ∝ shared video count
        data: {
          id: `edge-${i}`,
          source: e.source,
          target: e.target,
          width: Math.min(6, 0.5 + 0.5 * e.weight),
        },
      })),
    ],
    [graph],
  );

  const stylesheet = useMemo(
    () => [
      {
        selector: 'node' as const,
        style: {
          'label': 'data(label)',
          'font-family': 'var(--font-heading)',
          'font-weight': 600,
          'font-size': 'data(fontSize)',
          'color': '#0a0e14',
          'text-valign': 'bottom',
          'text-halign': 'center',
          'text-margin-y': 4,
          'text-wrap': 'ellipsis',
          'text-max-width': '110px',
          'width': 'data(nodeW)',
          'height': 'data(nodeH)',
          'background-color': '#0f1319',
          'border-width': 1.5,
          'border-color': 'transparent',
        },
      },
      // positions: rounded-rect, sky accent
      {
        selector: 'node[type = position]',
        style: {
          shape: 'round-rectangle',
          'background-color': '#7dd3fc',
          'border-color': '#7dd3fc',
        },
      },
      // techniques (>=2 videos): circle, mint accent
      {
        selector: 'node[type = technique]',
        style: {
          shape: 'ellipse',
          'background-color': '#6ee7b7',
          'border-color': '#6ee7b7',
        },
      },
      {
        selector: 'edge',
        style: {
          'line-width': 'data(width)',
          'line-color': '#2a3040',
          'curve-style': 'bezier',
          'opacity': 0.7,
        },
      },
      {
        selector: 'node:selected',
        style: { 'border-color': '#d4dae4', 'border-width': 2.5 },
      },
    ],
    [],
  );

  // react-cytoscapejs v2: the live instance arrives via the `cy` callback —
  // bind clicks there (v1's onNodeClick props are gone). Cytoscape API is
  // on(events, selector, callback): a space-separated 'node click' string
  // would register dead 'node' + unqualified 'click' listeners, so bind
  // 'click' with an explicit selector instead.
  const onCy = (instance: cytoscape.Core) => {
    cyRef.current = instance;
    instance.off('click');
    instance.on('click', (ev) => {
      if (ev.target === instance) setSelected(null);
    });
    instance.on('click', 'node', (ev) => {
      const id = ev.target.id();
      setSelected(nodeById.get(id) ?? null);
    });
  };

  // Graph search input dims non-matching nodes (Cytoscape style API).
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    const needle = query.trim().toLowerCase();
    const matched = needle
      ? new Set(
          cy
            .nodes()
            .filter(
              (n) =>
                String(n.data('label')).toLowerCase().includes(needle) ||
                String(n.id()).toLowerCase().includes(needle),
            )
            .map((n) => n.id()),
        )
      : null;
    cy.nodes().forEach((n) => {
      n.style('opacity', !matched || matched.has(n.id()) ? 1 : 0.15);
    });
    cy.edges().forEach((e) => {
      e.style(
        'opacity',
        !matched || (matched.has(e.source().id()) && matched.has(e.target().id())) ? 0.7 : 0.06,
      );
    });
  }, [query, elements]);

  return (
    <div className="mt-4">
      <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-baseline gap-3">
          <h2 className="m-0 font-heading text-base font-semibold text-ink md:text-lg">
            Position ⇄ technique graph
          </h2>
          <span className="font-pixel text-[8px] text-ink-subtle">
            {graph.nodes.length} NODES · {graph.edges.length} EDGES
          </span>
        </div>
        <Text size="xs" c="dimmed" className="hidden md:block">
          drag pan · scroll/pinch zoom · click a node for its top videos
        </Text>
      </div>
      <div
        className="relative h-[430px] overflow-hidden rounded-xl border border-line md:h-[600px]"
        style={{ background: 'radial-gradient(1100px 640px at 50% 38%, #10141d, #0a0e14)' }}
      >
        <CytoscapeComponent
          global="__flowrollCy"
          style={{ height: '100%', width: '100%' }}
          elements={elements}
          stylesheet={stylesheet}
          cy={onCy}
          layout={{
            name: 'cose',
            animate: true,
            animationDuration: 700,
            nodeRepulsion: 4000,
            idealEdgeLength: 80,
            edgeElasticity: 50,
            gravity: 40,
            padding: 24,
            fit: true,
            randomize: true,
          }}
        />
        {selected && (
          <NodePanel node={selected} videoById={videoById} onClose={() => setSelected(null)} />
        )}
      </div>
      <Text size="xs" c="dimmed" className="mt-2 md:hidden">
        drag pan · pinch to zoom · tap a node for its top videos
      </Text>
    </div>
  );
}
