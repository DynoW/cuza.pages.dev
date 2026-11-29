// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

import type { Hono } from 'hono';
import type { Bindings } from '../types';
import { enforceUploadAuth } from '../lib/auth';
import { getSeenUrls, normalizeSeenUrls, putSeenUrls } from '../lib/state';

export function registerStateRoutes(app: Hono<{ Bindings: Bindings }>): void {
  /**
   * GET /state/seen-urls — Read the scraper's durable seen-URL state.
   * PUT /state/seen-urls — Replace it with { urls: string[] }.
   * The state lives in R2 so CI does not have to commit to git.
   */
  app.get('/state/seen-urls', async (c) => {
    const authError = await enforceUploadAuth(c);
    if (authError) return authError;

    return c.json(await getSeenUrls(c.env.FILES));
  });

  app.put('/state/seen-urls', async (c) => {
    const authError = await enforceUploadAuth(c);
    if (authError) return authError;

    let payload: unknown;
    try {
      payload = await c.req.json();
    } catch {
      return c.text('Invalid JSON', 400);
    }

    const raw = Array.isArray(payload)
      ? payload
      : (payload as { urls?: unknown } | null)?.urls;
    const urls = normalizeSeenUrls(raw);
    if (!urls) return c.text('Invalid seen-URL payload', 400);

    const state = await putSeenUrls(c.env.FILES, urls);
    return c.json({
      success: true,
      count: state.urls.length,
      updatedAt: state.updatedAt,
    });
  });
}
