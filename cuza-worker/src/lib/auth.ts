// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

import type { Context } from 'hono';
import type { Bindings } from '../types';

/**
 * Decode the base64 payload as UTF-8.
 *
 * `atob` returns a binary string, so a password with non-ASCII characters used
 * to be compared byte-for-byte against the secret and never matched. Both
 * clients send UTF-8 bytes (the browser via TextEncoder, the scraper via
 * `str.encode("utf-8")`), so decoding the same way makes any password work.
 */
function decodeBase64Utf8(token: string): string {
  const binary = atob(token);
  const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}

function isValidBearerAuth(authHeader: string, password: string): boolean {
  const [scheme, token] = authHeader.split(' ');
  if (!scheme || scheme.toLowerCase() !== 'bearer' || !token) return false;
  try {
    const decoded = decodeBase64Utf8(token);
    // Split on the first colon only, so a password may contain ':'.
    const separator = decoded.indexOf(':');
    if (separator === -1) return false;
    return decoded.slice(separator + 1) === password;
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
