// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

/**
 * Trigger the Cloudflare Pages deploy hook.
 *
 * Returns true when the hook is not configured (nothing to do) or when it
 * accepted the build. Returns false when the hook rejected the request, so
 * callers can surface a real failure instead of silently skipping a deploy.
 */
export async function triggerDeploy(
  hookUrl: string | undefined,
): Promise<boolean> {
  if (!hookUrl) {
    console.warn('DEPLOY_HOOK_URL is not configured; skipping Pages deploy.');
    return true;
  }

  const formData = new FormData();
  formData.append('branch', 'main');

  try {
    const response = await fetch(hookUrl, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      console.error(
        `Deploy hook failed with ${response.status}: ${await response.text()}`,
      );
      return false;
    }

    return true;
  } catch (error) {
    console.error('Deploy hook request failed:', error);
    return false;
  }
}
