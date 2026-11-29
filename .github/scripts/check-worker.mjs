// Fails fast when the worker API is unreachable or returns an empty site
// structure. The Astro build uses GET /structure to generate dynamic pages, so
// an empty response would silently produce an empty site.

const baseUrl = (
  process.env.PUBLIC_WORKER_URL ?? 'https://api.my-lab.ro'
).replace(/\/+$/, '');
const attempts = 3;

for (let attempt = 1; attempt <= attempts; attempt += 1) {
  try {
    const response = await fetch(`${baseUrl}/structure`, {
      signal: AbortSignal.timeout(15_000),
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const structure = await response.json();

    if (
      !structure ||
      typeof structure !== 'object' ||
      Array.isArray(structure)
    ) {
      throw new Error('unexpected /structure payload');
    }

    const subjects = Object.keys(structure);

    if (subjects.length === 0) {
      throw new Error('worker returned an empty structure');
    }

    console.log(
      `Worker API OK (${subjects.length} subjects): ${subjects.join(', ')}`,
    );
    process.exit(0);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    console.error(`Attempt ${attempt}/${attempts} failed: ${message}`);

    if (attempt === attempts) {
      process.exit(1);
    }

    await new Promise((resolve) => setTimeout(resolve, attempt * 2_000));
  }
}
