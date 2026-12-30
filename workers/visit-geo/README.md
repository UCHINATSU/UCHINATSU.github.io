# Optional country and month counts

The site keeps using the existing visit-counter Worker. The new section stays hidden until the Worker returns geo=true alongside count and a valid GET /geo response. Only the statistics page fetches the aggregates.

## Activate in Cloudflare

1. Review the deployed Worker and retain a rollback version. Verify GET /up from https://uchinatsu.github.io counts a visit only on success and GET / is read-only. If it filters bots or skips increments, run the geography write inside its accepted increment branch instead.
2. Create a D1 database for visits, execute schema.sql once in the console and bind it to the existing Worker as VISIT_GEO.
3. For a module Worker change its default export to a local object called counter. Include geo.mjs and end with `export default withGeography(counter);`. For a single-file editor, paste the helper functions in the same file, removing their export keywords. Retain existing bindings, routes and other exports.
4. Verify the legacy count on the read-only route, then verify /geo using the statistics page after a real visit. To roll back, restore the previous Worker version. Never initialize the country counts from the lifetime total.

The application stores monthly counts by network country, with the first calendar date in each bucket (JST). ZZ indicates an unknown location. The public endpoint exposes only the overall start date and monthly aggregates. No IP, visit log, client identifier or individual URL is stored by this extension. Review any platform-level log settings separately.

Run `node --test workers/visit-geo/test.mjs` with Node 22.13+ for offline checks.

Map data: [Natural Earth](https://www.naturalearthdata.com/) via [Vega world-110m](https://github.com/vega/vega-datasets/blob/main/data/world-110m.json). Small territories use approximate points from [Google DSPL](https://github.com/google/dspl/blob/master/samples/google/canonical/countries.csv). Some small territories appear only in the list. Projection: Equal Earth.
