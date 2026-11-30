import eslintPluginAstro from 'eslint-plugin-astro';
import tsParser from '@typescript-eslint/parser';

export default [
  {
    ignores: [
      '**/dist/**',
      '**/node_modules/**',
      '**/.astro/**',
      '**/.wrangler/**',
      '**/coverage/**',
    ],
  },
  ...eslintPluginAstro.configs.recommended,
  {
    // TypeScript and JSX used to be unlinted: only the Astro config ran, and it
    // matches `**/*.astro`. Parse them so the core rules apply as well.
    files: ['**/*.{ts,tsx,jsx}'],
    languageOptions: {
      parser: tsParser,
      parserOptions: {
        ecmaVersion: 'latest',
        sourceType: 'module',
        ecmaFeatures: { jsx: true },
      },
    },
    rules: {
      // TypeScript already reports undefined identifiers and unused values, and
      // core no-unused-vars cannot see type-only usage.
      'no-undef': 'off',
      'no-unused-vars': 'off',
      // A small core set that TypeScript does not flag on its own.
      'no-debugger': 'error',
      'no-dupe-keys': 'error',
      'no-duplicate-case': 'error',
      'no-unreachable': 'error',
      'no-unsafe-finally': 'error',
      eqeqeq: ['error', 'smart'],
    },
  },
];
