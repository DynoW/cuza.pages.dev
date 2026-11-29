// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

import type { FileStructure } from '../types';

const INDEX_KEY = 'index.json';

export async function getIndex(bucket: R2Bucket): Promise<FileStructure> {
  const obj = await bucket.get(INDEX_KEY);
  if (!obj) return {};
  return obj.json<FileStructure>();
}

export async function putIndex(
  bucket: R2Bucket,
  index: FileStructure,
): Promise<void> {
  await bucket.put(INDEX_KEY, JSON.stringify(index, null, 2), {
    httpMetadata: { contentType: 'application/json' },
  });
}

/**
 * Navigate into the index to a specific path like "fizica/pages/bac".
 */
function getSubtree(
  index: FileStructure,
  segments: string[],
): FileStructure | string | null {
  let current: FileStructure | string = index;
  for (const seg of segments) {
    if (typeof current === 'string' || current === null) return null;
    if (!(seg in current)) return null;
    current = current[seg];
  }
  return current;
}

/**
 * Get a subtree as an object, returning {} if the path doesn't exist or is a leaf.
 */
export function getSubtreeAsObject(
  index: FileStructure,
  segments: string[],
): FileStructure {
  const subtree = getSubtree(index, segments);
  return subtree !== null && typeof subtree !== 'string' ? subtree : {};
}

/**
 * Set a value at a nested path, creating intermediate objects as needed.
 */
export function setInIndex(index: FileStructure, key: string): void {
  const segments = key.split('/');
  let current = index;
  for (let i = 0; i < segments.length - 1; i++) {
    const seg = segments[i];
    if (!(seg in current) || typeof current[seg] === 'string') {
      current[seg] = {};
    }
    current = current[seg] as FileStructure;
  }
  current[segments[segments.length - 1]] = key;
}

/**
 * Resolve (subject, page) to the correct index path segments.
 */
export function resolvePathSegments(subject: string, page: string): string[] {
  const subjectLower = subject.toLowerCase();
  const pageLower = page.toLowerCase();

  if (subjectLower === 'admitere') {
    if (pageLower.includes('/extra')) {
      const subsubject = pageLower.replace('/extra', '');
      return ['admitere', subsubject, 'extra'];
    }
    return ['admitere', pageLower, 'admitere'];
  }

  if (pageLower === 'extra') {
    return [subjectLower, 'extra'];
  }

  return [subjectLower, 'pages', pageLower];
}

/**
 * Extract year keys from a FileStructure.
 */
export function extractYears(structure: FileStructure): number[] {
  const years = new Set<number>();
  const traverse = (obj: FileStructure) => {
    for (const [key, value] of Object.entries(obj)) {
      if (/^20\d{2}$/.test(key)) years.add(parseInt(key, 10));
      if (typeof value === 'object' && value !== null)
        traverse(value as FileStructure);
    }
  };
  traverse(structure);
  return [...years].sort((a, b) => b - a);
}
