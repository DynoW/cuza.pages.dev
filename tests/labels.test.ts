import test from 'node:test';
import assert from 'node:assert/strict';

import {
  formatFileName,
  formatSlugLabel,
  getDisplayName,
  getFolderDisplayName,
  getFolderPriority,
} from '../src/config/labels.ts';

test('getDisplayName uses the curated subject and page labels', () => {
  assert.equal(getDisplayName('fizica'), 'Fizică');
  assert.equal(getDisplayName('romana'), 'Română');
  assert.equal(getDisplayName('mate-info-c'), 'Mate-Info (C)');
});

test('getDisplayName falls back to a capitalised slug', () => {
  assert.equal(getDisplayName('necunoscut'), 'Necunoscut');
});

test('formatSlugLabel turns separators into spaces', () => {
  assert.equal(formatSlugLabel('mate-info'), 'Mate info');
  assert.equal(formatSlugLabel('simulare'), 'Simulare');
});

test('getFolderDisplayName prefers the folder table, then the slug', () => {
  // Underscore keys are the ones the table is written for.
  assert.equal(getFolderDisplayName('simulare_judetene'), 'Simulări Județene');
  // Real index keys are hyphenated and fall through to formatSlugLabel.
  assert.equal(getFolderDisplayName('Sesiunea-I'), 'Sesiunea I');
});

test('getFolderPriority orders exam folders predictably', () => {
  assert.equal(getFolderPriority('Sesiunea-II-rezerva'), 2);
  assert.equal(getFolderPriority('Sesiunea-II'), 3);
  assert.equal(getFolderPriority('Sesiunea-I'), 5);
  assert.equal(getFolderPriority('Sesiunea-speciala'), 6);
  assert.equal(getFolderPriority('Model'), 11);
  assert.equal(getFolderPriority('anorganica'), 100);

  const ordered = [
    'Sesiunea-speciala',
    'Model',
    'Sesiunea-II',
    'Sesiunea-II-rezerva',
  ].sort((a, b) => getFolderPriority(a) - getFolderPriority(b));

  assert.deepEqual(ordered, [
    'Sesiunea-II-rezerva',
    'Sesiunea-II',
    'Sesiunea-speciala',
    'Model',
  ]);
});

test('formatFileName renders the county simulation shape', () => {
  assert.equal(
    formatFileName('E_d_fizica_Cluj_2024_var.pdf'),
    'Cluj - Varianta',
  );
  assert.equal(
    formatFileName('E_d_fizica_Bistrița-Năsăud_2024_bar.pdf'),
    'Bistrița-Năsăud - Barem',
  );
});

test('formatFileName falls back to the bare variant suffix', () => {
  // Archived BAC files embed the profile, so the county branch cannot match and
  // the generic rule only keeps the variant number.
  assert.equal(
    formatFileName('E_d_fizica_teoretic_vocational_2009_var_01.pdf'),
    'Varianta 01',
  );
});

test('formatFileName hides the model/simulare suffix', () => {
  assert.equal(
    formatFileName('E_d_fizica_teoretic_2010_var_model.pdf'),
    'Varianta',
  );
});

test('formatFileName labels answer sheets as bareme', () => {
  assert.equal(formatFileName('E_d_bio_2024_var_02_rasp.pdf'), 'Barem 02');
});

test('formatFileName handles the Hulubei and Test shapes', () => {
  assert.equal(
    formatFileName('H_Hulubei_regionala_bucuresti_2021_var.pdf'),
    'H Hulubei regionala bucuresti - Varianta',
  );
  assert.equal(formatFileName('_Test_03.pdf'), 'Test 03');
});

test('formatFileName returns unknown filenames untouched', () => {
  assert.equal(formatFileName('citire.pdf'), 'citire.pdf');
});
