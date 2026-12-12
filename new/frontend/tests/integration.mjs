// Browser-independent frontend contract test: fake DOM, renderer and HTTP.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const html=fs.readFileSync(new URL('../index.html',import.meta.url),'utf8');
const elements=new Map();
for(const match of html.matchAll(/<[^>]+\bid="([^"]+)"[^>]*>/g)){
 const tag=match[0], id=match[1], attrs=Object.fromEntries([...tag.matchAll(/([\w-]+)="([^"]*)"/g)].map(m=>[m[1],m[2]]));
 const flags=new Map(); const e={...attrs,value:attrs.value??'',defaultValue:attrs.value??'',validity:{valid:true},listeners:{},textContent:'',disabled:tag.includes(' disabled'),addEventListener(n,f){this.listeners[n]=f;},setAttribute(k,v){flags.set(k,v);},getAttribute(k){return flags.get(k);},removeAttribute(k){flags.delete(k);}};
 Object.defineProperty(e,'valueAsNumber',{get(){return this.value===''?NaN:Number(this.value);}});elements.set(id,e);
}
const el=id=>{assert(elements.has(id),`Missing DOM ID ${id}`);return elements.get(id);};
el('hamiltonian-mode').value='rwa';el('input-mode').value='physical';el('state-mode').value='angles';
let calls=[],angle,vector,trail,behavior='ok';
const view={updateVector(v){vector=v;},setFrameAngle(a){angle=a;},setTrajectoryLength(n){trail=n;},updateTrajectory(){},resetView(){}};
const fetch=async(url,options)=>{const p=JSON.parse(options.body);calls.push(p);if(behavior==='error')return {ok:false,json:async()=>({detail:'Integration budget exceeded'})};if(behavior==='offline')throw new TypeError('offline');const point=t=>({t,x:1,y:0,z:0,p0:.5,p1:.5,hamiltonian:[[{re:0,im:0},{re:0,im:2*Math.PI}],[{re:0,im:-2*Math.PI},{re:0,im:0}]]});return {ok:true,json:async()=>({mode:p.mode,total_time:p.total_time,steps_per_cycle:p.mode==='rwa'?null:50,parameters:{omega_L:20,omega_R:1,omega_MW:18,delta:2},results:[point(0),point(p.total_time)]})};};
const source=fs.readFileSync(new URL('../main.js',import.meta.url),'utf8').replace(/^import .*\n/,'');
vm.runInNewContext(source,{document:{getElementById:el},createBlochSphere:()=>view,fetch,AbortController,TypeError,console,cancelAnimationFrame(){},requestAnimationFrame(){return 1;}});
const event=(id,name)=>el(id).listeners[name]();
assert.equal(calls.length,0);await event('simulate-btn','click');assert.equal(calls[0].B0,20);assert.equal(calls[0].gamma,2.8024);assert.equal(calls[0].output_points,500);assert(!('steps_per_cycle' in calls[0]));assert(el('hamiltonian-matrix').textContent.includes('1.000000i'));
for(const mode of ['rwa','exact','lab']){el('hamiltonian-mode').value=mode;event('hamiltonian-mode','change');await event('simulate-btn','click');el('time').value=1;event('time','input');assert.equal(angle,mode==='lab'?0:-36);assert.equal(trail,2);assert.equal(vector.x,1);assert.equal(calls.at(-1).mode,mode);}
el('input-mode').value='angular';event('input-mode','change');el('phi').value=-30;el('phi').listeners.input(); // listener uses captured input
el('phase').value=90;el('steps-per-cycle').value=80;await event('simulate-btn','click');assert.equal(calls.at(-1).phi,330);assert.equal(calls.at(-1).phase,Math.PI/2);assert.equal(calls.at(-1).steps_per_cycle,80);assert(!('B0' in calls.at(-1)));
behavior='error';await event('simulate-btn','click');assert.equal(el('error').textContent,'Integration budget exceeded');assert(el('play-btn').disabled);
behavior='offline';await event('simulate-btn','click');assert(el('error').textContent.includes('Cannot reach'));
console.log('PASS: mocked frontend API, modes, frame rotation, units, playback slider and error handling');
