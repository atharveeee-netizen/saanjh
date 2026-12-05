# Open source notices and attribution

SAANJH's own source is released under the MIT License (see [`LICENSE`](../LICENSE)). The
components below keep their upstream licences; the MIT licence does not override them.
Exact versions are pinned in `requirements.txt`, `requirements-forecast.txt`,
`ui/package.json` (with `ui/package-lock.json`) and `firmware/rak4631_node/platformio.ini`.

## Python (runtime, `requirements.txt`)

| Component | Licence | Use |
|---|---|---|
| NumPy, pandas, Matplotlib | BSD-3-Clause; BSD-3-Clause; Matplotlib licence (PSF-style) | Simulation, analysis, figures |
| PyYAML | MIT | Configuration |
| PyPSA | MIT | Validation harness only (not GPL) |
| scikit-learn | BSD-3-Clause | Forecast baselines |
| XGBoost | Apache-2.0 | Quantile load forecasting |
| joblib | BSD-3-Clause | Caching |
| requests, httpx | Apache-2.0; BSD-3-Clause | Data download, API tests |
| pydantic | MIT | Result contracts and JSON Schema |
| FastAPI, uvicorn | MIT; BSD-3-Clause | Replay API |
| Streamlit | Apache-2.0 | Evidence dashboard |
| Plotly.py | MIT | Dashboard charts |
| pyserial | BSD-3-Clause | Gateway USB bridge, `scripts/bench_demo.py` |
| defusedxml | PSF-2.0 | Hardened XML parsing in the OpenADR adapter |
| pytest | MIT | Tests |

## Python (optional forecasting, `requirements-forecast.txt`)

| Component | Licence | Use |
|---|---|---|
| Chronos (`chronos-forecasting`, Amazon Science) and the Chronos-2 model weights | Apache-2.0 | Optional foundation-model forecaster in `ai_forecasting/`. Source: <https://github.com/amazon-science/chronos-forecasting> |
| PyTorch (pulled in by Chronos) | BSD-3-Clause | Chronos runtime |

## Web UI (`ui/package.json`)

| Component | Licence | Use |
|---|---|---|
| React, React DOM | MIT | UI |
| react-router-dom 7 | MIT | Hash routing (`#/…` URLs) |
| @tanstack/react-query, @tanstack/react-table | MIT | Data fetching and tables |
| Radix UI primitives (`@radix-ui/react-*`) | MIT | Accessible dialogs, selects, tabs and so on |
| uPlot | MIT | Charts |
| lucide-react | ISC | Icons |
| @fontsource/ibm-plex-sans, @fontsource/ibm-plex-sans-condensed, @fontsource/noto-sans-devanagari | Font files: SIL Open Font License 1.1; packaging: MIT | Self-hosted fonts, so the offline operator app needs no font CDN |
| Vite, @vitejs/plugin-react, vite-plugin-singlefile | MIT | Build |
| TypeScript | Apache-2.0 | Type checking |
| Tailwind CSS, PostCSS, Autoprefixer | MIT | Styling |
| Playwright (`@playwright/test`) | Apache-2.0 | End-to-end tests |
| @axe-core/playwright (axe-core) | MPL-2.0 | Accessibility checks in the e2e suite (dev only, not shipped) |
| @mermaid-js/mermaid-cli | MIT | Architecture diagrams (dev only) |

## Firmware (`firmware/rak4631_node/`)

| Component | Licence | Use |
|---|---|---|
| RadioLib | MIT | SX1262 driver, linked as a library |
| Adafruit nRF52 Arduino core | LGPL-2.1 | Build framework, used through its public APIs |
| RAK4631 WisBlock variant | LGPL-2.1 | Vendored in `firmware/rak4631_node/variants/` |
| Unity test framework | MIT | Native tests (via PlatformIO) |
| SHA-256 / HMAC-SHA256 (`src/saanjh_hmac.cpp`) | Repository licence | Written for SAANJH from FIPS 180-4. Its structure follows Brad Conte's public-domain `crypto-algorithms` `sha256.c` (<https://github.com/B-Con/crypto-algorithms>). No code is copied verbatim. |

## Data

| Dataset | Licence | Use |
|---|---|---|
| UCI Individual Household Electric Power Consumption (Hebrail & Berard, 2006; DOI 10.24432/C58K54) | CC BY 4.0 | Forecasting benchmark only (one French household) |
| NASA POWER, Prayas eMARC, Prayas ESMI | See [`DATA_SOURCES.md`](DATA_SOURCES.md) | Calibration |

## Architecture references (not vendored)

- **NREL Virtual Battery Aggregator:** BSD-3-Clause
- **pvlib:** BSD-3-Clause (planned calibration module)
- **pandapower:** BSD-3-Clause (planned LV power-flow validation)
- **OpenEMS:** EPL-2.0
- **FlexMeasures:** Apache-2.0
- **OpenLEADR:** Apache-2.0 (possible future OpenADR integration)

## Notes

- Distributed components avoid GPL/AGPL code. PyPSA (MIT) is validation-only.
- The Adafruit nRF52 core (LGPL-2.1) is used through its public APIs. Its source is
  available at the versions pinned in `platformio.ini`.
- axe-core (MPL-2.0) is a test-only dependency and is not part of any shipped bundle.
