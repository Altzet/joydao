// Море JoyDAO: вода, небо, бутылка и острова. Небо — фотографии Poly Haven (CC0): belfast_sunset, kloppenheim_06.
import * as T from './three.js';

const SUN_AZ = .16, SKY_W = 150 * Math.PI / 180, SKY_H = 62 * Math.PI / 180;
// волны: направление x, z, высота, длина, крутизна
const WAVES = [[.25, 1, .17, 19, .5], [-.55, .8, .1, 11.5, .55], [.85, .45, .05, 6.4, .6], [-.9, .35, .032, 3.9, .6], [.35, -.9, .018, 2.3, .5]]
  .map(([x, z, a, l, q]) => { const n = Math.hypot(x, z), k = 2 * Math.PI / l; return [x / n, z / n, a, k, q, Math.sqrt(9.8 * k) * .8]; });
export const waveAt = (x, z, t) => { // смещение и наклон поверхности
  let X = 0, Y = 0, Z = 0, sx = 0, sz = 0;
  for (const [dx, dz, a, k, q, w] of WAVES) { const f = k * (dx * x + dz * z) - w * t, s = Math.sin(f), c = Math.cos(f); X += q * a * dx * c; Z += q * a * dz * c; Y += a * s; sx += a * k * dx * c; sz += a * k * dz * c; }
  return { x: X, y: Y, z: Z, sx, sz };
};
const f4 = n => n.toFixed(5), WG = WAVES.map(([dx, dz, a, k, q, w]) => `W(vec2(${f4(dx)},${f4(dz)}),${f4(a)},${f4(k)},${f4(q)},${f4(w)});`).join('\n');

const COMMON = `
precision highp float;
uniform sampler2D uDusk,uDawn; uniform float uT,uTime; uniform vec3 uSun;
vec3 sky(vec3 d,float lod){
  float az=atan(d.x,-d.z)-${f4(SUN_AZ)}, el=asin(clamp(d.y,-1.,1.));
  vec2 uv=vec2(.5+az/${f4(SKY_W)},clamp(el/${f4(SKY_H)},.004,.995));
  vec3 a=vec3(0.),b=vec3(0.); if(uT<.999) a=textureLod(uDusk,uv,lod).rgb; if(uT>.001) b=textureLod(uDawn,uv,lod).rgb; // обе фотографии нужны только на переходе
  a=pow(a,vec3(2.35))*vec3(.80,.72,.86); b=pow(b,vec3(2.2))*1.02;
  float s=max(dot(d,uSun),0.);
  a+=vec3(1.,.42,.12)*pow(s,40.)*.35; b+=vec3(1.,.62,.28)*(pow(s,90.)*.9+pow(s,9.)*.12);
  return mix(a,b,uT);
}
vec3 tone(vec3 c){ c*=mix(1.06,1.08,uT); c=c*(1.+c*.12)/(1.+c*.32); return pow(clamp(c,0.,1.),vec3(1./2.2)); }
vec3 sunCol(){ return mix(vec3(1.5,.62,.25),vec3(2.4,1.55,.85),uT); }
vec3 amb(){ return mix(vec3(.20,.17,.27),vec3(.34,.45,.60),uT); }
vec3 haze(vec3 d){ return sky(normalize(vec3(d.x,.035,d.z)),4.); }
`;

/* тайл мелкой ряби: спектр ветра, обратное преобразование Фурье. rg — наклон, b — высота */
function ripples(N = 256) {
  let s = 7; const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647, g = () => Math.sqrt(-2 * Math.log(rnd() + 1e-9)) * Math.cos(6.2832 * rnd());
  const mk = () => [new Float32Array(N * N), new Float32Array(N * N)], H = mk(), X = mk(), Z = mk();
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const kx = i < N / 2 ? i : i - N, kz = j < N / 2 ? j : j - N, k = Math.hypot(kx, kz), o = j * N + i; if (k < 2 || k > N * .42) continue;
    const c = (kx * .35 + kz * .94) / k, A = Math.exp(-14 / (k * k)) * Math.pow(k, -1.72) * (.25 + .75 * c * c), a = A * g(), b = A * g();
    H[0][o] = a; H[1][o] = b; X[0][o] = -kx * b; X[1][o] = kx * a; Z[0][o] = -kz * b; Z[1][o] = kz * a;
  }
  const fft = (re, im, off, st) => {
    for (let i = 1, j = 0; i < N; i++) { let b = N >> 1; for (; j & b; b >>= 1) j ^= b; j ^= b; if (i < j) { const p = off + i * st, q = off + j * st; let t = re[p]; re[p] = re[q]; re[q] = t; t = im[p]; im[p] = im[q]; im[q] = t; } }
    for (let L = 2; L <= N; L <<= 1) { const an = 2 * Math.PI / L, h = L >> 1; for (let i = 0; i < N; i += L) for (let k = 0; k < h; k++) { const c = Math.cos(an * k), d = Math.sin(an * k), p = off + (i + k) * st, q = p + h * st, r = re[q] * c - im[q] * d, m = re[q] * d + im[q] * c; re[q] = re[p] - r; im[q] = im[p] - m; re[p] += r; im[p] += m; } }
  };
  for (const F of [H, X, Z]) { for (let j = 0; j < N; j++) fft(F[0], F[1], j * N, 1); for (let i = 0; i < N; i++) fft(F[0], F[1], i, N); let v = 0; for (const x of F[0]) v += x * x; v = 1 / Math.sqrt(v / N / N); for (let i = 0; i < N * N; i++) F[0][i] *= v; }
  const d = new Uint8Array(N * N * 4), q = x => Math.max(0, Math.min(255, 127.5 + x * 36));
  for (let i = 0; i < N * N; i++) { d[i * 4] = q(X[0][i]); d[i * 4 + 1] = q(Z[0][i]); d[i * 4 + 2] = q(H[0][i]); d[i * 4 + 3] = 255; }
  const t = new T.DataTexture(d, N, N); t.wrapS = t.wrapT = T.RepeatWrapping; t.minFilter = T.LinearMipmapLinearFilter; t.magFilter = T.LinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true; return t;
}

const WATER_V = `varying vec3 vW; varying vec2 vP; varying float vF; uniform float uTime; uniform vec2 uC; uniform vec4 uIsl[8];
void main(){ vec2 p=position.xz+uC; vP=p; float r=length(position.xz); vF=exp(-r/170.); for(int i=0;i<8;i++) vF*=1.-uIsl[i].w*(1.-smoothstep(.95,2.1,length(p-uIsl[i].xy)/uIsl[i].z))*.93; vec3 o=vec3(0.);
#define W(d,a,k,q,w) {float f=k*dot(d,p)-w*uTime; o.xz+=q*a*d*cos(f); o.y+=a*sin(f);}
${WG}
vec3 q=vec3(p.x,0.,p.y)+o*vF; vW=q; gl_Position=projectionMatrix*viewMatrix*vec4(q,1.);}`;
const WATER_F = COMMON + `varying vec3 vW; varying vec2 vP; varying float vF; uniform sampler2D uRip; uniform vec4 uBot[5]; uniform vec3 uGlow; uniform vec4 uIsl[8]; uniform vec4 uRing;
vec3 rip(vec2 p){ return (texture2D(uRip,p).rgb-.5)*7.08; }
float hs(vec2 p){ return fract(sin(dot(p,vec2(41.3,289.1)))*43758.5); }
void main(){
  vec3 V=cameraPosition-vW; float D=length(V); V/=D; vec2 g=vec2(0.); float h=0.;
  #define W(d,a,k,q,w) {float f=k*dot(d,vP)-w*uTime; g+=a*k*d*cos(f); h+=a*sin(f);}
  ${WG}
  g*=vF;
  vec2 p=vP; float t=uTime;
  vec3 r1=rip(p/13.+vec2(.011,.03)*t), r2=rip(mat2(.8,-.6,.6,.8)*p/4.7+vec2(-.05,.035)*t), r3=rip(mat2(.28,.96,-.96,.28)*p/1.55+vec2(.11,-.08)*t), r4=vec3(0.);
#ifdef LITE
  float gust=.45;
#else
  r4=rip(p.yx/41.-vec2(.004,.012)*t); float gust=smoothstep(-1.1,1.4,r4.b);
#endif
  g+=r1.rg*.062+r2.rg*.052*(.55+.6*gust)+r3.rg*.036*(.35+.9*gust)*exp(-D/26.)+r4.rg*.018;
  // круги от бутылки и всплеск
  for(int i=0;i<5;i++){ vec2 db=vW.xz-uBot[i].xy; float rb=length(db)+1e-3; if(rb<5.) g+=db/rb*cos(rb*15.-t*5.)*.11*exp(-rb*1.5)*uBot[i].z; }
  vec2 dr=vW.xz-uRing.xy; float rr=length(dr)+1e-3,ag=uRing.z; g+=dr/rr*sin((rr-ag*1.5)*9.)*.5*exp(-abs(rr-ag*1.5)*2.2)*uRing.w;
  // вдали рябь мельче пикселя: сглаживаем и поднимаем отражение
  float far=smoothstep(8.,150.,D); g*=mix(1.,.5,far);
  vec3 N=normalize(vec3(-g.x,1.,-g.y));
  float nv=max(dot(N,V),.0); float F=.02+.98*pow(1.-nv,5.); F=mix(F,min(F,.72),far); 
  vec3 R=reflect(-V,N); R.y=abs(R.y)+.035+.13*far; R=normalize(R);
  vec3 S=sky(R,mix(1.5,3.5,far));
  vec3 A=amb();
  vec3 deep=mix(vec3(.006,.028,.045),vec3(.006,.072,.098),uT), shal=mix(vec3(.02,.115,.125),vec3(.04,.33,.33),uT);
  float crest=smoothstep(-.12,.34,h*vF+r1.b*.03);
  float back=pow(max(dot(-V,normalize(vec3(uSun.x,.05,uSun.z))),0.),3.);
  vec3 body=deep+shal*(crest*crest*.42*(.4+back)+.06)*(1.+A);
  // мелководье и прибой у островов
  float foam=0.;
  for(int i=0;i<8;i++){ if(uIsl[i].w<.01) continue; vec2 q=vW.xz-uIsl[i].xy; float R0=uIsl[i].z; if(dot(q,q)>R0*R0*9.) continue; float a=atan(q.y,q.x); float dd=(length(q)-R0*1.05*(1.+.10*sin(a*3.+1.)+.06*sin(a*5.+uIsl[i].x)))/R0*7.;
    float s=exp(-max(dd,0.)*.62)*uIsl[i].w; body=mix(body,mix(vec3(.05,.13,.13),vec3(.12,.50,.46),uT),s*.8); F*=1.-s*.35;
    float sw=dd-.45-.35*sin(t*.55+a*2.)+r2.b*.16; foam=max(foam,(smoothstep(.38,.0,abs(sw))*.85+smoothstep(.5,-.4,sw)*.35)*uIsl[i].w*smoothstep(-.9,.9,r3.b+r2.b*.6)*step(D,260.)); }
  vec3 c=mix(body,S,F);
  // солнечная дорожка: блеск мелкой ряби
  vec3 H=normalize(V+normalize(uSun+vec3(0.,.05,0.))); float nh=max(dot(N,H),0.);
  float sp=pow(nh,mix(420.,190.,far))*2.6+pow(nh,60.)*.10;
  c+=sunCol()*sp*(.35+.65*F)*mix(.55,1.,uT);
  // пена на гребнях
  float cap=smoothstep(.27,.40,h*vF+r2.b*.028+r3.b*.02)*smoothstep(-.2,1.5,r3.b+r2.b*.7); foam=max(foam,cap*.5*exp(-D/60.));
  c=mix(c,(A*1.5+sunCol()*.22),clamp(foam,0.,.9));
  // тёплый свет записки на воде и отражение бутылки
  for(int i=0;i<5;i++){ if(uBot[i].z+uBot[i].w<.01) continue; float rb=length(vW.xz-uBot[i].xy); if(rb>8.) continue;
    vec3 Lb=normalize(vec3(uBot[i].x,.35,uBot[i].y)-vW); float gs=pow(max(dot(N,normalize(Lb+V)),0.),36.);
    c+=uGlow*(exp(-rb*rb*.9)*.055+gs*exp(-rb*.55)*.55)*uBot[i].w; c*=1.-.45*exp(-rb*rb*9.)*uBot[i].z; }
  vec3 hz=haze(-V); c=mix(c,hz*.9,smoothstep(60.,900.,D)*.72);
  gl_FragColor=vec4(tone(c),1.);
}`;

/* стекло: отражение неба, преломлённый кадр позади, зелёная кромка */
const GLASS_V = `varying vec3 vN,vW; varying vec4 vC; void main(){ vN=normalize(mat3(modelMatrix)*normal); vec4 w=modelMatrix*vec4(position,1.); vW=w.xyz; gl_Position=vC=projectionMatrix*viewMatrix*w; }`;
const GLASS_F = COMMON + `varying vec3 vN,vW; varying vec4 vC; uniform sampler2D uFb; uniform float uA; uniform vec3 uGlow,uTint;
void main(){ vec3 V=normalize(cameraPosition-vW),N=normalize(vN); if(!gl_FrontFacing) N=-N;
 float nv=max(dot(N,V),0.),F=.035+.965*pow(1.-nv,4.2);
 vec3 R=reflect(-V,N); vec3 S=R.y>0.?sky(R,2.5):mix(sky(vec3(R.x,-R.y,R.z),4.)*.35,vec3(.01,.05,.06),.5);
 float e=pow(1.-nv,1.7);
 vec3 H=normalize(V+uSun); vec3 H2=normalize(V+normalize(vec3(-.5,.75,.5)));
 vec3 sp=sunCol()*pow(max(dot(N,H),0.),240.)*3.+amb()*pow(max(dot(N,H2),0.),420.)*5.;
#ifdef BACK
 gl_FragColor=vec4(tone(S*F*1.3+sp*.3+uGlow*e*.05),1.)*vec4(vec3(1.),0.); gl_FragColor.rgb*=.55; gl_FragColor.a=e*.35;
#else
#ifdef LITE
 vec3 b=mix(vec3(.80,.95,.88),uTint,clamp(e*e*.95+e*.22,0.,1.)),r=tone(S*F*1.15+sp+uGlow*e*.05)*clamp(F*1.6+dot(sp,vec3(.4)),0.,1.)+uTint*e*.12;
 float a=clamp(max(1.-dot(b,vec3(.333))*(1.-F*.75),max(r.r,max(r.g,r.b))),.02,1.); gl_FragColor=vec4(r/a,a*uA);
#else
 vec2 uv=vC.xy/vC.w*.5+.5; vec2 n=(viewMatrix*vec4(N,0.)).xy; vec3 b=texture2D(uFb,uv-n*(.004+.07*e*e*e)*min(1.,2.5/vC.w)).rgb;
 b*=mix(vec3(.80,.95,.88),uTint,clamp(e*e*.95+e*.22,0.,1.));
 gl_FragColor=vec4(b*(1.-F*.75)+tone(S*F*1.15+sp+uGlow*e*.05)*step(.0,1.)*clamp(F*1.6+dot(sp,vec3(.4)),0.,1.),uA);
#endif
#endif
}`;
/* пробка, бумага, острова */
const SOLID_V = `attribute vec3 color; attribute vec2 aux; varying vec3 vN,vW,vCol; varying vec2 vA; uniform float uTime;
void main(){ vN=normalize(mat3(modelMatrix)*normal); vec3 p=position; p.x+=aux.y*sin(uTime*1.3+p.x*1.7+p.z)*.018*p.y; vec4 w=modelMatrix*vec4(p,1.); vW=w.xyz; vCol=color; vA=aux; gl_Position=projectionMatrix*viewMatrix*w; }`;
const SOLID_F = COMMON + `varying vec3 vN,vW,vCol; varying vec2 vA; uniform float uHaze,uEm; uniform vec3 uGlow;
void main(){ vec3 V=cameraPosition-vW; float D=length(V); V/=D; vec3 N=normalize(vN); if(!gl_FrontFacing) N=-N;
 vec3 L=normalize(uSun+vec3(0.,.22,0.)); float nl=dot(N,L);
 vec3 c=vCol*(amb()*mix(2.1,1.75,uT)*(.72+.42*N.y)+sunCol()*(max(nl,0.)*.62+vA.y*(.28*max(-nl,0.)+.32*pow(max(dot(-V,L),0.),3.))));
 c+=vCol*sunCol()*pow(1.-max(dot(N,V),0.),3.)*.10*step(0.,nl+.3);
 c+=uGlow*vA.x*uEm;
 c=mix(c,haze(-V),1.-exp(-D*uHaze));
 gl_FragColor=vec4(tone(c),1.); }`;

/* сборка геометрии одним куском: цвет вершины + (свечение, просвет листвы) */
class Build {
  constructor() { this.p = []; this.n = []; this.c = []; this.a = []; }
  add(geo, m, col, glow = 0, tr = 0, fn) {
    const g = geo.index ? geo.toNonIndexed() : geo, P = g.attributes.position, N = g.attributes.normal, v = new T.Vector3(), nm = new T.Matrix3().getNormalMatrix(m), C = new T.Color();
    for (let i = 0; i < P.count; i++) { v.fromBufferAttribute(P, i).applyMatrix4(m); this.p.push(v.x, v.y, v.z); C.set(col).convertSRGBToLinear(); if (fn) fn(C, v, i); this.c.push(C.r, C.g, C.b); v.fromBufferAttribute(N, i).applyMatrix3(nm).normalize(); this.n.push(v.x, v.y, v.z); this.a.push(glow, tr); }
  }
  tri(a, b, c, n, col, tr) { for (const q of [a, b, c]) { this.p.push(...q); this.n.push(...n); this.c.push(...col); this.a.push(0, tr); } }
  geo() { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(this.p, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(this.n, 3)); g.setAttribute('color', new T.Float32BufferAttribute(this.c, 3)); g.setAttribute('aux', new T.Float32BufferAttribute(this.a, 2)); return g; }
}
const M = (x, y, z, ry = 0, sx = 1, sy = sx, sz = sx, rx = 0, rz = 0) => new T.Matrix4().compose(new T.Vector3(x, y, z), new T.Quaternion().setFromEuler(new T.Euler(rx, ry, rz)), new T.Vector3(sx, sy, sz));
const seeded = s => () => (s = (s * 16807) % 2147483647) / 2147483647, lin = h => { const c = new T.Color(h).convertSRGBToLinear(); return [c.r, c.g, c.b]; };

/* лодка; груз: корзина яблок или ящик с инструментом */
function boatInto(B, W, sail = '#fff4dd', cargo) {
  const box = new T.BoxGeometry(1, 1, 1), cyl = new T.CylinderGeometry(1, 1, 1, 14), sph = new T.SphereGeometry(1, 12, 8), wood = '#8a6238', A = (g, m, c, e, t) => B.add(g, new T.Matrix4().multiplyMatrices(W, m), c, e, t); const hull = new T.SphereGeometry(1, 20, 10, 0, 6.2832, Math.PI / 2, Math.PI / 2); A(hull, M(0, .42, 0, 0, 1.45, .62, .55), '#f1e6d2'); A(cyl, M(0, .43, 0, 0, 1.44, .05, .55), '#2f7f86'); A(cyl, M(.15, 1.7, 0, 0, .04, 2.6, .04), wood);
    const s = new T.BufferGeometry().setFromPoints([[.2, .7, 0], [-1.3, .75, .28], [.18, 2.9, 0]].map(p => new T.Vector3(...p))); s.computeVertexNormals(); A(s, M(0, 0, 0), sail, 0, .8); const s2 = new T.BufferGeometry().setFromPoints([[.3, .7, 0], [1.35, .6, .1], [.2, 2.6, 0]].map(p => new T.Vector3(...p))); s2.computeVertexNormals(); A(s2, M(0, 0, 0), '#f3d9a6', 0, .8); 
  if (cargo === 'apples') { A(cyl, M(-.72, .62, 0, 0, .34, .36, .30), '#a9773f'); for (let i = 0; i < 16; i++) A(sph, M(-.72 + Math.cos(i * 2.4) * .2 * Math.sqrt(i / 15) * 1.2, .84 + .07 * (1 - i / 15), Math.sin(i * 2.4) * .18 * Math.sqrt(i / 15) * 1.2, 0, .085), i % 4 ? '#d2402f' : '#e2a53a'); }
  if (cargo === 'tools') { A(box, M(-.72, .62, 0, 0, .66, .34, .36), '#2f6b62'); A(box, M(-.72, .86, 0, 0, .4, .05, .05), '#d9b36a'); A(cyl, M(-.6, .95, .08, 0, .025, .7, .025, 0, 1.1), wood); A(box, M(-.28, 1.12, .08, 0, .1, .22, .1), '#8f959a'); }
}

/* остров радиусом 7: песок, трава, камни и то, что на нём стоит */
function island(kind, seed) {
  const land = new Build(), things = new Build(), r = seeded(seed * 977 + 13), lights = []; let B = land;
  const edge = a => 7 * (1 + .1 * Math.sin(a * 3 + 1 + seed) + .06 * Math.sin(a * 5 + seed * 2)), bump = (x, z) => .16 * Math.sin(x * 1.1 + seed) * Math.cos(z * .9) + .07 * Math.sin(x * 2.7 + z * 2.1);
  const H = (x, z) => { const a = Math.atan2(z, x), d = Math.hypot(x, z) / edge(a); if (d > 1.25) return -1.2; const e0 = (1.05 - d) * 1.5, sand = e0 < 0 ? e0 * 4 : e0, hill = T.MathUtils.smoothstep(.80 - d, 0, .30) * 1.05; return Math.min(sand, .52) + hill + bump(x, z) * (d < .9 ? 1 : .3); };
  const RN = 46, AN = 84, pt = (i, j) => { const a = j / AN * 6.2832, d = i / RN * 1.22 * edge(a), x = Math.cos(a) * d, z = Math.sin(a) * d; return [x, H(x, z), z]; };
  const nrm = (x, z) => { const e = .08, v = new T.Vector3(H(x - e, z) - H(x + e, z), 2 * e, H(x, z - e) - H(x, z + e)).normalize(); return [v.x, v.y, v.z]; };
  const wet = lin('#8d7350'), dry = lin('#e6cf9c'), gr1 = lin('#4f7d2c'), gr2 = lin('#7fa53c');
  const mix = (a, b, t) => a.map((x, i) => x + (b[i] - x) * t);
  const col = (x, y, z) => { const s = T.MathUtils.smoothstep(y + .1 * Math.sin(x * 4 + z * 3), .52, .72), n = .5 + .5 * Math.sin(x * 1.9 + z * 1.3 + seed); return mix(mix(wet, dry, T.MathUtils.smoothstep(y, .02, .3)), mix(gr1, gr2, n), s); };
  for (let i = 0; i < RN; i++) for (let j = 0; j < AN; j++) { const q = [pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)]; for (const t of [[0, 2, 1], [0, 3, 2]]) for (const k of t) { const v = q[k]; B.p.push(...v); B.n.push(...nrm(v[0], v[2])); B.c.push(...col(...v)); B.a.push(0, 0); } }
  const free = (x, z, clear) => clear.every(([a, b, c]) => Math.hypot(x - a, z - b) > c);
  const clear = [];
  const box = new T.BoxGeometry(1, 1, 1), cyl = new T.CylinderGeometry(1, 1, 1, 14), cone = new T.ConeGeometry(1, 1, 18), ico = new T.IcosahedronGeometry(1, 1), sph = new T.SphereGeometry(1, 18, 12), bud = new T.SphereGeometry(1, 7, 5); // bud — мелочь: цветы, плоды, грядки
  const wood = '#8a6238', plank = '#a77a48';
  const light = (x, y, z, s = 1) => lights.push([x, y, z, s]);
  const tree = (x, z, s, tint = '#5f8f33', fruit) => {
    const y = H(x, z) - .1, pts = [[0, 0, 0], [.12, .8, .05], [-.05, 1.6, .1], [.08, 2.3, 0]].map(p => new T.Vector3(...p)); clear.push([x, z, .5 * s]);
    B.add(new T.TubeGeometry(new T.CatmullRomCurve3(pts), 8, .16, 8), M(x, y, z, r() * 6, s), '#5c4128');
    const bl = []; for (let i = 0; i < 9; i++) { const a = i * 2.4, d = i ? .75 + r() * .35 : 0; bl.push([Math.cos(a) * d, 2.5 + r() * 1.0 + (i ? 0 : .7), Math.sin(a) * d, .62 + r() * .3]); }
    for (let i = 0; i < 4; i++) { const b = bl[i * 2 + 1]; B.add(new T.TubeGeometry(new T.LineCurve3(new T.Vector3(0, 1.5, 0), new T.Vector3(b[0], b[1], b[2])), 2, .06, 5), M(x, y, z, 0, s), '#5c4128'); }
    const c0 = lin(tint), n = Math.round(3400 * Math.min(1, s));
    for (let i = 0; i < n; i++) { const b = bl[i % 9], u = r() * 2 - 1, th = r() * 6.2832, q = Math.sqrt(1 - u * u), rr = b[3] * (.72 + .35 * r()), d = [q * Math.cos(th), u, q * Math.sin(th)];
      const c = [x + (b[0] + d[0] * rr) * s, y + (b[1] + d[1] * rr * .85) * s, z + (b[2] + d[2] * rr) * s], w = .165 * s * (.7 + .6 * r()), e = () => (r() - .5) * 2 * w, k = .5 + .32 * (d[1] + 1) * .5 + .4 * r();
      B.tri([c[0] + e(), c[1] + e(), c[2] + e()], [c[0] + e(), c[1] + e(), c[2] + e()], [c[0] + e(), c[1] + e(), c[2] + e()], d, c0.map(v => v * k), 1); }
    if (fruit) for (let i = 0; i < 26; i++) { const b = bl[i % 9], a = r() * 6.28; B.add(bud, M(x + (b[0] + Math.cos(a) * b[3] * .95) * s, y + (b[1] - .1 + (r() - .5) * .5) * s, z + (b[2] + Math.sin(a) * b[3] * .95) * s, 0, .075 * s), fruit); }
  };
  const house = (x, z, ry, s = 1) => { const y = H(x, z) - .15, W = new T.Matrix4().multiplyMatrices(M(x, y, z, ry), M(0, 0, 0, 0, s)), A = (g, m, c, e) => B.add(g, new T.Matrix4().multiplyMatrices(W, m), c, e); clear.push([x, z, 1.75 * s]);
    A(box, M(0, .12, 0, 0, 2.5, .5, 2), '#8b8478'); for (let i = 0; i < 8; i++) A(box, M(0, .45 + i * .17, 0, 0, 2.3 + (i % 2) * .05, .155, 1.8 + (i % 2) * .05), i % 2 ? '#c79a62' : '#b98a52');
    const tri = new T.Shape([[-.95, 0], [.95, 0], [0, .95]].map(p => new T.Vector2(...p))), gb = new T.ExtrudeGeometry(tri, { depth: 2.24, bevelEnabled: false }); A(gb, M(-1.12, 1.68, 0, Math.PI / 2), '#b98a52');
    for (const k of [-1, 1]) for (let i = 0; i < 6; i++) A(box, M(0, 1.64 + i * .175, k * (1.09 - i * .185), 0, 2.75, .07, .30, k * .75), i % 2 ? '#a5482f' : '#b9563a');
    A(box, M(0, 2.72, 0, 0, 2.78, .09, .16), '#8d3b27'); A(box, M(.65, 2.55, -.4, 0, .34, .9, .34), '#8b8478');
    A(box, M(-.55, .95, .93, 0, .5, 1.0, .06), '#2f6b62'); A(box, M(.5, 1.12, .93, 0, .72, .58, .05), '#f7e6c0', 1); A(box, M(.5, 1.12, .965, 0, .05, .6, .03), '#fff3dc'); A(box, M(.5, 1.12, .965, 0, .74, .05, .03), '#fff3dc');
    for (const k of [-1, 1]) A(box, M(k * 1.17, 1.12, 0, 0, .05, .55, .6), '#f7e6c0', 1);
    const l = new T.Vector3(.5, 1.12, 1.05).applyMatrix4(W); light(l.x, l.y, l.z, 1.5); };
  const jetty = (a, L = 3.4) => { const R0 = edge(a) * .86, m0 = M(Math.cos(a) * R0, .42, Math.sin(a) * R0, -a); clear.push([Math.cos(a) * R0, Math.sin(a) * R0, .8]);
    const A = (g, m, c, e) => B.add(g, new T.Matrix4().multiplyMatrices(m0, m), c, e); for (let i = 0; i < L * 4.6; i++) A(box, M(i * .215, r() * .015, 0, (r() - .5) * .04, .19, .06, 1.05), r() > .5 ? plank : '#96693a');
    for (let i = 0; i <= 3; i++) for (const k of [-1, 1]) A(cyl, M(.15 + i * L / 3.1, -.25, k * .5, 0, .06, 1.5, .06), wood);
    A(cyl, M(.15 + 3 * L / 3.1, .8, .5, 0, .035, 1.1, .035), wood); A(sph, M(.15 + 3 * L / 3.1, 1.42, .5, 0, .13), '#ffe2a8', 1.6); const l = new T.Vector3(.15 + 3 * L / 3.1, 1.42, .5).applyMatrix4(m0); light(l.x, l.y, l.z, 1.6); };
  const lamp = (x, z) => { const y = H(x, z); B.add(cyl, M(x, y + .55, z, 0, .035, 1.1, .035), wood); B.add(sph, M(x, y + 1.18, z, 0, .11), '#ffe2a8', 1.5); light(x, y + 1.18, z, 1.1); };
  const boat = (x, z, ry) => boatInto(B, M(x, -.02, z, ry));
  const tower = (x, z) => { const y = H(x, z) - .2; clear.push([x, z, 1]); B.add(new T.CylinderGeometry(.62, .95, 1, 20), M(x, y + .3, z, 0, 1, .6, 1), '#8b8478'); for (let i = 0; i < 6; i++) B.add(new T.CylinderGeometry(.80 - i * .055 - .055, .80 - i * .055, 1, 22), M(x, y + .95 + i * .72, z, 0, 1, .72, 1), i % 2 ? '#c4513b' : '#f7efe0'); B.add(cyl, M(x, y + 4.98, z, 0, .72, .1, .72), '#4a4a4a'); B.add(cyl, M(x, y + 5.35, z, 0, .34, .7, .34), '#ffe9b8', 2.4); B.add(cone, M(x, y + 5.98, z, 0, .56, .6, .56), '#a13d2b'); light(x, y + 5.35, z, 4.5); };
  const dome = (x, z) => { const y = H(x, z); clear.push([x, z, 2]); B.add(cyl, M(x, y + .1, z, 0, 1.75, .35, 1.75), '#e9dfcc'); for (let i = 0; i < 8; i++) { const a = i * .7854; B.add(cyl, M(x + Math.cos(a) * 1.4, y + 1.2, z + Math.sin(a) * 1.4, 0, .09, 2, .09), '#fbf5e8'); } B.add(cyl, M(x, y + 2.25, z, 0, 1.65, .14, 1.65), '#fbf5e8'); B.add(new T.SphereGeometry(1, 24, 10, 0, 6.2832, 0, Math.PI / 2), M(x, y + 2.3, z, 0, 1.6, 1.0, 1.6), '#2f7f86'); B.add(sph, M(x, y + 1.6, z, 0, .16), '#ffe2a8', 2); light(x, y + 1.6, z, 2.4); };
  const mill = (x, z) => { const y = H(x, z) - .1; clear.push([x, z, 1.1]); B.add(new T.CylinderGeometry(.62, .95, 1, 12), M(x, y + 1.3, z, 0, 1, 2.6, 1), '#efe3cc'); B.add(cone, M(x, y + 3.05, z, 0, .85, .95, .85), '#a5482f'); for (let i = 0; i < 4; i++) { const a = i * 1.5708 + .5; B.add(box, M(x + Math.sin(a) * -1.0, y + 2.6 + Math.cos(a) * 1.0, z + .98, 0, .42, 1.75, .04, 0, a), '#fbf3e1', 0, .5); } B.add(box, M(x, y + .7, z + .86, 0, .42, .9, .08), '#2f6b62'); B.add(box, M(x, y + 1.7, z + .76, 0, .32, .36, .08), '#ffe9b8', 1.2); light(x, y + 1.7, z + 1, 1.3); };
  const beds = (x, z) => { for (let i = 0; i < 3; i++) { const zz = z + i * .8, y = H(x, zz); clear.push([x, zz, .9]); B.add(box, M(x, y + .06, zz, 0, 1.7, .26, .5), '#6b4a2c'); for (let k = 0; k < 26; k++) B.add(bud, M(x - .75 + r() * 1.5, y + .24 + r() * .1, zz + (r() - .5) * .36, 0, .075), ['#d8553f', '#f0b43c', '#7fae3e', '#7fae3e'][k % 4]); } };

  B = things;
  if (kind === 'home') { beds(-2.3, 1.1); house(1.5, -.9, -.12); tree(-2.2, -.9, 1.12, '#5f8f33', '#d8402f'); tree(3.9, -2.4, .7, '#4d7f3a'); jetty(1.62); lamp(-.5, 2.2); }
  if (kind === 'plot') { house(1.7, -1.5, -.4, .92); beds(-1.9, -.2); tree(-3.3, -2.2, .8, '#6f9a3a', '#e88f3a'); tree(3.7, .9, .55, '#d98aa0'); lamp(.4, 2.4); }
  if (kind === 'plan') { tower(.4, -.8); tree(-2.6, .3, .7); jetty(1.35, 2.8); }
  if (kind === 'opros') { dome(0, -.5); tree(-3.2, -.9, .75); tree(3.2, -1.2, .66, '#4d7f3a'); lamp(-1.6, 2.6); lamp(1.7, 2.6); }
  if (kind === 'manifest') { tree(0, -.6, 1.75, '#5b8a30', '#e9a53a'); lamp(-1.8, 1.9); lamp(1.9, 1.8); }
  if (kind === 'avtor') { mill(-.9, -1); tree(2.3, -1.3, .8, '#6f9a3a'); jetty(1.0, 3); boat(6.3, 6.1, .7); }
  if (kind === 'far') { r() > .4 ? house(.8, -.4, .2) : tower(1, -.5); tree(-2, -.6, 1.2); lamp(0, 2.4); }
  B = land;
  // камни по берегу и трава
  for (let i = 0; i < 34; i++) { const a = r() * 6.2832, d = edge(a) * (.86 + r() * .16), x = Math.cos(a) * d, z = Math.sin(a) * d, s = .1 + r() * r() * .42; if (!free(x, z, clear.map(c => [c[0], c[1], c[2] + .3]))) continue; B.add(ico, M(x, H(x, z) + s * .15, z, r() * 6, s * 1.3, s * .8, s, r(), r()), '#8f887c', 0, 0, (C, v) => C.multiplyScalar(.75 + .4 * Math.abs(Math.sin(v.x * 31 + v.y * 17)))); }
  const gn = kind === 'far' ? 900 : 7000, g0 = B.p.length / 3; // трава — в конце сетки: лёгкий вид рисует её реже
  for (let i = 0; i < gn; i++) { const a = r() * 6.2832, d = Math.sqrt(r()) * edge(a) * .84, x = Math.cos(a) * d, z = Math.sin(a) * d, y = H(x, z); if (y < .66 || !free(x, z, clear)) continue; const h = .10 + r() * .17, w = .022, t = r() * 6.28, lx = (r() - .5) * .12, lz = (r() - .5) * .12, k = .7 + r() * .7, fl = r() < .022; const c = (fl ? lin(['#f6d7e0', '#ffd45c', '#e9695a', '#ffffff'][i % 4]) : mix(gr1, gr2, r())).map(v => v * k * (fl ? 1 : 1.15)), ww = fl ? .05 : w;
    B.tri([x - Math.cos(t) * w, y - .02, z - Math.sin(t) * w], [x + Math.cos(t) * w, y - .02, z + Math.sin(t) * w], [x + lx, y + h, z + lz], [0, 1, 0], fl ? gr1 : c, 1); if (fl) B.add(bud, M(x + lx, y + h, z + lz, 0, ww * .8), '#fff', 0, 0, C => C.setRGB(...c)); }
  return { geo: land.geo(), thin: g0 + Math.round((land.p.length / 3 - g0) * .4 / 3) * 3, things: things.geo(), lights };
}

export async function createSea(canvas, url = u => './' + u) {
  const R = new T.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  R.outputColorSpace = T.LinearSRGBColorSpace; R.autoClear = true;
  const L = new T.TextureLoader(), tex = u => L.loadAsync(url(u)).then(t => { t.wrapS = T.MirroredRepeatWrapping; t.wrapT = T.ClampToEdgeWrapping; t.minFilter = T.LinearMipmapLinearFilter; t.generateMipmaps = true; return t; });
  const [dusk, dawn] = await Promise.all([tex('dusk.jpg'), tex('dawn.jpg')]);
  const scene = new T.Scene(), cam = new T.PerspectiveCamera(46, 1, .05, 1500), fb = { value: new T.FramebufferTexture(4, 4) };
  const sun = new T.Vector3(Math.sin(SUN_AZ), .055, -Math.cos(SUN_AZ)).normalize(), GLOW = new T.Vector3(1.0, .52, .17);
  const U = { uDusk: { value: dusk }, uDawn: { value: dawn }, uT: { value: 0 }, uTime: { value: 0 }, uSun: { value: sun }, uGlow: { value: GLOW } };
  let lite = false; // лёгкий вид для слабой графики: вода проще, сетка реже, стекло без снимка кадра
  const mats = [], mat = (v, f, x = {}, o = {}) => { const m = new T.ShaderMaterial({ defines: lite ? { LITE: 1 } : {}, vertexShader: v, fragmentShader: f, uniforms: { ...U, ...x }, ...o }); mats.push(m); return m; };

  const dome = new T.Mesh(new T.SphereGeometry(1200, 48, 24), mat(`varying vec3 vD; void main(){ vD=position; gl_Position=projectionMatrix*viewMatrix*vec4(position+cameraPosition,1.); }`, COMMON + `varying vec3 vD; void main(){ gl_FragColor=vec4(tone(sky(normalize(vD),0.)),1.); }`, {}, { side: T.BackSide, depthWrite: false })); dome.frustumCulled = false; dome.renderOrder = -2; scene.add(dome);

  // вода: круг вокруг камеры, ближе — чаще
  const waterGeo = (RN, AN) => { const wp = new Float32Array((RN + 1) * AN * 3), wi = [];
  for (let i = 0; i <= RN; i++) for (let j = 0; j < AN; j++) { const r = i ? .12 * Math.pow(1200 / .12, i / RN) : 0, a = j / AN * 6.28318, o = (i * AN + j) * 3; wp[o] = Math.cos(a) * r; wp[o + 2] = Math.sin(a) * r; if (i < RN) { const b = i * AN + j, c = i * AN + (j + 1) % AN; wi.push(b, c, b + AN, c, c + AN, b + AN); } }
  const wg = new T.BufferGeometry(); wg.setAttribute('position', new T.BufferAttribute(wp, 3)); wg.setIndex(wi); return wg; };
  const W = { uRip: { value: ripples() }, uC: { value: new T.Vector2() }, uBot: { value: Array.from({ length: 5 }, () => new T.Vector4()) }, uRing: { value: new T.Vector4(0, 0, 0, 0) }, uIsl: { value: Array.from({ length: 8 }, () => new T.Vector4()) } };
  const water = new T.Mesh(waterGeo(200, 240), mat(WATER_V, WATER_F, W, { side: T.DoubleSide })); water.frustumCulled = false; scene.add(water);

  // бутылка, длина 1 → масштаб .62 м; ось y — к горлышку
  const prof = [[0, .03], [.06, .012], [.125, 0], [.15, .02], [.158, .06], [.158, .50], [.150, .56], [.120, .635], [.075, .70], [.055, .75], [.050, .86], [.050, .915], [.064, .92], [.066, .96], [.056, .972], [.046, .972]].map(p => new T.Vector2(...p));
  const curve = new T.SplineCurve(prof).getPoints(90), bg = new T.LatheGeometry(curve, 56);
  const solidU = { uHaze: { value: .0022 }, uEm: { value: 1 } }, noteU = { uHaze: { value: 0 }, uEm: { value: 1 } };
  const solid = (g, u) => new T.Mesh(g, mat(SOLID_V, SOLID_F, u, { side: T.DoubleSide }));
  const pb = new Build(); { // свёрнутая записка с бечёвкой
    const pts = []; for (let i = 0; i <= 60; i++) { const a = i / 60 * 6.2832 * 2.6, r = .034 + .0125 * a / 6.2832; pts.push([Math.cos(a) * r, Math.sin(a) * r]); }
    for (let i = 0; i < 60; i++) { const [a, b] = [pts[i], pts[i + 1]], n = [a[0] / Math.hypot(...a), 0, a[1] / Math.hypot(...a)], o = i > 36 ? 1 : .55, c = lin('#fbf0d4').map(v => v * o), q = [[a[0], .10, a[1]], [b[0], .10, b[1]], [b[0], .60, b[1]], [a[0], .60, a[1]]]; for (const t of [[0, 1, 2], [0, 2, 3]]) for (const k of t) { pb.p.push(...q[k]); pb.n.push(...n); pb.c.push(...c); pb.a.push(.04 + .20 * Math.max(0, 1 - Math.abs(q[k][1] - .30) * 3.4), .25); } }
    for (const y of [.33, .345, .36]) pb.add(new T.TorusGeometry(.0685, .0055, 6, 28), M(0, y, 0, 0, 1, 1, 1, Math.PI / 2), '#7b4a2a', .05); }
  const paperG = pb.geo();
  const cb = new Build(); cb.add(new T.CylinderGeometry(.050, .042, .13, 18), M(0, .965, 0), '#d9ab74', 0, 0, (C, v) => C.multiplyScalar(.8 + .45 * Math.abs(Math.sin(v.x * 190 + v.y * 143)))); 
  const corkG = cb.geo(); let copied = false;

  // мягкие огоньки
  const gc = document.createElement('canvas'); gc.width = gc.height = 64; const gx = gc.getContext('2d'), gg = gx.createRadialGradient(32, 32, 0, 32, 32, 32); gg.addColorStop(0, 'rgba(255,240,205,1)'); gg.addColorStop(.12, 'rgba(255,205,125,.62)'); gg.addColorStop(.4, 'rgba(255,160,70,.13)'); gg.addColorStop(1, 'rgba(255,140,50,0)'); gx.fillStyle = gg; gx.fillRect(0, 0, 64, 64);
  const gt = new T.CanvasTexture(gc), halos = [], halo = (s, parent, x, y, z) => { const h = new T.Sprite(new T.SpriteMaterial({ map: gt, blending: T.AdditiveBlending, depthWrite: false, transparent: true })); h.scale.setScalar(s); h.position.set(x, y, z); h.userData.s = s; h.renderOrder = 4; parent.add(h); halos.push(h); return h; };
  // стекло у каждой бутылки своё; кадр для преломления снимаем один раз
  const TINT = [[.10, .30, .24], [.08, .26, .32], [.30, .26, .12], [.12, .32, .16], [.22, .24, .26]], bottles = [];
  const addBottle = () => {
    const g = new T.Group(), gu = { uFb: fb, uA: { value: 1 }, uTint: { value: new T.Vector3(...TINT[bottles.length % 5]) } };
    const back = new T.Mesh(bg, mat(GLASS_V, '#define BACK\n' + GLASS_F, gu, { side: T.BackSide, transparent: true, depthWrite: false, blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneMinusSrcAlphaFactor })), front = new T.Mesh(bg, mat(GLASS_V, GLASS_F, gu, { transparent: true }));
    const paper = solid(paperG, noteU), cork = solid(corkG, noteU); back.renderOrder = 1; front.renderOrder = 3; g.add(back, front, paper, cork); scene.add(g);
    front.onBeforeRender = () => { if (copied || lite) return; copied = true; const s = R.getDrawingBufferSize(new T.Vector2()); if (fb.value.image.width !== s.x || fb.value.image.height !== s.y) { fb.value.dispose(); fb.value = new T.FramebufferTexture(s.x, s.y); for (const b of bottles) b.front.material.uniforms.uFb = fb; } R.copyFramebufferToTexture(fb.value); };
    const b = { g, paper, cork, front, tint: gu.uTint.value, halo: halo(1.15, g, 0, .36, 0) }; b.halo.userData.own = true; bottles.push(b); return b;
  };

  // острова
  const isles = [], addIsle = (kind, seed, x, z, s, ry = 0) => { const k = addIsle.c[kind + seed] ||= island(kind, seed), g = new T.Group(), up = new T.Group(); if (lite) k.geo.setDrawRange(0, k.thin); g.add(solid(k.geo, solidU), up); up.add(solid(k.things, solidU)); for (const l of k.lights) halo(l[3] * 1.1, up, l[0], l[1], l[2]); g.position.set(x, 0, z); g.scale.setScalar(s); g.rotation.y = ry; g.visible = false; scene.add(g); isles.push(g); g.userData = { kind, r: 7 * s, on: 0, up }; return g; }; addIsle.c = {};

  // лодка на воде и мост, который растёт доска за доской
  const addBoat = (sail, cargo) => { const b = new Build(); boatInto(b, M(0, 0, 0), sail, cargo); const m = solid(b.geo(), solidU); m.visible = false; scene.add(m); return m; };
  const addBridge = (ax, az, bx, bz) => {
    const b = new Build(), L = Math.hypot(bx - ax, bz - az), n = Math.round(L / .34), ry = -Math.atan2(bz - az, bx - ax), at = [], box = new T.BoxGeometry(1, 1, 1), sph = new T.SphereGeometry(1, 12, 8), h = u => .5 + Math.sin(u * Math.PI) * L * .075, W = M(ax, 0, az, ry);
    const A = (g, m, c, e) => b.add(g, new T.Matrix4().multiplyMatrices(W, m), c, e);
    for (let i = 0; i <= n; i++) { const u = i / n, x = u * L, y = h(u), sl = Math.atan((h(u + .01) - h(u - .01)) / (.02 * L)); A(box, M(x, y, 0, 0, .29, .07, 1.35, 0, sl), i % 2 ? '#b98550' : '#a87442');
      for (const k of [-1, 1]) { A(box, M(x, y + .78, k * .64, 0, .36, .05, .05, 0, sl), '#d8bd8a'); if (i % 4 === 0) A(box, M(x, y + .38, k * .64, 0, .08, .86, .08), '#7d5630'); if (i % 12 === 6) A(sph, M(x, y + .95, k * .64, 0, .11), '#ffe2a8', 1.6); }
      at.push(b.p.length / 3); }
    const m = solid(b.geo(), solidU); m.visible = false; m.frustumCulled = false; scene.add(m); m.grow = f => { m.visible = f > 0; m.geometry.setDrawRange(0, at[Math.max(0, Math.min(n, Math.round(f * n)))]); }; return m;
  };

  // брызги
  const DN = 70, dp = new Float32Array(DN * 3).fill(-99), dv = Array.from({ length: DN }, () => [0, 0, 0, 0]), dg = new T.BufferGeometry(); dg.setAttribute('position', new T.BufferAttribute(dp, 3));
  const drops = new T.Points(dg, new T.PointsMaterial({ color: 0xdfeef0, size: .022, transparent: true, opacity: .75, depthWrite: false })); drops.frustumCulled = false; drops.renderOrder = 5; scene.add(drops); let di = 0;
  const splash = (x, y, z, n, v) => { for (let i = 0; i < n; i++) { const a = Math.random() * 6.28, q = Math.random() * v * .45; dp.set([x + Math.cos(a) * .08, y, z + Math.sin(a) * .08], di * 3); dv[di] = [Math.cos(a) * q, v * (.35 + Math.random() * .65), Math.sin(a) * q, 1.6]; di = (di + 1) % DN; } };

  /* Точек на экране планшета втрое больше, чем на телефоне, а графика та же: на касании держим общий предел — около миллиона точек.
     Не успеваем — сначала лёгкий вид, потом рисуем мельче (q) */
  const touch = matchMedia('(pointer:coarse)').matches, MIN = touch ? .6 : .7, GOOD = 27; let pr = 1, q = 1, sum = 0, n = 0, skip = 0, avg = 0;
  const size = () => { const w = canvas.clientWidth || innerWidth, h = canvas.clientHeight || innerHeight; pr = Math.max(MIN, q * Math.min(devicePixelRatio || 1, 1.75, touch ? Math.sqrt(1.15e6 / (w * h)) : 9)); R.setPixelRatio(pr); R.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); }; addEventListener('resize', size); size();
  const toLite = () => { if (lite) return; lite = true; document.documentElement.classList.add('lite'); for (const m of mats) { m.defines.LITE = 1; m.needsUpdate = true; } water.geometry.dispose(); water.geometry = waterGeo(120, 132); W.uRip.value.anisotropy = 2; W.uRip.value.needsUpdate = true; for (const k of Object.values(addIsle.c)) k.geo && k.geo.setDrawRange(0, k.thin); };
  const smaller = ms => { q *= Math.min(.88, Math.max(.6, Math.sqrt(22 / ms))); size(); };
  const api = {
    T, R, scene, cam, U, W, bottles, addBottle, TINT, noteU, solidU, isles, addIsle, addBoat, addBridge, halo, splash, size, time: 0,
    ring: (x, z) => W.uRing.value.set(x, z, 0, 1),
    frame(dt) {
      api.time += dt; U.uTime.value = api.time; const t = api.time;
      W.uC.value.set(cam.position.x, cam.position.z); const rg = W.uRing.value; if (rg.w > 0) { rg.z += dt; rg.w = Math.max(0, 1 - rg.z / 3.2); }
      isles.sort((a, b) => a.position.distanceToSquared(cam.position) - b.position.distanceToSquared(cam.position)); let k = 0;
      for (const g of isles) if (g.visible && k < 8) W.uIsl.value[k++].set(g.position.x, g.position.z, g.userData.r, g.userData.on); while (k < 8) W.uIsl.value[k++].set(0, 0, 1, 0);
      const dim = 1 - U.uT.value * .5; halos.forEach((h, i) => { if (!h.userData.own) h.material.opacity = dim * (.8 + .2 * Math.sin(t * 2.1 + i * 1.7)); });
      for (let i = 0; i < DN; i++) { const v = dv[i]; if (v[3] <= 0) continue; v[3] -= dt; v[1] -= 6.5 * dt; dp[i * 3] += v[0] * dt; dp[i * 3 + 1] += v[1] * dt; dp[i * 3 + 2] += v[2] * dt; if (v[3] <= 0) dp[i * 3 + 1] = -99; } dg.attributes.position.needsUpdate = true;
      copied = false; R.render(scene, cam);
    },
    get lite() { return lite; }, get pr() { return pr; }, toLite,
    get weak() { return lite && pr <= MIN && avg > 66; },
    // под заставкой: несколько пробных кадров, чтобы море сразу открылось в подходящем виде
    tune() {
      const gl = R.getContext(), px = new Uint8Array(4), shot = () => { const t = performance.now(); api.frame(0); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); return performance.now() - t; }, probe = () => { shot(); const a = shot(); return a > 90 ? a : Math.min(a, shot(), shot()); };
      const lim = touch ? 24 : 40; let ms = probe(); if (ms > lim) { toLite(); ms = probe(); } for (let i = 0; i < 3 && ms > lim && pr > MIN; i++) { smaller(ms); ms = probe(); }
      return ms;
    },
    // по ходу: раз в секунду смотрим на средний кадр
    adapt(ms) {
      if (ms > 1000 || skip-- > 0) return; sum += ms; if (++n < 5 || sum < 900) return; avg = sum / n; sum = n = 0;
      if (avg <= GOOD) return; if (!lite && avg > 34) toLite(); else if (pr > MIN) smaller(avg); else return void toLite(); skip = 4;
    }
  };
  return api;
}
