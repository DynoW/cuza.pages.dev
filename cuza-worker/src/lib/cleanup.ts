// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

import type { CleanupStats, FileStructure } from '../types';

export async function listAllObjectKeys(
  bucket: R2Bucket,
  stats: CleanupStats,
): Promise<Set<string>> {
  const keys = new Set<string>();
  let cursor: string | undefined;

  while (true) {
    const listed = await bucket.list(cursor ? { cursor } : undefined);
    stats.listCalls += 1;
    stats.listedObjects += listed.objects.length;

    for (const object of listed.objects) {
      keys.add(object.key);
    }

    if (!listed.truncated || !listed.cursor) break;
    cursor = listed.cursor;
  }

  return keys;
}

export function pruneMissingIndexLeaves(
  node: FileStructure | string,
  existingKeys: Set<string>,
  stats: CleanupStats,
): FileStructure | string | null {
  if (typeof node === 'string') {
    stats.checkedLeaves += 1;
    if (existingKeys.has(node)) {
      stats.keptLeaves += 1;
      return node;
    }
    stats.removedLeaves += 1;
    return null;
  }

  const cleaned: FileStructure = {};
  for (const [key, value] of Object.entries(node)) {
    const pruned = pruneMissingIndexLeaves(value, existingKeys, stats);
    if (pruned !== null) {
      cleaned[key] = pruned;
    }
  }

  if (Object.keys(cleaned).length === 0) {
    stats.removedBranches += 1;
    return null;
  }

  return cleaned;
}
