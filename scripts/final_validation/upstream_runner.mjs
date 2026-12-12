// node upstream_runner.mjs NODE_ENV TREE LAT LON IANA_TZ FIRST_DATE NDAYS MONTH_SYSTEM AYANAMSA
// Bundles one unmodified revision of surendrajat/panchang and prints one JSON object per civil day.
import { createRequire } from 'node:module';
import path from 'node:path';
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';

const [env, tree, lat, lon, tz, first, n, monthSystem, ayanamsa] = process.argv.slice(2);
const esbuild = createRequire(path.join(path.resolve(env), 'package.json'))('esbuild');
const bundle = path.join(tree, 'validation_bundle.mjs');
if (!fs.existsSync(bundle)) {
  await esbuild.build({
    stdin: { contents: "export { computePanchanga } from '$lib/panchanga/index';", resolveDir: tree },
    bundle: true, format: 'esm', platform: 'node', outfile: bundle, logLevel: 'error', tsconfigRaw: '{}',
    alias: { $lib: path.join(path.resolve(tree), 'src/lib'), 'astronomy-engine': path.join(path.resolve(env), 'node_modules/astronomy-engine') },
  });
}
const { computePanchanga } = await import(pathToFileURL(path.resolve(bundle)).href);
const jd = (d) => (d ? d.getTime() / 86400000 + 2440587.5 : null);
const VARA = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];
const t0 = Date.parse(first + 'T00:00:00Z');
for (let k = 0; k < Number(n); k++) {
  const utc = new Date(t0 + k * 86400000);
  const rec = { jd0: jd(utc) };
  try {
    const p = computePanchanga(new Date(utc.getTime() + 12 * 3600000 - (Number(lon) / 360) * 86400000), { latitude: Number(lat), longitude: Number(lon), timezone: tz }, { monthSystem, ayanamsa });
    Object.assign(rec, {
      rise: jd(p.sunrise), set: jd(p.sunset), vara: VARA.indexOf(typeof p.vara === 'string' ? p.vara : p.vara.name),
      tithi: [[p.tithi.index, jd(p.tithi.endTime)]], nakshatra: [[p.nakshatra.index, jd(p.nakshatra.endTime)]], yoga: [[p.yoga.index, jd(p.yoga.endTime)]],
      karana: (p.karanas ?? [p.karana]).map((x) => [x.positionInCycle + 1, jd(x.endTime)]), masa: [p.masa.index, p.masa.isAdhika],
      solar: [p.solar?.signAtDayStart ?? null, p.solar?.signAtDayEnd ?? null],
    });
  } catch (e) {
    Object.assign(rec, { rise: null, set: null, vara: null, tithi: null, nakshatra: null, yoga: null, karana: null, masa: null, errors: { day: `${e.name}: ${e.message}` } });
  }
  console.log(JSON.stringify(rec));
}
