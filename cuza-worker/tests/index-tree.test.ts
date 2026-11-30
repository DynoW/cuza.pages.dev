import test from 'node:test';
import assert from 'node:assert/strict';

import {
  extractYears,
  getIndex,
  getSubtreeAsObject,
  putIndex,
  resolvePathSegments,
  setInIndex,
} from '../src/lib/index-tree.ts';
import { createFakeBucket } from './fake-bucket.ts';

test('resolvePathSegments maps a normal subject/page pair', () => {
  assert.deepEqual(resolvePathSegments('fizica', 'teoretic'), [
    'fizica',
    'pages',
    'teoretic',
  ]);
  assert.deepEqual(resolvePathSegments('Mate', 'BAC'), [
    'mate',
    'pages',
    'bac',
  ]);
});

test('resolvePathSegments special-cases admitere', () => {
  assert.deepEqual(resolvePathSegments('admitere', 'fizica'), [
    'admitere',
    'fizica',
    'admitere',
  ]);
  assert.deepEqual(resolvePathSegments('admitere', 'fizica/extra'), [
    'admitere',
    'fizica',
    'extra',
  ]);
});

test('resolvePathSegments treats the extra page as a subject branch', () => {
  assert.deepEqual(resolvePathSegments('fizica', 'extra'), ['fizica', 'extra']);
});

test('setInIndex creates the intermediate branches', () => {
  const index = {};

  setInIndex(index, 'fizica/pages/bac/2024/Model/a.pdf');

  assert.deepEqual(index, {
    fizica: {
      pages: {
        bac: {
          '2024': {
            Model: { 'a.pdf': 'fizica/pages/bac/2024/Model/a.pdf' },
          },
        },
      },
    },
  });
});

test('setInIndex replaces a leaf when a branch appears at the same key', () => {
  const index = { fizica: 'fizica/old.pdf' };

  setInIndex(index, 'fizica/pages/bac/a.pdf');

  assert.deepEqual(index, {
    fizica: { pages: { bac: { 'a.pdf': 'fizica/pages/bac/a.pdf' } } },
  });
});

test('getSubtreeAsObject returns the branch, or {} for leaves and misses', () => {
  const index = {
    fizica: { pages: { bac: { '2024': { 'a.pdf': 'a.pdf' } } } },
  };

  assert.deepEqual(getSubtreeAsObject(index, ['fizica', 'pages', 'bac']), {
    '2024': { 'a.pdf': 'a.pdf' },
  });
  assert.deepEqual(getSubtreeAsObject(index, ['fizica', 'nope']), {});
  assert.deepEqual(
    getSubtreeAsObject(index, ['fizica', 'pages', 'bac', '2024', 'a.pdf']),
    {},
  );
});

test('extractYears collects nested years, newest first, without duplicates', () => {
  const content = {
    '2009': { Model: { 'a.pdf': 'a.pdf' } },
    '2024': {
      Model: { 'b.pdf': 'b.pdf' },
      '2024': { 'c.pdf': 'c.pdf' },
    },
    other: { '2021': { 'd.pdf': 'd.pdf' } },
  };

  assert.deepEqual(extractYears(content), [2024, 2021, 2009]);
});

test('extractYears ignores keys that are not years', () => {
  assert.deepEqual(extractYears({ '2024': {}, Model: {}, teste: {} }), [2024]);
});

test('getIndex/putIndex round-trip through the bucket', async () => {
  const { bucket } = createFakeBucket();

  assert.deepEqual(await getIndex(bucket), {});

  await putIndex(bucket, { fizica: { 'a.pdf': 'fizica/a.pdf' } });

  assert.deepEqual(await getIndex(bucket), {
    fizica: { 'a.pdf': 'fizica/a.pdf' },
  });
});
