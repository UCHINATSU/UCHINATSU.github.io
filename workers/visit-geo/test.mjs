import {test} from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {bucket,aggregate,withGeography} from './geo.mjs';

test('JST boundaries, network origin only, gap months',()=>{
  assert.deepEqual(bucket({cf:{country:'JP'}},Date.parse('2026-12-31T15:00Z')),['2027-01','JP','2027-01-01']);
  for (const country of ['XX','T1',null,undefined]) assert.equal(bucket({cf:{country}})[1],'ZZ');
  const stats=aggregate([{month:'2026-12',country:'JP',first_day:'2026-12-31',visits:2}],Date.parse('2027-02-01'));
  assert.deepEqual(stats.months,{'2026-12':{JP:2},'2027-01':{},'2027-02':{}});
});

test('count only successful visits, preserve lifetime counter and handle outages',async()=>{
  const db=new DatabaseSync(':memory:');
  db.exec(readFileSync(new URL('./schema.sql',import.meta.url),'utf8'));
  const env={VISIT_GEO:{prepare(sql){
    const q=db.prepare(sql);
    return {bind:(...args)=>({run:()=>q.run(...args)}),all:()=>({results:q.all()})};
  }}};
  let count=125;
  const api=withGeography({fetch(req){
    if(req.headers.get('Origin')!=='https://uchinatsu.github.io')return new Response(null,{status:403});
    if(req.url.endsWith('/up'))count++;
    return Response.json({count},{headers:{'Access-Control-Allow-Origin':'https://uchinatsu.github.io'}});
  }});
  const call=async(path,country,origin='https://uchinatsu.github.io')=>{
    const req=new Request('https://example.org'+path,{headers:{Origin:origin}});
    req.cf={country};
    return api.fetch(req,env);
  };
  assert.equal((await call('/up','JP','https://example.org')).status,403);
  assert.deepEqual(await (await call('/')).json(),{count:125,geo:true});
  for(const cc of ['JP','JP','CL','XX']) await call('/up',cc);
  const result=await (await call('/geo')).json();
  assert.deepEqual(Object.values(result.months),[{JP:2,CL:1,ZZ:1}]);
  assert.equal(count,129);
  db.close();
  assert.deepEqual(await (await call('/up','DE')).json(),{count:130});
});
