// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

import { Hono } from 'hono';
import { cors } from 'hono/cors';
import { type Bindings, registerRoutes } from './app';
import { registerMcp } from './mcp';

const app = new Hono<{ Bindings: Bindings }>();

app.use('*', async (c, next) => {
  if (c.req.method === 'POST') {
    const ip = c.req.header('CF-Connecting-IP') ?? 'unknown';
    const { success } = await c.env.RATE_LIMITER.limit({ key: ip });
    if (!success) return c.text('Too Many Requests', 429);
  }
  return next();
});

app.use('*', async (c, next) => {
  await next();
  c.res.headers.set('X-Robots-Tag', 'noindex');
});

app.get('/robots.txt', (c) => {
  return c.text('User-agent: *\nDisallow: /\n');
});

app.use(
  '*',
  cors({
    origin: (origin) => {
      if (!origin) return null;
      if (origin === 'http://localhost:4321') return origin;
      if (origin === 'http://127.0.0.1:4321') return origin;

      try {
        const url = new URL(origin);
        const isProductionPreview =
          url.protocol === 'https:' &&
          (url.hostname === 'cuza.pages.dev' ||
            url.hostname.endsWith('.cuza.pages.dev'));

        return isProductionPreview ? origin : null;
      } catch {
        return null;
      }
    },
    allowMethods: ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'],
    allowHeaders: ['Content-Type', 'Authorization'],
    exposeHeaders: ['Content-Length'],
    maxAge: 600,
    credentials: true,
  }),
);

registerRoutes(app);
registerMcp(app);

export default app;
