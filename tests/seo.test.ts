import test from 'node:test';
import assert from 'node:assert/strict';

import {
  getBreadcrumbs,
  getCollectionJsonLd,
  getPageMeta,
  getPageTitle,
} from '../src/config/seo.ts';

const HOME = 'https://cuza.pages.dev';

test('home page metadata points at the site root', () => {
  const meta = getPageMeta('fizica', 'teoretic');

  assert.equal(meta.canonicalUrl, HOME);
  assert.equal(meta.ogImage, `${HOME}/open-graph/index.png`);
  assert.equal(meta.title, 'Fizică – Variante și bareme');
});

test('bac metadata uses the subject label and a per-page social card', () => {
  const meta = getPageMeta('mate', 'bac');

  assert.equal(meta.canonicalUrl, `${HOME}/mate/bac`);
  assert.equal(meta.ogImage, `${HOME}/open-graph/mate/bac.png`);
  assert.equal(meta.title, 'Matematică BAC – Subiecte și bareme');
  assert.equal(meta.heading, 'Matematică');
});

test('admitere metadata uses the admission wording', () => {
  const meta = getPageMeta('admitere', 'fizica');

  assert.equal(meta.canonicalUrl, `${HOME}/admitere/fizica`);
  assert.equal(meta.title, 'Admitere UPB Fizică – Subiecte și rezolvări');
});

test('other pages get the generic subject/page wording', () => {
  const meta = getPageMeta('romana', 'real');

  assert.equal(meta.title, 'Română Real – Subiecte și bareme');
  assert.equal(meta.heading, 'Română Real');
});

test('getPageTitle appends the site suffix', () => {
  assert.equal(getPageTitle('Matematică'), 'Matematică | CuzaPages');
});

test('breadcrumbs for the home page are a single crumb', () => {
  assert.deepEqual(getBreadcrumbs('fizica', 'teoretic'), [
    { name: 'Acasă', url: HOME },
  ]);
});

test('breadcrumbs collapse the BAC page into its subject', () => {
  assert.deepEqual(getBreadcrumbs('mate', 'bac'), [
    { name: 'Acasă', url: HOME },
    { name: 'Matematică', url: `${HOME}/mate/bac` },
  ]);
});

test('breadcrumbs keep both labels for other pages', () => {
  assert.deepEqual(getBreadcrumbs('mate', 'mate-info'), [
    { name: 'Acasă', url: HOME },
    { name: 'Matematică - Mate info', url: `${HOME}/mate/mate-info` },
  ]);
});

test('collection JSON-LD describes the exam being collected', () => {
  const bac = getCollectionJsonLd('mate', 'bac');
  assert.deepEqual(bac?.about, { '@type': 'Thing', name: 'Bacalaureat' });

  const admitere = getCollectionJsonLd('admitere', 'mate');
  assert.deepEqual(admitere?.about, { '@type': 'Thing', name: 'Admitere UPB' });

  const other = getCollectionJsonLd('romana', 'real');
  assert.deepEqual(other?.about, { '@type': 'Thing', name: 'Română' });
});

test('collection JSON-LD needs both subject and page', () => {
  assert.equal(getCollectionJsonLd('', 'bac'), null);
  assert.equal(getCollectionJsonLd('mate', ''), null);
});
