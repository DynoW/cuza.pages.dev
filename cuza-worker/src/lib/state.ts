// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

import type { SeenUrlsState } from '../types';

const SEEN_URLS_KEY = 'state/seen-urls.json';
const MAX_SEEN_URLS = 100_000;
const MAX_SEEN_URL_LENGTH = 2048;

/**
 * Canonical seen-URL keys ignore the scheme so an HTTP/HTTPS switch on the
 * source site does not re-upload the same archive.
 */
function seenUrlKey(url: string): string {
  return url.replace(/^https?:\/\//i, '').replace(/\/+$/, '');
}

/**
 * Validate and deduplicate a seen-URL payload. Returns null for any invalid
 * entry rather than silently dropping state.
 */
export function normalizeSeenUrls(input: unknown): string[] | null {
  if (!Array.isArray(input) || input.length > MAX_SEEN_URLS) return null;

  const canonical = new Map<string, string>();
  for (const value of input) {
    if (typeof value !== 'string') return null;
    const url = value.trim();
    if (!url || url.length > MAX_SEEN_URL_LENGTH) return null;
    if (!/^https?:\/\//i.test(url)) return null;

    const key = seenUrlKey(url);
    const current = canonical.get(key);
    if (
      !current ||
      (url.startsWith('https://') && !current.startsWith('https://'))
    ) {
      canonical.set(key, url);
    }
  }

  return [...canonical.values()];
}

export async function getSeenUrls(bucket: R2Bucket): Promise<SeenUrlsState> {
  const obj = await bucket.get(SEEN_URLS_KEY);
  if (!obj) return { urls: [], updatedAt: '' };

  try {
    const parsed = await obj.json<unknown>();
    const raw = Array.isArray(parsed)
      ? parsed
      : (parsed as { urls?: unknown } | null)?.urls;
    const urls = normalizeSeenUrls(raw);
    if (!urls) return { urls: [], updatedAt: '' };

    const updatedAt = Array.isArray(parsed)
      ? ''
      : String((parsed as { updatedAt?: unknown }).updatedAt ?? '');
    return { urls, updatedAt };
  } catch {
    return { urls: [], updatedAt: '' };
  }
}

export async function putSeenUrls(
  bucket: R2Bucket,
  urls: string[],
): Promise<SeenUrlsState> {
  const state: SeenUrlsState = {
    urls,
    updatedAt: new Date().toISOString(),
  };
  await bucket.put(SEEN_URLS_KEY, JSON.stringify(state, null, 2), {
    httpMetadata: { contentType: 'application/json' },
  });
  return state;
}
