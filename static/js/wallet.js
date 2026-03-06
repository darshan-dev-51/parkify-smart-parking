// ============================================================
// PARKIFY - wallet.js
// Wallet utilities (core logic in user.js and admin.js)
// ============================================================

function getUserBalance(userId) {
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  const u = users.find(x => x.id === userId);
  return u ? (u.wallet || 0) : 0;
}

function addFunds(userId, amount, method) {
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  const idx = users.findIndex(u => u.id === userId);
  if (idx === -1) return false;
  users[idx].wallet = (users[idx].wallet || 0) + amount;
  localStorage.setItem('parkify_users', JSON.stringify(users));
  const txs = JSON.parse(localStorage.getItem('parkify_transactions') || '[]');
  txs.push({ id: generateId('tx'), userId, type: 'credit', amount, method, desc: 'Wallet Top-up', date: new Date().toISOString(), balance: users[idx].wallet });
  localStorage.setItem('parkify_transactions', JSON.stringify(txs));
  return true;
}

function deductFunds(userId, amount, description) {
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  const idx = users.findIndex(u => u.id === userId);
  if (idx === -1) return false;
  if ((users[idx].wallet || 0) < amount) return false;
  users[idx].wallet -= amount;
  localStorage.setItem('parkify_users', JSON.stringify(users));
  const txs = JSON.parse(localStorage.getItem('parkify_transactions') || '[]');
  txs.push({ id: generateId('tx'), userId, type: 'debit', amount, method: 'Wallet', desc: description, date: new Date().toISOString(), balance: users[idx].wallet });
  localStorage.setItem('parkify_transactions', JSON.stringify(txs));
  return true;
}
