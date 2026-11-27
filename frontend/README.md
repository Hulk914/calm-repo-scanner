# ArchLens frontend

Angular 22 standalone components with strict TypeScript, Material, Signals, and HttpClient. No generated tests or test runner configuration.

From the root, `npm ci --prefix frontend`, `npm start --prefix frontend`, or `npm run build --prefix frontend`. Local development listens on `http://localhost:4200` and proxies `/api` including WebSocket upgrades to port 8000. The Docker image serves the production build through Nginx and proxies to the backend container.

The dashboard submits scans and shows persisted cards, counts, status filters, and connection state. The detail route exposes nine result tabs. `ScanStore` owns application state and result loading; `ScanApiService` owns REST calls; `ScanSocketService` owns the single WebSocket and reconnection. REST snapshots reconcile missed updates, with ten-second active-scan polling when the socket is unavailable.

JSON and evidence are rendered as text. Architecture/workflow SVGs load through image resources; the application does not inject raw SVG or bypass Angular's sanitization. See [system design](../docs/system-design.md) and [manual operation](../docs/local-run.md).
