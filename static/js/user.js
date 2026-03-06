// ============================================================
// PARKIFY - user.js
// All user panel logic (API-based wallet, instant update)
// ============================================================

// ─── USER DASHBOARD ──────────────────────────────────────────
function initUserDashboard() {
  const user = requireAuth('user'); 
  if (!user) return;

  const vehicles = JSON.parse(localStorage.getItem('parkify_vehicles') || '[]')
    .filter(v => v.userId === user.id);

  const history = JSON.parse(localStorage.getItem('parkify_history') || '[]')
    .filter(h => h.userId === user.id);

  const slots = JSON.parse(localStorage.getItem('parkify_slots') || '[]');
  const available = slots.filter(s => s.status === 'available').length;

  // Load wallet from API
  fetch('/api/wallet')
    .then(res => res.json())
    .then(data => {
      const el = document.getElementById('stat-wallet');
      if (el) el.textContent = formatCurrency(data.balance);
    });

  document.getElementById('stat-vehicles').textContent = vehicles.length;
  document.getElementById('stat-slots').textContent = available;
  document.getElementById('stat-sessions').textContent =
    history.filter(h => h.status === 'completed').length;
}

// ─── VEHICLES PAGE ────────────────────────────────────────────
function initVehicles() {
  const user = requireAuth('user'); 
  if (!user) return;

  loadVehicleTable(user);
}

function loadVehicleTable(user) {
  const vehicles = JSON.parse(localStorage.getItem('parkify_vehicles') || '[]')
    .filter(v => v.userId === user.id);

  const tbody = document.getElementById('vehicles-tbody');
  if (!tbody) return;

  tbody.innerHTML = vehicles.length
    ? vehicles.map(v => `
      <tr>
        <td>${v.plate}</td>
        <td>${v.make} ${v.model}</td>
        <td>${v.type}</td>
        <td>${v.color}</td>
        <td>${v.rfid}</td>
      </tr>`).join('')
    : `<tr><td colspan="5">No vehicles</td></tr>`;
}

// ─── WALLET PAGE (FIXED - no duplicate listener) ─────────────
function initWallet() {
  const user = requireAuth('user');
  if (!user) return;

  loadWalletFromAPI();
  loadTransactionsFromAPI();

  // Top-up form is handled by backend_bridge.js
  // Don't attach listener here - it causes conflicts
}

// Refresh wallet UI after top-up (called by backend_bridge.js)
function refreshWalletUI(user) {
  loadWalletFromAPI();
  loadTransactionsFromAPI();
}

// Load wallet balance from backend
function loadWalletFromAPI() {
  fetch('/api/wallet')
    .then(res => res.json())
    .then(data => {
      const el = document.getElementById('wallet-balance');
      if (el) el.textContent = data.balance;
    })
    .catch(err => console.error("Wallet load error:", err));
}

// Load transactions from backend
function loadTransactionsFromAPI() {
  fetch('/api/transactions')
    .then(res => res.json())
    .then(data => {
      const tbody = document.getElementById('tx-tbody');
      if (!tbody) return;

      tbody.innerHTML = '';

      data.forEach(tx => {
        const row = `
          <tr>
            <td>${tx.id}</td>
            <td>${tx.description}</td>
            <td>${tx.tx_type}</td>
            <td>₹${tx.amount}</td>
            <td>${tx.method}</td>
            <td>₹${tx.balance}</td>
            <td>${tx.date}</td>
          </tr>
        `;
        tbody.innerHTML += row;
      });
    })
    .catch(err => console.error("Transaction load error:", err));
}

// ─── HISTORY PAGE ─────────────────────────────────────────────
function initHistory() {
  const user = requireAuth('user'); 
  if (!user) return;

  fetch('/api/history')
    .then(res => res.json())
    .then(data => {
      const tbody = document.getElementById('history-tbody');
      if (!tbody) return;

      tbody.innerHTML = data.length
        ? data.map(h => `
          <tr>
            <td>${h.slot}</td>
            <td>${h.vehicle}</td>
            <td>${h.entry}</td>
            <td>${h.exit}</td>
            <td>${h.charge}</td>
          </tr>`).join('')
        : `<tr><td colspan="5">No history</td></tr>`;
    });
}

// ─── SETTINGS PAGE ────────────────────────────────────────────
function initSettings() {
  const user = requireAuth('user'); 
  if (!user) return;
}

// ─── MODAL HELPERS ────────────────────────────────────────────
function showModal(id) {
  const el = document.getElementById(id);
  if (el) {
    el.classList.add('show');
    document.body.style.overflow = 'hidden';
  }
}

function closeModal(id) {
  const el = document.getElementById(id);
  if (el) {
    el.classList.remove('show');
    document.body.style.overflow = '';
  }
}