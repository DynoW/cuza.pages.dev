import test from 'node:test';
import assert from 'node:assert/strict';

import { validateFormData } from '../src/lib/upload.ts';

const PDF_BODY = '%PDF-1.7\n% mock pdf\n';

function buildForm(entries: Record<string, string | File>): FormData {
  const data = new FormData();
  for (const [key, value] of Object.entries(entries)) {
    data.set(key, value);
  }
  return data;
}

function pdfFile(type = 'application/pdf', prefix = ''): File {
  return new File([prefix + PDF_BODY], 'subject.pdf', { type });
}

function bacForm(file: File, overrides: Record<string, string> = {}): FormData {
  return buildForm({
    page: 'bac',
    year: '2026',
    type2: 'var',
    title: 'Sesiunea-I',
    variant: '03',
    file,
    ...overrides,
  });
}

test('accepts a real PDF even when the browser reports a generic MIME type', async () => {
  assert.equal(
    await validateFormData(bacForm(pdfFile('application/octet-stream'))),
    null,
  );
});

test('rejects a non-PDF that claims to be application/pdf', async () => {
  const fake = new File(['<html>not a pdf</html>'], 'fake.pdf', {
    type: 'application/pdf',
  });

  assert.equal(
    await validateFormData(bacForm(fake)),
    'Fișierul trebuie să fie PDF',
  );
});

test('accepts a PDF header that is not at byte zero', async () => {
  assert.equal(
    await validateFormData(bacForm(pdfFile('application/pdf', '\n\n'))),
    null,
  );
});

test('rejects a file that is only the right size but not a PDF', async () => {
  const empty = new File([new Uint8Array(64)], 'empty.pdf', {
    type: 'application/pdf',
  });

  assert.equal(
    await validateFormData(bacForm(empty)),
    'Fișierul trebuie să fie PDF',
  );
});

test('rejects a file over 20 MB before sniffing it', async () => {
  const huge = new File([new Uint8Array(20 * 1024 * 1024 + 1)], 'huge.pdf', {
    type: 'application/pdf',
  });

  assert.equal(
    await validateFormData(bacForm(huge)),
    'Fișierul depășește limita de 20 MB',
  );
});

test('requires the mandatory fields', async () => {
  assert.equal(
    await validateFormData(buildForm({})),
    'Câmpuri obligatorii lipsă',
  );
});

test('rejects a text field masquerading as the file part', async () => {
  assert.equal(
    await validateFormData(bacForm('not a file' as unknown as File)),
    'Fișierul trebuie să fie PDF',
  );
});

test('validates page, year and type2', async () => {
  const file = pdfFile();

  assert.equal(
    await validateFormData(bacForm(file, { page: 'nope' })),
    'Pagină invalidă',
  );
  assert.equal(
    await validateFormData(bacForm(file, { year: '1907' })),
    'An invalid (format așteptat: 20XX)',
  );
  assert.equal(
    await validateFormData(bacForm(file, { type2: 'altceva' })),
    'Tip variantă/barem invalid',
  );
});

test('requires a known BAC title', async () => {
  assert.equal(
    await validateFormData(bacForm(pdfFile(), { title: '' })),
    'Lipsă tip sau tip invalid',
  );
});

test('requires a variant only for the session titles', async () => {
  assert.equal(
    await validateFormData(bacForm(pdfFile(), { variant: '' })),
    'Lipsă variantă sau variantă invalidă (01-10)',
  );

  assert.equal(
    await validateFormData(bacForm(pdfFile(), { title: 'Model', variant: '' })),
    null,
  );
});

test('validates the simulation fields', async () => {
  const file = pdfFile();
  const simForm = (overrides: Record<string, string> = {}) =>
    buildForm({ page: 'sim', year: '2026', type2: 'bar', file, ...overrides });

  assert.equal(
    await validateFormData(simForm({ simulation: '' })),
    'Lipsă tip simulare',
  );
  assert.equal(
    await validateFormData(simForm({ simulation: 'olimpiada' })),
    'Tip de simulare invalid',
  );
  assert.equal(
    await validateFormData(simForm({ simulation: 'judetene' })),
    'Lipsă județ pentru simulare județeană',
  );
  assert.equal(
    await validateFormData(simForm({ simulation: 'locale' })),
    'Lipsă localitate pentru simulare locală',
  );
  assert.equal(
    await validateFormData(simForm({ simulation: 'judetene', county: 'Cluj' })),
    null,
  );
});
