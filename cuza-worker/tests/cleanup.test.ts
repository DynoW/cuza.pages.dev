import test from 'node:test';
import assert from 'node:assert/strict';

import {
  listAllObjectKeys,
  pruneMissingIndexLeaves,
} from '../src/lib/cleanup.ts';
import type { CleanupStats } from '../src/types.ts';
import { createFakeBucket } from './fake-bucket.ts';

const emptyStats = (): CleanupStats => ({
  checkedLeaves: 0,
  keptLeaves: 0,
  removedLeaves: 0,
  removedBranches: 0,
  listedObjects: 0,
  listCalls: 0,
});

test('pruneMissingIndexLeaves drops leaves that no longer exist', () => {
  const stats = emptyStats();
  const tree = {
    fizica: {
      pages: {
        bac: {
          '2024': { 'a.pdf': 'a.pdf', 'b.pdf': 'b.pdf' },
        },
      },
    },
  };

  const pruned = pruneMissingIndexLeaves(tree, new Set(['a.pdf']), stats);

  assert.deepEqual(pruned, {
    fizica: { pages: { bac: { '2024': { 'a.pdf': 'a.pdf' } } } },
  });
  assert.equal(stats.checkedLeaves, 2);
  assert.equal(stats.keptLeaves, 1);
  assert.equal(stats.removedLeaves, 1);
  assert.equal(stats.removedBranches, 0);
});

test('pruneMissingIndexLeaves removes branches left empty', () => {
  const stats = emptyStats();

  const pruned = pruneMissingIndexLeaves(
    { mate: { pages: { bac: { '2023': { 'gone.pdf': 'gone.pdf' } } } } },
    new Set(),
    stats,
  );

  assert.equal(pruned, null);
  assert.equal(stats.removedLeaves, 1);
  // 2023 -> bac -> pages -> mate -> root all end up empty and are counted.
  assert.equal(stats.removedBranches, 5);
});

test('pruneMissingIndexLeaves keeps a leaf that still exists', () => {
  const stats = emptyStats();

  assert.equal(
    pruneMissingIndexLeaves('a.pdf', new Set(['a.pdf']), stats),
    'a.pdf',
  );
  assert.equal(stats.keptLeaves, 1);
});

test('listAllObjectKeys walks every page of the bucket', async () => {
  const { bucket } = createFakeBucket({
    objects: {
      'a.pdf': 'a',
      'b.pdf': 'b',
      'c.pdf': 'c',
      'd.pdf': 'd',
      'e.pdf': 'e',
    },
    pageSize: 2,
  });
  const stats = emptyStats();

  const keys = await listAllObjectKeys(bucket, stats);

  assert.equal(keys.size, 5);
  assert.equal(stats.listedObjects, 5);
  assert.equal(stats.listCalls, 3);
  assert.ok(keys.has('e.pdf'));
});
