// In-memory stand-in for the R2 binding. Only the surface that src/lib touches
// is implemented: get, put and a paginated list.

export interface FakeBucketOptions {
  objects?: Record<string, string>;
  pageSize?: number;
}

export interface FakeBucket {
  bucket: R2Bucket;
  store: Map<string, string>;
}

export function createFakeBucket(options: FakeBucketOptions = {}): FakeBucket {
  const pageSize = options.pageSize ?? 1000;
  const store = new Map<string, string>(Object.entries(options.objects ?? {}));

  const bucket = {
    head(key: string) {
      if (!store.has(key)) return Promise.resolve(null);
      return Promise.resolve({
        key,
        httpEtag: `"${key}"`,
      });
    },

    get(key: string) {
      const value = store.get(key);
      if (value === undefined) return Promise.resolve(null);

      return Promise.resolve({
        httpEtag: `"${key}"`,
        json: async () => JSON.parse(value),
      });
    },

    put(key: string, value: unknown) {
      store.set(key, typeof value === 'string' ? value : String(value));
      return Promise.resolve();
    },

    list(listOptions: { cursor?: string } = {}) {
      const keys = [...store.keys()].sort();
      const start = listOptions.cursor ? Number(listOptions.cursor) : 0;
      const next = start + pageSize;
      const truncated = next < keys.length;

      return Promise.resolve({
        objects: keys.slice(start, next).map((key) => ({ key })),
        truncated,
        cursor: truncated ? String(next) : undefined,
      });
    },
  };

  // Test double: the handlers only need the three methods above.
  return { bucket: bucket as unknown as R2Bucket, store };
}
