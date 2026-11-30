import test from 'node:test';
import assert from 'node:assert/strict';

import {
  getSeenUrls,
  normalizeSeenUrls,
  putSeenUrls,
} from '../src/lib/state.ts';
import { createFakeBucket } from './fake-bucket.ts';

test('normalizeSeenUrls prefers HTTPS for the same archive', () => {
  assert.deepEqual(
    normalizeSeenUrls([
      'http://subiecte.edu.ro/a.zip',
      'https://subiecte.edu.ro/a.zip',
    ]),
    ['https://subiecte.edu.ro/a.zip'],
  );
});

test('normalizeSeenUrls treats a trailing slash as the same archive', () => {
  assert.deepEqual(
    normalizeSeenUrls([
      'https://subiecte.edu.ro/a.zip/',
      'https://subiecte.edu.ro/a.zip',
    ]),
    ['https://subiecte.edu.ro/a.zip/'],
  );
});

test('normalizeSeenUrls keeps first-seen order', () => {
  assert.deepEqual(
    normalizeSeenUrls(['https://a.ro/1.zip', 'https://b.ro/2.zip']),
    ['https://a.ro/1.zip', 'https://b.ro/2.zip'],
  );
});

test('normalizeSeenUrls accepts an empty list', () => {
  assert.deepEqual(normalizeSeenUrls([]), []);
});

test('normalizeSeenUrls rejects malformed payloads', () => {
  assert.equal(normalizeSeenUrls('not an array'), null);
  assert.equal(normalizeSeenUrls([42]), null);
  assert.equal(normalizeSeenUrls(['ftp://a.ro/x.zip']), null);
  assert.equal(normalizeSeenUrls(['']), null);
  assert.equal(normalizeSeenUrls([`https://a.ro/${'x'.repeat(4096)}`]), null);
});

test('seen-URL state round-trips through the bucket', async () => {
  const { bucket } = createFakeBucket();

  assert.deepEqual(await getSeenUrls(bucket), { urls: [], updatedAt: '' });

  const written = await putSeenUrls(bucket, ['https://a.ro/1.zip']);
  assert.deepEqual(written.urls, ['https://a.ro/1.zip']);
  assert.equal(typeof written.updatedAt, 'string');

  const read = await getSeenUrls(bucket);
  assert.deepEqual(read.urls, ['https://a.ro/1.zip']);
});

test('getSeenUrls tolerates a corrupt state object', async () => {
  const { bucket } = createFakeBucket({
    objects: { 'state/seen-urls.json': '{"urls":["nope"]}' },
  });

  assert.deepEqual(await getSeenUrls(bucket), { urls: [], updatedAt: '' });
});
