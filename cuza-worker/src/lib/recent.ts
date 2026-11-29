// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

import type { RecentChange } from '../types';

const RECENT_CHANGES_KEY = 'recent-changes.json';
export const MAX_RECENT_CHANGES = 100;

export async function getRecentChanges(
  bucket: R2Bucket,
): Promise<RecentChange[]> {
  const obj = await bucket.get(RECENT_CHANGES_KEY);
  if (!obj) return [];

  try {
    const parsed = await obj.json<unknown>();
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((item): item is RecentChange => {
      if (!item || typeof item !== 'object') return false;
      const entry = item as Partial<RecentChange>;
      return (
        typeof entry.key === 'string' &&
        typeof entry.filename === 'string' &&
        typeof entry.uploadedAt === 'string' &&
        (entry.source === 'form' || entry.source === 'scraper')
      );
    });
  } catch {
    return [];
  }
}

export async function appendRecentChanges(
  bucket: R2Bucket,
  changes: RecentChange[],
): Promise<void> {
  const current = await getRecentChanges(bucket);
  const next = [...changes, ...current].slice(0, MAX_RECENT_CHANGES);
  await bucket.put(RECENT_CHANGES_KEY, JSON.stringify(next, null, 2), {
    httpMetadata: { contentType: 'application/json' },
  });
}

export async function appendRecentChange(
  bucket: R2Bucket,
  change: RecentChange,
): Promise<void> {
  await appendRecentChanges(bucket, [change]);
}
