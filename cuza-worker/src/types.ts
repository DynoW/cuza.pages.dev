// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

export type Bindings = {
  FILES: R2Bucket;
  UPLOAD_PASSWORD: string;
  DEPLOY_HOOK_URL: string;
  RATE_LIMITER: { limit(opts: { key: string }): Promise<{ success: boolean }> };
  AUTH_FAIL_LIMITER: {
    limit(opts: { key: string }): Promise<{ success: boolean }>;
  };
};

/**
 * Recursive file structure stored in R2 as index.json.
 * Leaves are string URLs (R2 keys), branches are nested objects.
 */
export interface FileStructure {
  [key: string]: FileStructure | string;
}

export interface RecentChange {
  key: string;
  filename: string;
  uploadedAt: string;
  source: 'form' | 'scraper';
  page?: string;
  year?: string;
}

export interface SeenUrlsState {
  urls: string[];
  updatedAt: string;
}

export interface CleanupStats {
  checkedLeaves: number;
  keptLeaves: number;
  removedLeaves: number;
  removedBranches: number;
  listedObjects: number;
  listCalls: number;
}
