// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

import type { Hono } from 'hono';
import type {
  Bindings,
  CleanupStats,
  FileStructure,
  RecentChange,
} from '../types';
import { enforceUploadAuth } from '../lib/auth';
import { listAllObjectKeys, pruneMissingIndexLeaves } from '../lib/cleanup';
import { triggerDeploy } from '../lib/deploy';
import { getIndex, putIndex, setInIndex } from '../lib/index-tree';
import { appendRecentChange, appendRecentChanges } from '../lib/recent';
import { generateUploadPath, validateFormData } from '../lib/upload';

export function registerUploadRoutes(app: Hono<{ Bindings: Bindings }>): void {
  /**
   * POST /upload — Upload a single PDF to R2 (from the web form).
   */
  app.post('/upload', async (c) => {
    const authError = await enforceUploadAuth(c);
    if (authError) {
      return authError;
    }

    const contentType = c.req.header('Content-Type') || '';
    if (!contentType.includes('multipart/form-data'))
      return c.text('Tip de conținut neacceptat', 415);

    let formData: FormData;
    try {
      formData = await c.req.raw.formData();
    } catch {
      return c.text('Eroare la citirea datelor', 400);
    }

    const validationError = await validateFormData(formData);
    if (validationError) return c.text(validationError, 400);

    const page = formData.get('page') as string;
    const year = formData.get('year') as string;
    const title = formData.get('title') as string | null;
    const variant = formData.get('variant') as string | null;
    const reserveRaw = formData.get('reserve') as string | null;
    const reserve = reserveRaw === 'on' || reserveRaw === 'true';
    const simulation = formData.get('simulation') as string | null;
    const county = formData.get('county') as string | null;
    const local = formData.get('local') as string | null;
    const type2 = formData.get('type2') as string;
    const overwriteRaw = formData.get('overwrite') as string | null;
    const overwrite = overwriteRaw === 'on' || overwriteRaw === 'true';
    const file = formData.get('file') as unknown as File;

    const { r2Key } = generateUploadPath({
      page,
      year,
      title,
      variant,
      reserve,
      simulation,
      county,
      local,
      type2,
    });

    if (!overwrite) {
      const existing = await c.env.FILES.head(r2Key);
      if (existing) {
        return c.text(`Fișierul există deja: ${r2Key.split('/').at(-1)}`, 409);
      }
    }

    await c.env.FILES.put(r2Key, file, {
      httpMetadata: { contentType: 'application/pdf' },
    });

    const index = await getIndex(c.env.FILES);
    setInIndex(index, r2Key);
    await putIndex(c.env.FILES, index);

    await appendRecentChange(c.env.FILES, {
      key: r2Key,
      filename: r2Key.split('/').at(-1) ?? r2Key,
      uploadedAt: new Date().toISOString(),
      source: 'form',
      page,
      year,
    });

    await triggerDeploy(c.env.DEPLOY_HOOK_URL);
    return c.text(`Fișier încărcat cu succes: ${r2Key.split('/').at(-1)}`, 200);
  });

  /**
   * POST /upload-batch — Batch upload from the scraper.
   * Accepts multipart with: password, key (R2 path), file (PDF blob).
   * (can be repeated key/file pairs)
   */
  app.post('/upload-batch', async (c) => {
    const authError = await enforceUploadAuth(c);
    if (authError) return authError;

    const contentType = c.req.header('Content-Type') || '';
    if (!contentType.includes('multipart/form-data'))
      return c.text('Unsupported content type', 415);

    let formData: FormData;
    try {
      formData = await c.req.raw.formData();
    } catch {
      return c.text('Failed to parse form data', 400);
    }

    const keys = formData.getAll('key') as string[];
    const files = formData.getAll('file') as unknown as File[];

    if (keys.length === 0) return c.text('No files provided', 400);
    if (keys.length !== files.length)
      return c.text('Mismatched keys and files count', 400);

    for (const key of keys) {
      if (!key) return c.text('Empty key in batch', 400);
      if (key.includes('..') || key.startsWith('/'))
        return c.text(`Invalid key: ${key}`, 400);
    }

    // Read the index exactly once
    const index = await getIndex(c.env.FILES);
    const changes: RecentChange[] = [];

    for (let i = 0; i < keys.length; i++) {
      const key = keys[i];
      const file = files[i];

      await c.env.FILES.put(key, file, {
        httpMetadata: { contentType: 'application/pdf' },
      });

      setInIndex(index, key);

      changes.push({
        key,
        filename: key.split('/').at(-1) ?? key,
        uploadedAt: new Date().toISOString(),
        source: 'scraper' as const,
      });
    }

    // Write the index exactly once
    await putIndex(c.env.FILES, index);

    // Append all recent changes
    await appendRecentChanges(c.env.FILES, changes);

    return c.json({ success: true, count: keys.length });
  });

  /**
   * POST /trigger-deploy — Trigger a Cloudflare Pages deploy hook.
   * Called by the scraper after all files have been uploaded.
   */
  app.post('/trigger-deploy', async (c) => {
    const authError = await enforceUploadAuth(c);
    if (authError) return authError;

    const deployed = await triggerDeploy(c.env.DEPLOY_HOOK_URL);
    if (!deployed) {
      return c.json(
        { success: false, error: 'Cloudflare Pages deploy hook failed' },
        502,
      );
    }

    return c.json({ success: true });
  });

  /**
   * POST /cleanup-index?dryRun=true|false
   * Remove stale index leaves that no longer exist as R2 objects.
   */
  app.post('/cleanup-index', async (c) => {
    const authError = await enforceUploadAuth(c);
    if (authError) return authError;

    const dryRun = c.req.query('dryRun') === 'true';
    const index = await getIndex(c.env.FILES);
    const stats: CleanupStats = {
      checkedLeaves: 0,
      keptLeaves: 0,
      removedLeaves: 0,
      removedBranches: 0,
      listedObjects: 0,
      listCalls: 0,
    };

    const existingKeys = await listAllObjectKeys(c.env.FILES, stats);
    const pruned = pruneMissingIndexLeaves(index, existingKeys, stats);
    const cleanedIndex =
      pruned && typeof pruned === 'object' ? (pruned as FileStructure) : {};

    if (!dryRun) {
      await putIndex(c.env.FILES, cleanedIndex);
    }

    return c.json({
      success: true,
      dryRun,
      stats,
      subjects: Object.keys(cleanedIndex),
    });
  });
}
