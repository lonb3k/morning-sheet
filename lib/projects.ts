/** The three research projects, the simulated book built on them, the vol dashboard's corporate-hedging note and the
 * Norwegian gas maintenance study.
 * Each one commits its JSON under `sheet/` every weekday after the US close. */
export const PROJECTS = [
  {
    slug: "vol",
    app: "https://lonb3k-vol-dashboard.streamlit.app",
    name: "Volatility",
    short: "How much stocks and oil are moving, compared with what option prices expect.",
    repo: "lonb3k/vol-dashboard",
    dir: "vol_dashboard",
    port: 8501,
    file: "latest.json",
  },
  {
    slug: "dispersion",
    app: "https://lonb3k-dispersion.streamlit.app",
    name: "Dispersion",
    short: "Whether the 50 largest US stocks move together, and what option prices say about it.",
    repo: "lonb3k/dispersion",
    dir: "dispersion",
    port: 8502,
    file: "latest.json",
  },
  {
    slug: "basket",
    app: "https://lonb3k-basket-optimizer.streamlit.app",
    name: "Basket",
    short: "Different ways to weight the same 50 large US stocks so that no single one dominates the risk.",
    repo: "lonb3k/basket-optimizer",
    dir: "basket_optimizer",
    port: 8503,
    file: "latest.json",
  },
  {
    slug: "track",
    app: "",
    name: "Track record",
    short: "What trading each sheet's top idea every day would have earned so far.",
    // Built from the three sheets' commit history by track/build_track.py and committed here.
    repo: "lonb3k/morning-sheet",
    dir: "morning_sheet",
    port: 0,
    file: "track.json",
    refresh: "rebuilt every weekday from the history of the Volatility, Dispersion and Basket sheets",
  },
  {
    slug: "book",
    app: "",
    name: "Book",
    short: "A simulated options trading book: what it earned, why, and where its risks are.",
    repo: "lonb3k/trading-book",
    dir: "trading_book",
    port: 8504,
    file: "latest.json",
  },
  {
    slug: "hedging",
    app: "https://lonb3k-vol-dashboard.streamlit.app",
    name: "Hedging",
    short: "What it costs a company to protect itself against commodity prices, with a calculator.",
    repo: "lonb3k/vol-dashboard",
    dir: "vol_dashboard",
    port: 8501,
    file: "hedging.json",
  },
  {
    slug: "norway",
    app: "",
    name: "Norway gas",
    short: "Whether planned maintenance on the Norwegian gas network ends on the announced date.",
    // The research repository (lonb3k/norway-maintenance) is private: its aggregate sheet is committed here instead.
    repo: "lonb3k/morning-sheet",
    dir: "morning_sheet",
    port: 0,
    file: "norway.json",
    refresh: "rebuilt from the Gassco feed and committed here; the research code stays private until Gassco's terms on reuse are confirmed",
  },
] as const;

export type Slug = (typeof PROJECTS)[number]["slug"];

/** Seconds between re-reads of the JSON on the server (ISR). Must stay a literal where pages export it. */
export const REVALIDATE_SECONDS = 1800;

export function projectFor(slug: string) {
  return PROJECTS.find((p) => p.slug === slug);
}

export function rawUrl(repo: string, file: string = "latest.json") {
  return `https://raw.githubusercontent.com/${repo}/main/sheet/${file}`;
}
