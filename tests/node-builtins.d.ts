// Minimal ambient types for the Node built-ins used by the unit tests.
// The repo intentionally does not depend on @types/node; these declarations
// describe only the two modules the tests import and are erased at runtime.

declare module 'node:test' {
  export default function test(
    name: string,
    fn: () => void | Promise<void>,
  ): void;
}

declare module 'node:assert/strict' {
  interface Assert {
    equal(actual: unknown, expected: unknown, message?: string): void;
    deepEqual(actual: unknown, expected: unknown, message?: string): void;
    notEqual(actual: unknown, expected: unknown, message?: string): void;
    ok(value: unknown, message?: string): void;
    throws(fn: () => unknown, message?: string): void;
    match(value: string, regexp: RegExp, message?: string): void;
  }

  const assert: Assert;
  export default assert;
}
