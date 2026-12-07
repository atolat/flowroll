import { useEffect, useMemo } from 'react';
import { Box, Tree, getTreeExpandedState, useTree } from '@mantine/core';
import type { TreeSec } from '../types';
import { selToValue, selEqual, valueToSel, type Sel } from '../sel';

interface NavNode {
  value: string;
  label: string;
  count: number;
  children?: NavNode[];
}

/**
 * Kind -> position -> technique tree (Mantine Tree, ready-made).
 * Owns the tree controller; keeps selection in sync both ways with the
 * app-level `sel` (grid cards / filter banner set it, node clicks read it).
 */
export default function TreeNav({
  tree,
  sel,
  onSelect,
}: {
  tree: TreeSec[];
  sel: Sel;
  onSelect: (s: Sel) => void;
}) {
  const data = useMemo<NavNode[]>(
    () =>
      tree.map((s) => ({
        value: `s:${s.id}`,
        label: s.label,
        count: s.count,
        children: s.positions.map((p) => ({
          value: `p:${p.id}`,
          label: p.label,
          count: p.count,
          children: p.techniques.map((t) => ({
            value: `t:${p.id}:${t.id}`,
            label: t.label,
            count: t.count,
          })),
        })),
      })),
    [tree],
  );

  const counts = useMemo(() => {
    const m = new Map<string, number>();
    const walk = (nodes: NavNode[]) =>
      nodes.forEach((n) => {
        m.set(n.value, n.count);
        if (n.children) walk(n.children);
      });
    walk(data);
    return m;
  }, [data]);

  const controller = useTree({
    initialExpandedState: getTreeExpandedState(data, ['s:mat']),
  });

  // external selection (grid card / clear) -> tree
  const known = useMemo(() => {
    const s = new Set<string>();
    const walk = (nodes: NavNode[]) =>
      nodes.forEach((n) => {
        s.add(n.value);
        if (n.children) walk(n.children);
      });
    walk(data);
    return s;
  }, [data]);
  const target = selToValue(sel);
  // a selection with no tree node (e.g. technique without position) must
  // not be pushed into the tree, or Mantine echoes it back via valueToSel
  const safeTarget = target && known.has(target) ? target : null;
  useEffect(() => {
    const cur = controller.selectedState[0] ?? null;
    if (cur !== safeTarget) controller.setSelectedState(safeTarget ? [safeTarget] : []);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [safeTarget]);

  // tree click -> app
  useEffect(() => {
    const v = controller.selectedState[0];
    if (!v) return;
    const parsed = valueToSel(v);
    if (!selEqual(parsed, sel)) onSelect(parsed);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [controller.selectedState]);

  return (
    <Tree
      data={data}
      tree={controller}
      selectOnClick
      allowRangeSelection={false}
      renderNode={({ node, selected, elementProps }) => {
        const c = counts.get(node.value);
        return (
          <Box
            {...elementProps}
            className={`flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 ${
              selected ? 'bg-[#182034]' : 'hover:bg-[#111827]'
            }`}
          >
            <span
              className="truncate text-[13px]"
              style={selected ? { color: 'var(--color-violet)' } : undefined}
            >
              {node.label}
            </span>
            {c !== undefined && (
              <span className="ml-auto font-pixel text-[8px] text-ink-subtle">
                {c}
              </span>
            )}
          </Box>
        );
      }}
    />
  );
}
