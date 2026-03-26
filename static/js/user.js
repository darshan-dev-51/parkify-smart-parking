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

// ─── PARKING SLOTS PAGE (2D Top-Down View) ────────────────────
let _slotRefreshInterval = null;

function initParkingSlots() {
  const user = requireAuth('user');
  if (!user) return;

  // Clear any previous refresh interval
  if (_slotRefreshInterval) clearInterval(_slotRefreshInterval);

  renderSlotGrid(user);

  // Filter listeners
  const zoneFilter = document.getElementById('zone-filter');
  const typeFilter = document.getElementById('type-filter');
  if (zoneFilter) zoneFilter.addEventListener('change', () => renderSlotGrid(user));
  if (typeFilter) typeFilter.addEventListener('change', () => renderSlotGrid(user));

  // Auto-refresh every 10 seconds
  _slotRefreshInterval = setInterval(() => renderSlotGrid(user), 10000);
}

function renderSlotGrid(user) {
  const grid = document.getElementById('slot-grid');
  if (!grid) return;

  const allSlots = JSON.parse(localStorage.getItem('parkify_slots') || '[]');
  const zoneFilter = document.getElementById('zone-filter')?.value || 'all';
  const typeFilter = document.getElementById('type-filter')?.value || 'all';

  // Filter slots
  let slots = allSlots;
  if (zoneFilter !== 'all') slots = slots.filter(s => s.zone === zoneFilter);
  if (typeFilter !== 'all') slots = slots.filter(s => s.type === typeFilter);

  // Update counters
  const countAvail = document.getElementById('count-available');
  const countOccup = document.getElementById('count-occupied');
  const countReserve = document.getElementById('count-reserved');
  if (countAvail) countAvail.textContent = allSlots.filter(s => s.status === 'available').length;
  if (countOccup) countOccup.textContent = allSlots.filter(s => s.status === 'occupied').length;
  if (countReserve) countReserve.textContent = allSlots.filter(s => s.status === 'reserved').length;

  if (!slots.length) {
    grid.innerHTML = `<div class="empty-state"><i class="fas fa-parking"></i><h4>No slots found</h4><p>Try changing filter options.</p></div>`;
    return;
  }

  // Group by zone
  const zones = {};
  slots.forEach(s => {
    if (!zones[s.zone]) zones[s.zone] = [];
    zones[s.zone].push(s);
  });

  // Vehicle type icons
  const typeIcon = { car: 'fa-car', bike: 'fa-motorcycle', suv: 'fa-truck-pickup' };
  const statusIcon = {
    available: 'fa-square-parking',
    occupied: 'fa-car-side',
    reserved: 'fa-clock',
    maintenance: 'fa-wrench'
  };

  let html = '<div class="parking-lot">';

  Object.keys(zones).sort().forEach(zone => {
    const zoneSlots = zones[zone];
    // Split into two rows (top and bottom) facing the road
    const half = Math.ceil(zoneSlots.length / 2);
    const topRow = zoneSlots.slice(0, half);
    const bottomRow = zoneSlots.slice(half);

    html += `<div class="parking-zone">`;
    html += `<div class="parking-zone-header">`;
    html += `<span class="parking-zone-badge">ZONE ${zone}</span>`;
    html += `<span class="parking-zone-label">${zoneSlots.length} slots</span>`;
    html += `</div>`;

    // Lane layout
    html += `<div class="parking-lane">`;

    // Top row (cars face down toward road)
    html += `<div class="parking-row top">`;
    topRow.forEach(s => {
      const icon = s.status === 'occupied' ? typeIcon[s.type] || 'fa-car' : statusIcon[s.status] || 'fa-square-parking';
      const clickable = s.status === 'available' ? `onclick="openBookSlot('${s.id}', '${s.zone}', '${s.type}')"` : '';
      html += `<div class="parking-slot ${s.status}" ${clickable} title="${s.id} — ${s.type} — ${s.status}">`;
      html += `<div class="parking-slot-icon"><i class="fas ${icon}"></i></div>`;
      html += `<div class="parking-slot-code">${s.id}</div>`;
      html += `<div class="parking-slot-type">${s.type}</div>`;
      html += `</div>`;
    });
    html += `</div>`;

    // Road
    html += `<div class="parking-road"><span class="parking-road-label">← Driveway →</span></div>`;

    // Bottom row (cars face up toward road)
    html += `<div class="parking-row bottom">`;
    bottomRow.forEach(s => {
      const icon = s.status === 'occupied' ? typeIcon[s.type] || 'fa-car' : statusIcon[s.status] || 'fa-square-parking';
      const clickable = s.status === 'available' ? `onclick="openBookSlot('${s.id}', '${s.zone}', '${s.type}')"` : '';
      html += `<div class="parking-slot ${s.status}" ${clickable} title="${s.id} — ${s.type} — ${s.status}">`;
      html += `<div class="parking-slot-icon"><i class="fas ${icon}"></i></div>`;
      html += `<div class="parking-slot-code">${s.id}</div>`;
      html += `<div class="parking-slot-type">${s.type}</div>`;
      html += `</div>`;
    });
    html += `</div>`;

    html += `</div>`; // lane
    html += `</div>`; // zone
  });

  html += '</div>'; // parking-lot
  grid.innerHTML = html;
}

// Open the booking modal for a specific slot
function openBookSlot(slotCode, zone, slotType) {
  const slotIdInput = document.getElementById('book-slot-id');
  const slotLabel = document.getElementById('book-slot-label');
  if (slotIdInput) slotIdInput.value = slotCode;
  if (slotLabel) slotLabel.textContent = `${slotCode} (Zone ${zone} — ${slotType})`;

  // Populate vehicle dropdown
  const select = document.getElementById('book-vehicle-select');
  if (select) {
    const user = getCurrentUser();
    const vehicles = JSON.parse(localStorage.getItem('parkify_vehicles') || '[]')
      .filter(v => String(v.userId) === String(user?.id));
    select.innerHTML = vehicles.length
      ? vehicles.map(v => `<option value="${v.id}">${v.plate} — ${v.make} ${v.model} (${v.type})</option>`).join('')
      : `<option value="">No vehicles registered</option>`;
  }

  showModal('book-modal');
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