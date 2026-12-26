// Firestore en memoria para pruebas. Persiste en localStorage para que el catálogo vea lo que publica la app.
const KEY = '__fbm';
const W = window;
W.__fb ||= { store: JSON.parse(localStorage.getItem(KEY) || '{}'), subs: new Set(), writes: 0, reads: 0, fail: null };
const B = W.__fb;
const save = () => localStorage.setItem(KEY, JSON.stringify(B.store));
const err = (code, msg) => Object.assign(new Error(msg), { code });
const clone = o => o === undefined ? undefined : JSON.parse(JSON.stringify(o));
function checkVal(v, path) {
  if (v === undefined) throw err('invalid-argument', `Function setDoc() called with invalid data. Unsupported field value: undefined (found in field ${path})`);
  if (typeof v === 'number' && !isFinite(v)) return;
  if (v && typeof v === 'object') for (const [k, x] of Object.entries(v)) checkVal(x, path ? path + '.' + k : k);
}
export const getFirestore = app => ({ app });
export const initializeFirestore = (app, o) => ({ app });
export const persistentLocalCache = o => ({}), persistentMultipleTabManager = () => ({});
export const collection = (db, col) => ({ t: 'col', col });
export const doc = (db, col, id) => ({ t: 'doc', col, id: String(id) });
export const where = (f, op, v) => ({ k: 'w', f, op, v });
export const orderBy = (f, d = 'asc') => ({ k: 'o', f, d });
export const limit = n => ({ k: 'l', n });
export const query = (ref, ...cons) => ({ t: 'q', col: ref.col, cons: [...(ref.cons || []), ...cons] });
const get = (o, f) => f.split('.').reduce((a, k) => a?.[k], o);
function run(ref) {
  if (B.fail) throw err(B.fail, 'mock failure');
  let ds = Object.entries(B.store[ref.col] || {}).map(([id, d]) => ({ id, d }));
  for (const c of ref.cons || []) {
    if (c.k === 'w') ds = ds.filter(({ d }) => { const x = get(d, c.f);
      switch (c.op) { case '==': return x === c.v; case '>=': return x >= c.v; case '<=': return x <= c.v; case '>': return x > c.v; case '<': return x < c.v; case 'in': return c.v.includes(x); case 'array-contains': return (x || []).includes(c.v); default: throw err('invalid-argument', 'op ' + c.op); } });
  }
  const os = (ref.cons || []).filter(c => c.k === 'o');
  if (os.length) ds.sort((a, b) => { for (const o of os) { const x = get(a.d, o.f), y = get(b.d, o.f); if (x !== y) return (x < y ? -1 : 1) * (o.d === 'desc' ? -1 : 1); } return 0; });
  if (os.length) ds = ds.filter(({ d }) => os.every(o => get(d, o.f) !== undefined));
  const l = (ref.cons || []).find(c => c.k === 'l'); if (l) ds = ds.slice(0, l.n);
  B.reads += ds.length || 1;
  return { docs: ds.map(({ id, d }) => ({ id, data: () => clone(d), exists: () => true })), size: ds.length, empty: !ds.length };
}
function docSnap(ref) { if (B.fail) throw err(B.fail, 'mock failure'); const d = B.store[ref.col]?.[ref.id]; B.reads++; return { id: ref.id, exists: () => d !== undefined, data: () => clone(d) }; }
const snapOf = ref => ref.t === 'doc' ? docSnap(ref) : run(ref);
function notify() { for (const s of B.subs) queueMicrotask(() => { try { s.cb(snapOf(s.ref)); } catch (e) { s.e ? s.e(e) : console.error(e); } }); }
export function onSnapshot(ref, cb, e) {
  const s = { ref, cb, e }; B.subs.add(s);
  setTimeout(() => { if (!B.subs.has(s)) return; try { cb(snapOf(ref)); } catch (x) { e ? e(x) : console.error(x); } }, 20);
  return () => B.subs.delete(s);
}
export const getDocs = async ref => run(ref);
export const getDoc = async ref => docSnap(ref);
function apply(ops) {
  for (const o of ops) {
    if (o.op === 'set') {
      checkVal(o.data, '');
      const sz = JSON.stringify(o.data).length; if (sz > 1048487) throw err('invalid-argument', `Document ${o.ref.col}/${o.ref.id} cannot be written because its size (${sz} bytes) exceeds the maximum allowed size of 1,048,576 bytes.`);
    }
  }
  if (ops.length > 500) throw err('invalid-argument', 'maximum 500 writes allowed per request');
  for (const o of ops) { (B.store[o.ref.col] ||= {}); if (o.op === 'set') B.store[o.ref.col][o.ref.id] = clone(o.data); else delete B.store[o.ref.col][o.ref.id]; }
  B.writes += ops.length; save(); notify();
}
export function writeBatch() { const ops = []; return { set(ref, data) { ops.push({ op: 'set', ref, data }); }, delete(ref) { ops.push({ op: 'del', ref }); }, async commit() { if (B.fail) throw err(B.fail, 'mock failure'); apply(ops); } }; }
// Como el Firestore real: si un documento leído cambió antes de guardar, repite la transacción (hasta 5 veces).
export async function runTransaction(db, fn) {
  for (let i = 0; i < 5; i++) {
    const ops = [], vistos = [], foto = r => JSON.stringify(B.store[r.col]?.[r.id]);
    const tx = { get: async r => { vistos.push([r, foto(r)]); return docSnap(r); }, set(r, d) { ops.push({ op: 'set', ref: r, data: d }); return tx; }, delete(r) { ops.push({ op: 'del', ref: r }); return tx; } };
    const r = await fn(tx); if (vistos.some(([r, f]) => foto(r) !== f)) continue;
    apply(ops); return r;
  }
  throw err('aborted', 'mock: demasiados conflictos');
}
