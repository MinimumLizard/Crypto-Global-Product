// Where each model's outputs can be seen: its API routes and the pages that show it. The tier-leak tests request
// every one of these as every tier. Adding a model means adding it here, and a unit test fails until it is.
import type { ModelName } from "./registry";

// The weekly e-mail (/email/crypto) is not listed here: it follows a stricter rule than pages (no delayed free
// preview in an e-mail), which its own leak test checks for every model.
export const MODEL_ROUTES: Record<ModelName, { api: string[]; pages: string[] }> = {
  crypto_market: { api: ["/api/v1/crypto/market"], pages: ["/", "/crypto"] },
  crypto_marketcap: { api: ["/api/v1/crypto/market-caps"], pages: ["/crypto", "/crypto/whole-market"] },
  crypto_universe: { api: ["/api/v1/crypto/universe"], pages: ["/crypto", "/crypto?sector=platforms", "/crypto/sol"] },
  crypto_events: { api: ["/api/v1/crypto/events", "/api/v1/crypto/events?asset=sol"], pages: ["/crypto", "/crypto/sol"] },
  crypto_breadth: { api: ["/api/v1/crypto/breadth"], pages: ["/charts/market-breadth", "/charts/sector-indices", "/charts/correlation-table"] },
  us_macro: { api: ["/api/v1/macro"], pages: ["/charts/net-liquidity", "/charts/rates-yield-curve", "/charts/inflation-jobs"] },
  crypto_cycle: { api: ["/api/v1/crypto/cycle"], pages: ["/", "/crypto", "/crypto/btc", "/charts/long-averages"] },
  crypto_trend_bands: { api: ["/api/v1/crypto/trend-bands"], pages: ["/crypto/btc", "/charts/trend-bands"] },
  crypto_charts: { api: ["/api/v1/crypto/charts"], pages: ["/charts/multiplier-bands"] },
  btc_network: { api: ["/api/v1/crypto/network"], pages: ["/charts/supply-issuance"] },
};

// Detail pages, at the assets the tier-leak seed writes (web/tests/leak/seed.py).
export const DETAIL_PAGES = ["/crypto/btc", "/crypto/eth", "/crypto/ethbtc", "/crypto/sol"];

// Every page of the site, for the checks that apply to all of them (no paid data for free visitors, ever).
// The weekly e-mail's preview is a page like any other, so every e-mail is covered too.
export const ALL_PAGES = ["/", "/crypto", "/crypto/whole-market", "/crypto/whole-market?show=all", "/crypto?sector=platforms", "/crypto/sol", "/crypto/btc", "/crypto/eth", "/crypto/ethbtc", "/learn", "/plans", "/methods", "/about", "/feedback", "/feedback/thanks", "/email/crypto", "/charts", "/charts/multiplier-bands", "/charts/long-averages", "/charts/after-cycle-low", "/charts/rsi",
  "/charts/sharpe-sortino", "/charts/trend-bands", "/charts/since-first-close", "/charts/hash-rate", "/charts/supply-issuance", "/charts/halving-countdown", "/charts/market-breadth", "/charts/sector-indices", "/charts/correlation-table", "/charts/net-liquidity", "/charts/rates-yield-curve", "/charts/inflation-jobs", "/learn/basics/what-is-bitcoin", "/learn/basics/scams", "/start", "/start/new", "/start/curious?focus=scams", "/start/holder", "/start/investor?focus=network", "/portfolio"];
