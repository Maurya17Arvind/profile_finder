# ProfileFinder AI — Frontend

Angular 22 (standalone, signals, zoneless) · Angular Material · Tailwind CSS v4 · `@lucide/angular`.

```bash
npm install
npx ng serve            # http://localhost:4200, proxies /api to http://localhost:8000
npx ng test --watch=false
npx ng build            # production build in dist/frontend
```

Use `--port <n>` if 4200 is taken.

## Structure
```
src/app/
  core/       auth service, interceptors, guards, API models and services
  shared/     reusable components, validators
  layout/     main layout (sidebar + navbar), auth layout
  features/   landing, authentication, dashboard, … (lazy-loaded routes)
```

See `../docs/tasks/04-frontend-foundation.md` for design and security notes.
