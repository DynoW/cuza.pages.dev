// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

import type { Hono } from 'hono';
import type { Bindings, FileStructure } from '../types';
import { enforceUploadAuth } from '../lib/auth';
import {
  extractYears,
  getIndex,
  getSubtreeAsObject,
  resolvePathSegments,
} from '../lib/index-tree';
import { getRecentChanges, MAX_RECENT_CHANGES } from '../lib/recent';

export function registerContentRoutes(app: Hono<{ Bindings: Bindings }>): void {
  /**
   * GET /files?subject=X&page=Y
   * Returns { content, extra, years } in one request.
   */
  app.get('/files', async (c) => {
    const subject = c.req.query('subject');
    const page = c.req.query('page');

    if (!subject || !page)
      return c.json({ error: 'Missing subject or page' }, 400);

    const index = await getIndex(c.env.FILES);
    const segments = resolvePathSegments(subject, page);
    const content = getSubtreeAsObject(index, segments);
    const years = extractYears(content);

    const extraSegments = resolvePathSegments(
      subject,
      subject.toLowerCase() === 'admitere' ? `${page}/extra` : 'extra',
    );
    const extra = getSubtreeAsObject(index, extraSegments);

    return c.json({ content, extra, years });
  });

  /**
   * GET /file/:key → Serve a file from R2
   *
   * Caching prioritises fewer requests: a PDF is served from the browser cache
   * for a week without touching the network. After that it revalidates (cheap
   * 304 via the ETag) so a replaced file is still picked up, and the cached copy
   * is kept as an offline fallback for a year.
   */
  app.get('/file/:key{.*}', async (c) => {
    const key = c.req.param('key');
    if (!key) return c.text('Not Found', 404);

    const object = await c.env.FILES.get(key);
    if (!object) return c.text('Not Found', 404);

    const headers = new Headers();
    object.writeHttpMetadata(headers);
    headers.set('etag', object.httpEtag);
    headers.set(
      'Cache-Control',
      'public, max-age=604800, stale-while-revalidate=86400, stale-if-error=31536000',
    );

    const ifNoneMatch = c.req.header('If-None-Match');
    const notModified =
      ifNoneMatch === '*' ||
      (ifNoneMatch?.split(',').some((tag) => tag.trim() === object.httpEtag) ??
        false);

    if (notModified) return new Response(null, { status: 304, headers });

    return new Response(object.body, { headers });
  });

  /**
   * GET /recent-changes?limit=20
   * Returns { changes } sorted newest-first.
   */
  app.get('/recent-changes', async (c) => {
    const limitRaw = c.req.query('limit');
    const parsedLimit = Number.parseInt(limitRaw ?? '20', 10);
    const limit = Number.isNaN(parsedLimit)
      ? 20
      : Math.min(Math.max(parsedLimit, 1), MAX_RECENT_CHANGES);

    const changes = await getRecentChanges(c.env.FILES);
    return c.json({ changes: changes.slice(0, limit) });
  });

  /**
   * GET /structure — Return subjects → pages map derived from the index.
   * Used by the SSG build to generate static paths dynamically.
   */
  app.get('/structure', async (c) => {
    const index = await getIndex(c.env.FILES);
    const structure: Record<string, string[]> = {};

    for (const [subject, value] of Object.entries(index)) {
      if (typeof value !== 'object' || value === null) continue;
      const branch = value as FileStructure;

      if (subject === 'admitere') {
        // admitere's "pages" are its direct children (e.g. fizica, info, mate)
        structure[subject] = Object.keys(branch).filter(
          (k) => typeof branch[k] === 'object' && branch[k] !== null,
        );
      } else if ('pages' in branch && typeof branch.pages === 'object') {
        structure[subject] = Object.keys(branch.pages as FileStructure);
      }
    }

    return c.json(structure);
  });

  /**
   * GET /index — Return the full index.
   * Authenticated: this exposes every object key in the bucket and nothing in
   * the site or the scraper reads it, so it stays a debug/migration endpoint.
   */
  app.get('/index', async (c) => {
    const authError = await enforceUploadAuth(c);
    if (authError) return authError;

    const index = await getIndex(c.env.FILES);
    return c.json(index);
  });
}
