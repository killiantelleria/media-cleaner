/* The sign-in page of the built-in password login (only used when there is no gate). */
const [f, p, msg, go] = ['f', 'p', 'msg', 'go'].map(id => document.getElementById(id));
f.addEventListener('submit', async e => {
 e.preventDefault(); go.disabled = true; msg.textContent = '';
 try {
  const r = await fetch('api/login', {method: 'POST', headers: {'X-Cleaner': '1', 'Content-Type': 'application/json'}, body: JSON.stringify({password: p.value})});
  if (r.ok) return location.replace('./');
  const wait = Math.ceil((Number(r.headers.get('Retry-After')) || 60) / 60);
  msg.textContent = r.status === 401 ? 'Wrong password.' : r.status === 429 ? 'Too many tries. Wait ' + wait + (wait === 1 ? ' minute' : ' minutes') + ' and try again.' : 'Sign-in was refused (' + r.status + ').';
 } catch (err) { msg.textContent = 'The cleaner did not answer.'; }
 go.disabled = false; p.select();
});
