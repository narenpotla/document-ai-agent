# Reception frontend

Use Node 24. Run `npm ci`, then `npm run dev` after starting FastAPI on localhost port 8000. Vite proxies `/api` to it. Use `npm run lint` and `npm run build` before packaging. The production gateway serves the compiled assets and proxies API calls through a private socket.

- `src/App.tsx` owns the patient directory, file selection, editable draft and registration workflow.
- `src/Filters.tsx` combines search criteria and downloads matching records.
- `src/patients.ts` maps nested API records to form fields and configures the shared client.
- `src/index.css` controls the responsive layout.

Keep credentials out of browser configuration. The server enforces permissions independently of button visibility. See the [project guide](../README.md) for the server and [deployment runbook](../DEPLOYMENT.md) for HTTPS and staff setup.
