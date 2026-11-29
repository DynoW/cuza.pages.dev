// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev

const VALID_PAGES = new Set(['bac', 'sim']);
const VALID_SIMULATIONS = new Set(['judetene', 'locale']);
const VALID_TYPE2 = new Set(['var', 'bar']);
const VALID_VARIANTS = new Set([
  '01',
  '02',
  '03',
  '04',
  '05',
  '06',
  '07',
  '08',
  '09',
  '10',
]);
const VARIANT_REQUIRED_TITLES = new Set([
  'Sesiunea-I',
  'Sesiunea-II',
  'Sesiunea-speciala',
]);
const BAC_TITLES = [
  'Model',
  'Simulare',
  'Sesiunea-I',
  'Sesiunea-II',
  'Sesiunea-speciala',
] as const;
const YEAR_RE = /^20[1-3]\d$/;
const MAX_FILE_BYTES = 20 * 1024 * 1024; // 20 MB

/**
 * Validate the multipart form data sent to /upload.
 * Returns a Romanian error message, or null on success.
 */
export function validateFormData(formData: FormData): string | null {
  const page = formData.get('page') as string | null;
  const year = formData.get('year') as string | null;
  const type2 = formData.get('type2') as string | null;
  const file = formData.get('file') as unknown as File | null;

  if (!page || !year || !type2 || !file) {
    return 'Câmpuri obligatorii lipsă';
  }

  if (!VALID_PAGES.has(page)) {
    return 'Pagină invalidă';
  }
  if (!YEAR_RE.test(year)) {
    return 'An invalid (format așteptat: 20XX)';
  }
  if (!VALID_TYPE2.has(type2)) {
    return 'Tip variantă/barem invalid';
  }
  if (file.type !== 'application/pdf') {
    return 'Fișierul trebuie să fie PDF';
  }
  if (file.size > MAX_FILE_BYTES) {
    return 'Fișierul depășește limita de 20 MB';
  }

  if (page === 'bac') {
    const title = formData.get('title') as string | null;
    if (!title || !(BAC_TITLES as readonly string[]).includes(title)) {
      return 'Lipsă tip sau tip invalid';
    }
    if (VARIANT_REQUIRED_TITLES.has(title)) {
      const variant = formData.get('variant') as string | null;
      if (!variant || !VALID_VARIANTS.has(variant)) {
        return 'Lipsă variantă sau variantă invalidă (01-10)';
      }
    }
  }
  if (page === 'sim') {
    const simulation = formData.get('simulation') as string | null;
    if (!simulation) return 'Lipsă tip simulare';
    if (!VALID_SIMULATIONS.has(simulation)) return 'Tip de simulare invalid';
    if (simulation === 'judetene' && !formData.get('county'))
      return 'Lipsă județ pentru simulare județeană';
    if (simulation === 'locale' && !formData.get('local'))
      return 'Lipsă localitate pentru simulare locală';
  }

  return null;
}

const sanitizePathSegment = (s: string | null | undefined): string =>
  (s ?? '')
    .replace(/[^a-zA-Z0-9_\-ăîșțâĂÎȘȚÂ ]/g, '')
    .trim()
    .replace(/\s+/g, '_');

export interface UploadPathData {
  page: string;
  year: string;
  title: string | null;
  variant: string | null;
  type2: string;
  reserve: boolean;
  simulation: string | null;
  county: string | null;
  local: string | null;
}

export function generateUploadPath(data: UploadPathData): { r2Key: string } {
  const { page, year, variant, simulation, reserve, type2 } = data;
  const title = sanitizePathSegment(data.title);
  const county = sanitizePathSegment(data.county);
  const local = sanitizePathSegment(data.local);

  if (page === 'bac') {
    const folderName = reserve ? `${title}-rezerva` : title;
    const varSuffix = variant ? `_${variant}` : `_${title.toLowerCase()}`;
    return {
      r2Key: `fizica/pages/teoretic/${year}/${folderName}/E_d_fizica_teoretic_vocational_${year}_${type2}${varSuffix}.pdf`,
    };
  }
  const location = simulation === 'judetene' ? county : local;
  return {
    r2Key: `fizica/pages/teoretic/simulari-judetene/${year}/E_d_fizica_${location}_${year}_${type2}.pdf`,
  };
}
