// Wrap the existing module worker. Keep its own count, origin checks and storage.
const site = 'https://uchinatsu.github.io';
const cors = {'Access-Control-Allow-Origin': site, 'Cache-Control': 'no-store'};

export function bucket(request, now = Date.now()) {
  const day = new Date(now + 9 * 3600000).toISOString().slice(0,10);
  const id = request.cf?.country;
  const cc = /^[A-Z]{2}$/.test(id) && !['XX','EU','UN'].includes(id) ? id : 'ZZ';
  return [day.slice(0,7), cc, day];
}

export function aggregate(rows, now = Date.now()) {
  if (!rows.length) return {months:{},since:null};
  const months = {};
  let since = rows[0].first_day;
  for (const row of rows) {
    (months[row.month] ||= {})[row.country] = row.visits;
    if (row.first_day < since) since = row.first_day;
  }
  const [last] = bucket({}, now);
  for (let month = since.slice(0,7); month <= last;) {
    months[month] ||= {};
    const [y,m] = month.split('-').map(Number);
    month = new Date(Date.UTC(y,m,1)).toISOString().slice(0,7);
  }
  return {months,since};
}

export function withGeography(counter) {
  return {
    ...counter,
    async fetch(request, env, ctx) {
      const path = new URL(request.url).pathname;
      const allowed = request.method === 'GET' && request.headers.get('Origin') === site;
      if (path === '/geo') {
        if (!allowed) return new Response(null,{status:403});
        try {
          const {results} = await env.VISIT_GEO.prepare(
            'SELECT month,country,visits,first_day FROM visit_geo'
          ).all();
          return Response.json(aggregate(results),{headers:cors});
        } catch {
          return new Response(null,{status:503,headers:cors});
        }
      }
      const response = await counter.fetch(request,env,ctx);
      if (!allowed || !response.ok || !env.VISIT_GEO || !['/','/up'].includes(path)) return response;
      try {
        const body = await response.clone().json();
        if (!Number.isSafeInteger(body.count) || body.count < 0) return response;
        if (path === '/up') {
          await env.VISIT_GEO.prepare(
            'INSERT INTO visit_geo (month,country,first_day) VALUES (?,?,?) ' +
            'ON CONFLICT(month,country) DO UPDATE SET visits = visits + 1'
          ).bind(...bucket(request)).run();
        }
        const headers = new Headers(response.headers);
        for (const key of ['content-length','content-encoding','etag']) headers.delete(key);
        headers.set('Cache-Control','no-store');
        return Response.json({...body,geo:true},{headers,status:response.status});
      } catch {
        // An analytics failure must not force a second /up request.
        return response;
      }
    }
  };
}
