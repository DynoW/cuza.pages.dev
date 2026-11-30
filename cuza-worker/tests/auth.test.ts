import test from 'node:test';
import assert from 'node:assert/strict';

import type { Context } from 'hono';
import type { Bindings } from '../src/types.ts';
import { enforceUploadAuth } from '../src/lib/auth.ts';

interface Harness {
  context: Context<{ Bindings: Bindings }>;
  failedKeys: string[];
}

function createContext(
  authorization: string | undefined,
  password: string,
): Harness {
  const failedKeys: string[] = [];

  const context = {
    req: {
      header: (name: string) => {
        if (name === 'Authorization') return authorization;
        if (name === 'CF-Connecting-IP') return '203.0.113.7';
        return undefined;
      },
    },
    env: {
      UPLOAD_PASSWORD: password,
      AUTH_FAIL_LIMITER: {
        limit: async ({ key }: { key: string }) => {
          failedKeys.push(key);
          return { success: true };
        },
      },
    },
    text: (body: string, status: number) => new Response(body, { status }),
  };

  return {
    context: context as unknown as Context<{ Bindings: Bindings }>,
    failedKeys,
  };
}

/** Mirrors the browser form and the Python scraper: UTF-8 bytes, then base64. */
function bearer(credentials: string): string {
  const bytes = new TextEncoder().encode(credentials);
  return `Bearer ${btoa(String.fromCharCode(...bytes))}`;
}

test('accepts the correct password', async () => {
  const { context } = createContext(bearer('admin:secret'), 'secret');

  assert.equal(await enforceUploadAuth(context), null);
});

test('accepts a password with non-ASCII characters', async () => {
  const password = 'parolă-șîț-ĂÂ';
  const { context } = createContext(bearer('admin:' + password), password);

  assert.equal(await enforceUploadAuth(context), null);
});

test('accepts a password that contains a colon', async () => {
  const password = 'a:b:c';
  const { context } = createContext(bearer('admin:' + password), password);

  assert.equal(await enforceUploadAuth(context), null);
});

test('rejects a wrong password and records the failed attempt', async () => {
  const { context, failedKeys } = createContext(bearer('admin:nope'), 'secret');

  const response = await enforceUploadAuth(context);

  assert.equal(response?.status, 401);
  assert.deepEqual(failedKeys, ['auth-fail:203.0.113.7']);
});

test('rejects a missing header', async () => {
  const { context } = createContext(undefined, 'secret');

  assert.equal((await enforceUploadAuth(context))?.status, 401);
});

test('rejects a non-bearer scheme', async () => {
  const { context } = createContext('Basic YWRtaW46c2VjcmV0', 'secret');

  assert.equal((await enforceUploadAuth(context))?.status, 401);
});

test('rejects a token that is not valid base64', async () => {
  const { context } = createContext('Bearer !!!not-base64!!!', 'secret');

  assert.equal((await enforceUploadAuth(context))?.status, 401);
});
