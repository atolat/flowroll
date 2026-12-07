/**
 * Navigation selection shared by the sidebar tree, the position grid and
 * the list filter banner. Value encoding matches the TreeNav node values:
 *   s:<section> | p:<position> | t:<position>:<technique>
 */
import type { TreeSec } from './types';

export interface Sel {
  section?: string;
  pos?: string;
  tech?: string;
}

export const selToValue = (sel: Sel): string | undefined =>
  sel.tech
    ? sel.pos
      ? `t:${sel.pos}:${sel.tech}`
      : undefined // technique without position has no tree node; skip
    : sel.pos
      ? `p:${sel.pos}`
      : sel.section
        ? `s:${sel.section}`
        : undefined;

export const valueToSel = (value: string): Sel => {
  const [k, a, b] = value.split(':');
  if (k === 's') return { section: a };
  if (k === 'p') return { section: 'mat', pos: a };
  // never fabricate a position from a malformed/legacy value
  if (a && b) return { section: 'mat', pos: a, tech: b };
  return b ? { section: 'mat', tech: b } : {};
};

export const selEmpty = (s: Sel) => !s.section && !s.pos && !s.tech;

export const selEqual = (a: Sel, b: Sel) =>
  (a.section ?? '') === (b.section ?? '') &&
  (a.pos ?? '') === (b.pos ?? '') && (a.tech ?? '') === (b.tech ?? '');

/** "Techniques & positions › closed guard › armbar" — banner copy. */
export const selLabels = (sel: Sel, tree: TreeSec[]): string => {
  if (selEmpty(sel)) return '';
  const sec = tree.find((t) => t.id === sel.section);
  const pos = sec?.positions.find((p) => p.id === sel.pos);
  const tech = pos?.techniques.find((t) => t.id === sel.tech);
  return [sec?.label, pos?.label, tech?.label ?? sel.tech?.replace(/-/g, ' ')]
    .filter(Boolean)
    .join(' › ');
};
