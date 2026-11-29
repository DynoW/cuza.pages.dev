// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

import type { Context } from 'hono';
import type { Bindings } from '../types';

function isValidBearerAuth(authHeader: string, password: string): boolean {
  const [scheme, token] = authHeader.split(' ');
  if (!scheme || scheme.toLowerCase() !== 'bearer' || !token) return false;
  try {
    const [, pwd] = atob(token).split(':');
    return pwd === password;
  } catch {
    return false;
  }
}

function getClientIp(c: Context<{ Bindings: Bindings }>): string {
  return c.req.header('CF-Connecting-IP') ?? 'unknown';
}

export async function enforceUploadAuth(
  c: Context<{ Bindings: Bindings }>,
): Promise<Response | null> {
  const authHeader = c.req.header('Authorization');
  if (authHeader && isValidBearerAuth(authHeader, c.env.UPLOAD_PASSWORD)) {
    return null;
  }

  // Track only failed auth attempts with a dedicated limiter key.
  const ip = getClientIp(c);
  const { success } = await c.env.AUTH_FAIL_LIMITER.limit({
    key: `auth-fail:${ip}`,
  });

  if (!success) {
    return c.text(
      'Prea multe încercări eșuate. Încearcă din nou în 1 minut.',
      429,
    );
  }

  return c.text('Neautorizat', 401);
}
