// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

import type { Hono } from 'hono';
import type { Bindings } from './types';
import { registerContentRoutes } from './routes/content';
import { registerStateRoutes } from './routes/state';
import { registerUploadRoutes } from './routes/uploads';

export type { Bindings } from './types';

export function registerRoutes(app: Hono<{ Bindings: Bindings }>): void {
  app.get('/ping', (c) => c.text('Pong!', 200));

  registerContentRoutes(app);
  registerUploadRoutes(app);
  registerStateRoutes(app);
}
