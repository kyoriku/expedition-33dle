import type { ReactNode } from "react";
import { Link } from "react-router-dom";

interface HeaderProps {
  /** Optional right-hand slot — the game page passes its №/streak/? cluster
   *  here; legal pages render a title-only bar. */
  right?: ReactNode;
  /** Render the brand as the page's <h1> (home) or a plain wordmark <div>
   *  (legal pages, where the page title supplies the sole <h1>). */
  brandAs?: "h1" | "div";
}

export default function Header({ right, brandAs = "h1" }: HeaderProps) {
  const Brand = brandAs;
  return (
    // Constrain the header to a consistent width on every page: the same frame
    // the game pages' guess grids fill at lg. Menu/legal content stays a narrower
    // column beneath it (wide masthead over a narrow column — not the reverse).
    <div className="mx-auto w-full max-w-6xl">
      {/* flex-wrap is only a safety net: if the right-hand cluster ever
          outgrows the row, it drops below the wordmark instead of the page
          scrolling sideways. The wordmark itself never wraps. */}
      <header className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
        <Brand className="leading-none">
          <Link to="/" className="group block">
            <span className="font-label text-gold/70 block text-[11px] tracking-[0.4em] uppercase md:text-sm">
              ✦ Clair Obscur ✦
            </span>
            <span className="font-display text-parchment group-hover:text-gold-bright text-wordmark mt-0.5 block font-bold tracking-[0.06em] whitespace-nowrap uppercase transition-colors md:text-3xl lg:text-[2.5rem]">
              Expedition <span className="text-gold">33dle</span>
            </span>
          </Link>
        </Brand>
        {right && <div className="ml-auto">{right}</div>}
      </header>
      <div className="rule" aria-hidden="true" />
    </div>
  );
}
