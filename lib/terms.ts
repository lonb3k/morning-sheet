import type { Slug } from "./projects";

const PERCENTILE: [string, string] = ["80th pct 1y", "higher than on 80% of the days of the past year."];
const CURVE: [string, string][] = [
  ["Front", "the contract with the nearest delivery date."],
  ["Contango, backwardation", "later deliveries cost more than the front, or less."],
];

/** Plain-language meaning of the terms each sheet uses. */
export const TERMS: Record<Slug, [string, string][]> = {
  vol: [
    ["Vol (volatility)", "how much a price moves, as a yearly percentage."],
    ["VIX", "the S&P 500 volatility that option prices expect over the next month."],
    ["Realized 21d", "the volatility that actually happened over the last 21 trading days."],
    ["IV - RV", "expected minus actual volatility. Below zero, options are cheap against recent moves."],
    ["VIX / VIX3M", "expected volatility over one month against three months. Below 1 is the normal state (contango)."],
    ["VIX - HAR+IV gap", "the VIX minus the volatility our own model forecasts."],
    ["VVIX, SKEW", "how uncertain the VIX itself is, and how much options charge for protection against a sharp fall."],
    PERCENTILE,
  ],
  dispersion: [
    ["Correlation", "how much stocks move together: near 0% they move independently, at 100% they move as one."],
    ["COR1M, implied correlation", "the correlation that option prices expect over the next month."],
    ["Realized correlation", "the correlation that actually happened."],
    ["Implied dispersion", "the expected volatility of the average stock minus that of the index."],
    ["Long or short dispersion", "a bet that stocks will move separately, or together."],
    ["Mag 7", "the seven largest US technology stocks."],
    PERCENTILE,
  ],
  basket: [
    ["Risk parity (ERC)", "weights chosen so that every stock adds the same amount of risk."],
    ["Vol-target leverage", "how much of the money is invested so that the basket moves about 10% a year. 0.44x means 44%."],
    ["Ex-ante vol", "the volatility expected from today's weights."],
    ["Effective bets", "how many stocks the risk is really spread over."],
    ["Max drawdown", "the largest fall from a peak."],
    ["Sharpe", "return per unit of risk. Higher is better."],
    PERCENTILE,
  ],
  book: [
    ["P&L", "profit and loss."],
    ["Vega", "what the book gains or loses when volatility rises by one point."],
    ["Corr01", "the same for a one-point rise in the correlation between stocks."],
    ["Limit", "the most risk the book allows itself to carry."],
    ["Axe", "a trade the desk wants to do because it reduces its risk."],
    ["Mark", "the volatility used to value the positions each day."],
  ],
  hedging: [
    ...CURVE,
    ["Forward", "an agreement today on the price of a later delivery."],
    ["Put, call", "the right to sell, or to buy, at a set price. It costs a premium."],
    ["Zero-cost collar", "a lowest and a highest price, set so that there is no premium to pay."],
    ["Vol (volatility)", "how much the price moves, as a yearly percentage. Higher volatility makes options dearer."],
    ["68th pct 5y", "higher than on 68% of the days of the past five years."],
  ],
  norway: [
    ["Slip", "days between the end date announced when the maintenance began and the real one."],
    ["95% interval", "the range the true figure very likely falls in, given the small number of events."],
    ["mcm", "million cubic metres of gas."],
    ["Forward test", "forecasts fixed in advance and checked against maintenances that had not started yet."],
  ],
  track: [
    ["Top idea", "the trade idea a sheet ranks first that day: best average result per unit of worst case."],
    ["P&L", "profit and loss, in euros."],
    ["Worst case", "the largest loss the idea made in its own backtest, printed on the sheet; each trade here risks €10,000 of it."],
    ["Open, closed", "a trade is closed after 21 sessions (one month); before that it is open and marked at the day's value."],
    ["Accrual", "how a swap on volatility or correlation is marked before it ends: the result so far times the share of the month elapsed."],
    ["Vol pts, corr pts", "volatility or correlation points, the unit those swaps pay in."],
  ],
};
