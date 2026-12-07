import type { TreeSec } from '../types';
import type { Sel } from '../sel';

/**
 * Position grid — the primary browse entry on the home page. 27 controlled
 * positions as cards; clicking one filters the list to that position and
 * highlights the card.
 */
export default function PositionGrid({
  mat,
  sel,
  onPick,
}: {
  mat: TreeSec;
  sel: Sel;
  onPick: (posId: string) => void;
}) {
  return (
    <section>
      <div className="mb-1 flex items-baseline gap-3">
        <h2 className="m-0 font-heading text-base font-semibold text-ink md:text-lg">
          Browse by position
        </h2>
        <span className="font-pixel text-[8px] text-ink-subtle">
          {mat.positions.length} POSITIONS
        </span>
      </div>
      <p className="mb-3 mt-1 max-w-[640px] text-[13px] leading-relaxed text-ink-muted">
        New to BJJ? Start with the position you spend the most time in —
        each card opens the community&rsquo;s top-recommended videos from
        there. Pick any other card to drill a different position.
      </p>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
        {mat.positions.map((p) => {
          const active = sel.pos === p.id;
          return (
            <button
              key={p.id}
              type="button"
              onClick={() => onPick(p.id)}
              aria-pressed={active}
              className={`rounded-md border p-2.5 text-left transition-colors ${
                active
                  ? 'border-violet bg-[#182034]'
                  : 'border-line bg-card hover:border-line-bright hover:bg-card-hover'
              }`}
            >
              <div
                className="truncate text-[13px] text-ink"
                style={active ? { color: 'var(--color-violet)' } : undefined}
              >
                {p.label}
              </div>
              <div className="mt-1 font-pixel text-[8px] text-ink-subtle">
                {p.count} {p.count === 1 ? 'VIDEO' : 'VIDEOS'}
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}
