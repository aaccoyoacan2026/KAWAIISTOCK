const W = window; W.__fbAuth ||= { user: JSON.parse(localStorage.getItem('__fbu') || 'null'), cbs: new Set() };
const A = W.__fbAuth;
const fire = () => A.cbs.forEach(cb => setTimeout(() => cb(A.user), 10));
export const getAuth = app => ({ app });
export function onAuthStateChanged(auth, cb) { A.cbs.add(cb); setTimeout(() => cb(A.user), 30); return () => A.cbs.delete(cb); }
export async function signInWithEmailAndPassword(auth, email, pw) {
  if (pw !== 'test1234') throw Object.assign(new Error('Firebase: Error (auth/invalid-credential).'), { code: 'auth/invalid-credential' });
  A.user = { email, uid: 'u_' + email.length }; localStorage.setItem('__fbu', JSON.stringify(A.user)); fire(); return { user: A.user };
}
export async function signOut() { A.user = null; localStorage.removeItem('__fbu'); fire(); }
export async function sendPasswordResetEmail() {}
