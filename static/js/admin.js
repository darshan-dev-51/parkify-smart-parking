// ============================================================
// PARKIFY - admin.js
// All admin panel logic
// ============================================================

// ─── ADMIN DASHBOARD ─────────────────────────────────────────
function initAdminDashboard() {
  requireAuth('admin');
  const users    = JSON.parse(localStorage.getItem('parkify_users') || '[]').filter(u => u.role !== 'admin');
  const vehicles = JSON.parse(localStorage.getItem('parkify_vehicles') || '[]');
  const slots    = JSON.parse(localStorage.getItem('parkify_slots') || '[]');
  const txs      = JSON.parse(localStorage.getItem('parkify_transactions') || '[]');
  const history  = JSON.parse(localStorage.getItem('parkify_history') || '[]');

  const occupied  = slots.filter(s => s.status === 'occupied').length;
  const available = slots.filter(s => s.status === 'available').length;
  const revenue   = txs.filter(t => t.type === 'debit').reduce((s, t) => s + t.amount, 0);

  document.getElementById('stat-users')    && (document.getElementById('stat-users').textContent    = users.length);
  document.getElementById('stat-vehicles') && (document.getElementById('stat-vehicles').textContent = vehicles.length);
  document.getElementById('stat-occupied') && (document.getElementById('stat-occupied').textContent = `${occupied}/${slots.length}`);
  document.getElementById('stat-revenue')  && (document.getElementById('stat-revenue').textContent  = formatCurrency(revenue));

  // Occupancy progress
  const pct = slots.length ? Math.round((occupied / slots.length) * 100) : 0;
  const fill = document.getElementById('occupancy-fill');
  if (fill) { fill.style.width = pct + '%'; document.getElementById('occupancy-pct').textContent = pct + '%'; }

  // Revenue chart (last 7 days)
  renderAdminRevenueChart(txs);
  // Recent activities
  renderRecentActivity(history, users, vehicles);
  // Live slot status
  renderMiniSlotMap(slots);
}

function renderAdminRevenueChart(txs) {
  const canvas = document.getElementById('revenue-chart');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const W = canvas.width, H = canvas.height;
  // Group by last 7 days
  const days = [];
  for (let i = 6; i >= 0; i--) {
    const d = new Date(); d.setDate(d.getDate() - i);
    days.push({ label: d.toLocaleDateString('en-IN', { weekday: 'short' }), date: d.toISOString().slice(0, 10), val: 0 });
  }
  txs.filter(t => t.type === 'debit').forEach(t => {
    const d = days.find(x => x.date === t.date?.slice(0, 10));
    if (d) d.val += t.amount;
  });
  // Fallback demo values
  if (days.every(d => d.val === 0)) {
    const demo = [120, 240, 90, 310, 180, 420, 270];
    days.forEach((d, i) => d.val = demo[i]);
  }
  const max = Math.max(...days.map(d => d.val), 1);
  ctx.clearRect(0, 0, W, H);
  const pad = 40, barW = (W - pad * 2) / (days.length * 1.5);
  const grad = ctx.createLinearGradient(0, 0, 0, H);
  grad.addColorStop(0, '#845ef7');
  grad.addColorStop(1, 'rgba(132,94,247,0.1)');
  days.forEach((d, i) => {
    const x = pad + i * ((W - pad * 2) / days.length);
    const barH = ((d.val / max) * (H - 60));
    const y = H - 30 - barH;
    ctx.fillStyle = grad;
    const r = 5;
    ctx.beginPath();
    ctx.moveTo(x + r, y); ctx.lineTo(x + barW - r, y);
    ctx.arcTo(x + barW, y, x + barW, y + r, r);
    ctx.lineTo(x + barW, y + barH);
    ctx.lineTo(x, y + barH);
    ctx.arcTo(x, y, x + r, y, r);
    ctx.closePath();
    ctx.fill();
    // label
    ctx.fillStyle = 'var(--text-muted, #6b7a8d)';
    ctx.font = '10px Poppins';
    ctx.textAlign = 'center';
    ctx.fillText(d.label, x + barW / 2, H - 12);
    ctx.fillStyle = '#845ef7';
    ctx.font = 'bold 9px Poppins';
    ctx.fillText('₹' + d.val, x + barW / 2, y - 4);
  });
}

function renderRecentActivity(history, users, vehicles) {
  const el = document.getElementById('recent-activity');
  if (!el) return;
  const recent = history.sort((a, b) => new Date(b.entryTime) - new Date(a.entryTime)).slice(0, 6);
  el.innerHTML = recent.map(h => {
    const u = users.find(x => x.id === h.userId);
    const v = vehicles.find(x => x.id === h.vehicleId);
    return `<div class="activity-item">
      <div class="activity-avatar">${u ? u.avatar : '?'}</div>
      <div class="activity-info">
        <strong>${u ? u.name : 'Unknown'}</strong>
        <span>${h.status === 'active' ? 'Parked at' : 'Left'} slot ${h.slotId} — ${v ? v.plate : '—'}</span>
      </div>
      <div class="activity-time">${timeSince(h.status === 'active' ? h.entryTime : (h.exitTime || h.entryTime))}</div>
    </div>`;
  }).join('') || '<div class="empty-state"><p>No activity yet.</p></div>';
}

function renderMiniSlotMap(slots) {
  const el = document.getElementById('mini-slot-map');
  if (!el) return;
  const sample = slots.slice(0, 20);
  el.innerHTML = sample.map(s => `<div class="mini-slot ${s.status}" title="Slot ${s.id} — ${s.status}"></div>`).join('');
}

// ─── ADMIN USERS ──────────────────────────────────────────────
let userPage = 1;
function initAdminUsers() {
  requireAuth('admin');
  loadUserTable(1);
  document.getElementById('user-search')?.addEventListener('input', () => loadUserTable(1));
  document.getElementById('user-status-filter')?.addEventListener('change', () => loadUserTable(1));
}

function loadUserTable(page) {
  userPage = page;
  const search = document.getElementById('user-search')?.value.toLowerCase() || '';
  const status = document.getElementById('user-status-filter')?.value || 'all';
  let users = JSON.parse(localStorage.getItem('parkify_users') || '[]').filter(u => u.role !== 'admin');
  if (search) users = users.filter(u => u.name.toLowerCase().includes(search) || u.email.toLowerCase().includes(search));
  if (status !== 'all') users = users.filter(u => u.status === status);
  const perPage = 10, start = (page - 1) * perPage;
  const paged = users.slice(start, start + perPage);
  const vehicles = JSON.parse(localStorage.getItem('parkify_vehicles') || '[]');
  const history = JSON.parse(localStorage.getItem('parkify_history') || '[]');
  const tbody = document.getElementById('users-tbody');
  if (!tbody) return;
  tbody.innerHTML = paged.length ? paged.map(u => {
    const uveh = vehicles.filter(v => v.userId === u.id).length;
    const usess = history.filter(h => h.userId === u.id && h.status === 'completed').length;
    return `<tr>
      <td><div class="user-info-cell"><div class="user-avatar-sm">${u.avatar}</div><div><strong>${u.name}</strong><span>${u.email}</span></div></div></td>
      <td>${u.phone || '—'}</td>
      <td>${formatCurrency(u.wallet || 0)}</td>
      <td>${uveh}</td>
      <td>${usess}</td>
      <td><span class="badge ${u.status === 'active' ? 'badge-success' : 'badge-danger'}">${u.status}</span></td>
      <td>${formatDate(u.createdAt)}</td>
      <td><div class="action-btns">
        <button class="btn btn-outline btn-icon btn-sm" onclick="viewUser('${u.id}')" title="View"><i class="fas fa-eye"></i></button>
        <button class="btn ${u.status === 'active' ? 'btn-warning' : 'btn-primary'} btn-icon btn-sm" onclick="toggleUserStatus('${u.id}')" title="${u.status === 'active' ? 'Deactivate' : 'Activate'}"><i class="fas fa-${u.status === 'active' ? 'ban' : 'check'}"></i></button>
        <button class="btn btn-danger btn-icon btn-sm" onclick="deleteUser('${u.id}')" title="Delete"><i class="fas fa-trash"></i></button>
      </div></td>
    </tr>`;
  }).join('') : `<tr><td colspan="8"><div class="empty-state"><i class="fas fa-users"></i><h4>No users found</h4></div></td></tr>`;
  document.getElementById('user-count') && (document.getElementById('user-count').textContent = `${users.length} users`);
  const pgCont = document.getElementById('users-pagination');
  if (pgCont) renderPagination(pgCont, users.length, page, perPage, `function(p){loadUserTable(p)}`);
}

function viewUser(id) {
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  const vehicles = JSON.parse(localStorage.getItem('parkify_vehicles') || '[]');
  const history = JSON.parse(localStorage.getItem('parkify_history') || '[]');
  const u = users.find(x => x.id === id);
  if (!u) return;
  const uveh = vehicles.filter(v => v.userId === id);
  const uhist = history.filter(h => h.userId === id && h.status === 'completed');
  const totalSpent = uhist.reduce((s, h) => s + h.charge, 0);
  document.getElementById('view-user-content').innerHTML = `
    <div style="display:flex;align-items:center;gap:16px;margin-bottom:20px;">
      <div class="user-avatar-sm" style="width:56px;height:56px;font-size:1.2rem;">${u.avatar}</div>
      <div><h3 style="margin:0;">${u.name}</h3><span style="color:var(--text-muted);">${u.email}</span></div>
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:16px;">
      <div class="info-row"><span class="il">Phone</span><span class="iv">${u.phone || '—'}</span></div>
      <div class="info-row"><span class="il">Status</span><span class="badge ${u.status === 'active' ? 'badge-success' : 'badge-danger'}">${u.status}</span></div>
      <div class="info-row"><span class="il">Wallet</span><span class="iv">${formatCurrency(u.wallet || 0)}</span></div>
      <div class="info-row"><span class="il">Joined</span><span class="iv">${formatDate(u.createdAt)}</span></div>
      <div class="info-row"><span class="il">Vehicles</span><span class="iv">${uveh.length}</span></div>
      <div class="info-row"><span class="il">Total Spent</span><span class="iv">${formatCurrency(totalSpent)}</span></div>
    </div>
    <div style="font-size:0.82rem;font-weight:600;margin-bottom:8px;">Vehicles</div>
    ${uveh.map(v => `<div style="background:var(--bg);border-radius:8px;padding:8px 12px;margin-bottom:6px;font-size:0.82rem;display:flex;justify-content:space-between;"><span><strong>${v.plate}</strong> — ${v.make} ${v.model}</span><span class="badge ${v.status === 'active' ? 'badge-success' : 'badge-danger'}">${v.status}</span></div>`).join('') || '<p style="font-size:0.82rem;color:var(--text-muted);">No vehicles</p>'}
  `;
  showModal('view-user-modal');
}

function toggleUserStatus(id) {
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  const idx = users.findIndex(u => u.id === id);
  if (idx === -1) return;
  const newStatus = users[idx].status === 'active' ? 'inactive' : 'active';
  showConfirm(`${newStatus === 'active' ? 'Activate' : 'Deactivate'} this user?`, () => {
    users[idx].status = newStatus;
    localStorage.setItem('parkify_users', JSON.stringify(users));
    showToast(`User ${newStatus === 'active' ? 'activated' : 'deactivated'}!`, 'success');
    loadUserTable(userPage);
  });
}

function deleteUser(id) {
  showConfirm('Permanently delete this user and all their data?', () => {
    let users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
    users = users.filter(u => u.id !== id);
    localStorage.setItem('parkify_users', JSON.stringify(users));
    showToast('User deleted.', 'success');
    loadUserTable(userPage);
  }, 'Delete User');
}

// ─── ADMIN VEHICLES ───────────────────────────────────────────
function initAdminVehicles() {
  requireAuth('admin');
  loadAdminVehicleTable();
  document.getElementById('vehicle-search')?.addEventListener('input', loadAdminVehicleTable);
  document.getElementById('vehicle-type-filter')?.addEventListener('change', loadAdminVehicleTable);
}

function loadAdminVehicleTable() {
  const search = document.getElementById('vehicle-search')?.value.toLowerCase() || '';
  const type = document.getElementById('vehicle-type-filter')?.value || 'all';
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  let vehicles = JSON.parse(localStorage.getItem('parkify_vehicles') || '[]');
  if (search) vehicles = vehicles.filter(v => v.plate.toLowerCase().includes(search) || v.make.toLowerCase().includes(search));
  if (type !== 'all') vehicles = vehicles.filter(v => v.type === type);
  const tbody = document.getElementById('admin-vehicles-tbody');
  if (!tbody) return;
  tbody.innerHTML = vehicles.length ? vehicles.map(v => {
    const owner = users.find(u => u.id === v.userId);
    return `<tr>
      <td><strong>${v.plate}</strong></td>
      <td>${v.make} ${v.model}</td>
      <td><span class="badge badge-info">${v.type.toUpperCase()}</span></td>
      <td>${v.color}</td>
      <td>${owner ? owner.name : '—'}</td>
      <td><code style="font-size:0.75rem;background:var(--bg);padding:2px 6px;border-radius:4px;">${v.rfid}</code></td>
      <td><span class="badge ${v.status === 'active' ? 'badge-success' : 'badge-danger'}">${v.status}</span></td>
      <td>${formatDate(v.createdAt)}</td>
      <td><button class="btn ${v.status === 'active' ? 'btn-warning' : 'btn-primary'} btn-sm" onclick="toggleVehicleStatus('${v.id}')">${v.status === 'active' ? 'Block' : 'Unblock'}</button></td>
    </tr>`;
  }).join('') : `<tr><td colspan="9"><div class="empty-state"><i class="fas fa-car"></i><h4>No vehicles found</h4></div></td></tr>`;
}

function toggleVehicleStatus(id) {
  const vehicles = JSON.parse(localStorage.getItem('parkify_vehicles') || '[]');
  const idx = vehicles.findIndex(v => v.id === id);
  if (idx === -1) return;
  const newStatus = vehicles[idx].status === 'active' ? 'blocked' : 'active';
  showConfirm(`${newStatus === 'active' ? 'Unblock' : 'Block'} this vehicle?`, () => {
    vehicles[idx].status = newStatus;
    localStorage.setItem('parkify_vehicles', JSON.stringify(vehicles));
    showToast(`Vehicle ${newStatus}!`, 'success');
    loadAdminVehicleTable();
  });
}

// ─── ADMIN PARKING ────────────────────────────────────────────
function initAdminParking() {
  requireAuth('admin');
  renderAdminSlots();
  document.getElementById('slot-zone-filter')?.addEventListener('change', renderAdminSlots);
  document.getElementById('slot-status-filter')?.addEventListener('change', renderAdminSlots);
}

function renderAdminSlots() {
  const zone = document.getElementById('slot-zone-filter')?.value || 'all';
  const status = document.getElementById('slot-status-filter')?.value || 'all';
  let slots = JSON.parse(localStorage.getItem('parkify_slots') || '[]');
  if (zone !== 'all') slots = slots.filter(s => s.zone === zone);
  if (status !== 'all') slots = slots.filter(s => s.status === status);
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  const vehicles = JSON.parse(localStorage.getItem('parkify_vehicles') || '[]');
  const tbody = document.getElementById('admin-slots-tbody');
  if (!tbody) return;
  tbody.innerHTML = slots.map(s => {
    const u = users.find(x => x.id === s.reservedBy);
    const v = vehicles.find(x => x.id === s.vehicleId);
    return `<tr>
      <td><strong>${s.id}</strong></td>
      <td>Zone ${s.zone}</td>
      <td><span class="badge badge-info">${s.type.toUpperCase()}</span></td>
      <td><span class="badge ${s.status === 'available' ? 'badge-success' : s.status === 'occupied' ? 'badge-danger' : s.status === 'reserved' ? 'badge-warning' : 'badge-muted'}">${s.status}</span></td>
      <td>${u ? u.name : '—'}</td>
      <td>${v ? v.plate : '—'}</td>
      <td>${s.reservedAt ? formatDate(s.reservedAt) : '—'}</td>
      <td><div class="action-btns">
        ${s.status === 'occupied' || s.status === 'reserved' ? `<button class="btn btn-danger btn-sm" onclick="forceRelease('${s.id}')"><i class="fas fa-unlock"></i> Release</button>` : ''}
        ${s.status === 'available' ? `<button class="btn btn-warning btn-sm" onclick="setMaintenance('${s.id}')"><i class="fas fa-tools"></i></button>` : ''}
        ${s.status === 'maintenance' ? `<button class="btn btn-primary btn-sm" onclick="setAvailable('${s.id}')"><i class="fas fa-check"></i></button>` : ''}
      </div></td>
    </tr>`;
  }).join('');
}

function forceRelease(slotId) {
  showConfirm('Force release this slot? The current session will be terminated.', () => {
    const slots = JSON.parse(localStorage.getItem('parkify_slots') || '[]');
    const history = JSON.parse(localStorage.getItem('parkify_history') || '[]');
    const idx = slots.findIndex(s => s.id === slotId);
    if (idx !== -1) { slots[idx].status = 'available'; slots[idx].reservedBy = null; slots[idx].vehicleId = null; slots[idx].reservedAt = null; }
    const hIdx = history.findIndex(h => h.slotId === slotId && h.status === 'active');
    if (hIdx !== -1) { history[hIdx].status = 'completed'; history[hIdx].exitTime = new Date().toISOString(); }
    localStorage.setItem('parkify_slots', JSON.stringify(slots));
    localStorage.setItem('parkify_history', JSON.stringify(history));
    showToast('Slot released!', 'success');
    renderAdminSlots();
  }, 'Force Release');
}

function setMaintenance(slotId) {
  const slots = JSON.parse(localStorage.getItem('parkify_slots') || '[]');
  const idx = slots.findIndex(s => s.id === slotId);
  if (idx !== -1) slots[idx].status = 'maintenance';
  localStorage.setItem('parkify_slots', JSON.stringify(slots));
  showToast('Slot set to maintenance.', 'warning');
  renderAdminSlots();
}

function setAvailable(slotId) {
  const slots = JSON.parse(localStorage.getItem('parkify_slots') || '[]');
  const idx = slots.findIndex(s => s.id === slotId);
  if (idx !== -1) slots[idx].status = 'available';
  localStorage.setItem('parkify_slots', JSON.stringify(slots));
  showToast('Slot set to available.', 'success');
  renderAdminSlots();
}

// ─── ADMIN WALLET ─────────────────────────────────────────────
function initAdminWallet() {
  requireAuth('admin');
  loadAllTransactions();
  document.getElementById('atx-search')?.addEventListener('input', loadAllTransactions);
  document.getElementById('atx-type-filter')?.addEventListener('change', loadAllTransactions);
  document.getElementById('export-all-tx-btn')?.addEventListener('click', () => {
    const txs = getAllFilteredTx();
    exportCSV(txs, 'all_transactions');
  });
  document.getElementById('wallet-adjust-form')?.addEventListener('submit', (e) => {
    e.preventDefault();
    const userId = document.getElementById('adjust-user-select').value;
    const type   = document.getElementById('adjust-type').value;
    const amount = parseFloat(document.getElementById('adjust-amount').value);
    const reason = document.getElementById('adjust-reason').value;
    if (!userId || !amount || amount <= 0) { showToast('Fill all fields', 'error'); return; }
    const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
    const idx = users.findIndex(u => u.id === userId);
    if (idx === -1) return;
    if (type === 'credit') users[idx].wallet = (users[idx].wallet || 0) + amount;
    else users[idx].wallet = Math.max(0, (users[idx].wallet || 0) - amount);
    localStorage.setItem('parkify_users', JSON.stringify(users));
    const txs = JSON.parse(localStorage.getItem('parkify_transactions') || '[]');
    txs.push({ id: generateId('tx'), userId, type, amount, method: 'Admin', desc: reason || 'Admin Adjustment', date: new Date().toISOString(), balance: users[idx].wallet });
    localStorage.setItem('parkify_transactions', JSON.stringify(txs));
    showToast(`Wallet adjusted successfully!`, 'success');
    e.target.reset();
    loadAllTransactions();
  });
  // populate user select
  const sel = document.getElementById('adjust-user-select');
  if (sel) {
    const users = JSON.parse(localStorage.getItem('parkify_users') || '[]').filter(u => u.role !== 'admin');
    sel.innerHTML = `<option value="">Select user...</option>` + users.map(u => `<option value="${u.id}">${u.name} (${u.email})</option>`).join('');
  }
}

function getAllFilteredTx() {
  const search = document.getElementById('atx-search')?.value.toLowerCase() || '';
  const type   = document.getElementById('atx-type-filter')?.value || 'all';
  let txs = JSON.parse(localStorage.getItem('parkify_transactions') || '[]');
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  if (type !== 'all') txs = txs.filter(t => t.type === type);
  if (search) {
    txs = txs.filter(t => {
      const u = users.find(x => x.id === t.userId);
      return (u && u.name.toLowerCase().includes(search)) || t.desc.toLowerCase().includes(search);
    });
  }
  return txs.sort((a, b) => new Date(b.date) - new Date(a.date));
}

function loadAllTransactions() {
  const txs = getAllFilteredTx();
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  const tbody = document.getElementById('all-tx-tbody');
  if (!tbody) return;
  tbody.innerHTML = txs.length ? txs.map(t => {
    const u = users.find(x => x.id === t.userId);
    return `<tr>
      <td><code>${t.id}</code></td>
      <td>${u ? `<div class="user-info-cell"><div class="user-avatar-sm" style="width:26px;height:26px;font-size:0.7rem;">${u.avatar}</div><span>${u.name}</span></div>` : '—'}</td>
      <td>${t.desc}</td>
      <td><span class="badge ${t.type === 'credit' ? 'badge-success' : 'badge-danger'}">${t.type}</span></td>
      <td><strong style="color:${t.type === 'credit' ? '#2f9e44' : '#c92a2a'}">${t.type === 'credit' ? '+' : '-'}${formatCurrency(t.amount)}</strong></td>
      <td>${t.method}</td>
      <td>${formatDate(t.date)}</td>
    </tr>`;
  }).join('') : `<tr><td colspan="7"><div class="empty-state"><p>No transactions found.</p></div></td></tr>`;
  document.getElementById('atx-count') && (document.getElementById('atx-count').textContent = `${txs.length} records`);
}

// ─── ADMIN REPORTS ────────────────────────────────────────────
function initAdminReports() {
  requireAuth('admin');
  renderReports('monthly');
  document.getElementById('report-period')?.addEventListener('change', (e) => renderReports(e.target.value));
  document.getElementById('export-report-btn')?.addEventListener('click', () => {
    const txs = JSON.parse(localStorage.getItem('parkify_transactions') || '[]').filter(t => t.type === 'debit');
    exportCSV(txs, 'revenue_report');
  });
}

function renderReports(period) {
  const txs = JSON.parse(localStorage.getItem('parkify_transactions') || '[]').filter(t => t.type === 'debit');
  const history = JSON.parse(localStorage.getItem('parkify_history') || '[]').filter(h => h.status === 'completed');
  const totalRevenue = txs.reduce((s, t) => s + t.amount, 0);
  const avgSession = history.length ? history.reduce((s, h) => s + (h.duration || 0), 0) / history.length : 0;
  document.getElementById('report-revenue') && (document.getElementById('report-revenue').textContent = formatCurrency(totalRevenue));
  document.getElementById('report-sessions') && (document.getElementById('report-sessions').textContent = history.length);
  document.getElementById('report-avg') && (document.getElementById('report-avg').textContent = formatDuration(avgSession));
  renderRevenueBarChart(period);
  renderVehicleTypeChart();
}

function renderRevenueBarChart(period) {
  const canvas = document.getElementById('report-chart');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const W = canvas.width, H = canvas.height;
  ctx.clearRect(0, 0, W, H);
  const txs = JSON.parse(localStorage.getItem('parkify_transactions') || '[]').filter(t => t.type === 'debit');
  let labels, data;
  if (period === 'daily') {
    labels = ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
    data = [90, 145, 120, 200, 175, 310, 240];
  } else {
    labels = ['Jan','Feb','Mar','Apr','May','Jun','Jul'];
    const months = {};
    txs.forEach(t => {
      const m = new Date(t.date).toLocaleString('en-IN', { month: 'short' });
      months[m] = (months[m] || 0) + t.amount;
    });
    data = labels.map(l => months[l] || Math.floor(Math.random() * 500 + 200));
  }
  const max = Math.max(...data, 1);
  const pad = 50, barW = (W - pad * 2) / (labels.length * 1.6);
  data.forEach((val, i) => {
    const x = pad + i * ((W - pad * 2) / labels.length);
    const barH = (val / max) * (H - 70);
    const y = H - 35 - barH;
    const grad = ctx.createLinearGradient(0, y, 0, H);
    grad.addColorStop(0, 'rgba(0,201,167,0.9)');
    grad.addColorStop(1, 'rgba(0,201,167,0.3)');
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.roundRect(x, y, barW, barH, 4);
    ctx.fill();
    ctx.fillStyle = 'var(--text-muted, #6b7a8d)';
    ctx.font = '10px Poppins';
    ctx.textAlign = 'center';
    ctx.fillText(labels[i], x + barW / 2, H - 15);
    ctx.fillStyle = '#00c9a7';
    ctx.font = 'bold 9px Poppins';
    ctx.fillText('₹' + val, x + barW / 2, y - 5);
  });
}

function renderVehicleTypeChart() {
  const canvas = document.getElementById('type-chart');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const vehicles = JSON.parse(localStorage.getItem('parkify_vehicles') || '[]');
  const counts = { car: 0, bike: 0, suv: 0 };
  vehicles.forEach(v => { counts[v.type] = (counts[v.type] || 0) + 1; });
  const total = Object.values(counts).reduce((s, v) => s + v, 0) || 1;
  const colors = ['#00c9a7', '#845ef7', '#ff6b6b'];
  const labels = ['Cars', 'Bikes', 'SUVs'];
  const vals = [counts.car, counts.bike, counts.suv];
  const W = canvas.width, H = canvas.height;
  const cx = W / 2, cy = H / 2, r = Math.min(W, H) / 2 - 20;
  ctx.clearRect(0, 0, W, H);
  let startAngle = -Math.PI / 2;
  vals.forEach((v, i) => {
    const slice = (v / total) * 2 * Math.PI;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, r, startAngle, startAngle + slice);
    ctx.closePath();
    ctx.fillStyle = colors[i];
    ctx.fill();
    startAngle += slice;
  });
  // center hole
  ctx.beginPath();
  ctx.arc(cx, cy, r * 0.5, 0, 2 * Math.PI);
  ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--card') || '#fff';
  ctx.fill();
  // center text
  ctx.fillStyle = '#00c9a7';
  ctx.font = 'bold 16px Poppins';
  ctx.textAlign = 'center';
  ctx.fillText(total, cx, cy + 4);
  ctx.fillStyle = '#6b7a8d';
  ctx.font = '10px Poppins';
  ctx.fillText('Vehicles', cx, cy + 18);
}

// ─── ADMIN SETTINGS ───────────────────────────────────────────
function initAdminSettings() {
  requireAuth('admin');
  const s = JSON.parse(localStorage.getItem('parkify_settings') || '{}');
  document.getElementById('rate-car')   && (document.getElementById('rate-car').value   = s.ratePerHour?.car  || 30);
  document.getElementById('rate-bike')  && (document.getElementById('rate-bike').value  = s.ratePerHour?.bike || 15);
  document.getElementById('rate-suv')   && (document.getElementById('rate-suv').value   = s.ratePerHour?.suv  || 50);
  document.getElementById('max-slots')  && (document.getElementById('max-slots').value  = s.maxSlotsPerUser  || 2);
  document.getElementById('auto-release-hours') && (document.getElementById('auto-release-hours').value = s.autoReleaseHours || 12);
  const maintToggle = document.getElementById('maintenance-toggle');
  if (maintToggle) maintToggle.checked = s.maintenanceMode || false;
  const walkinToggle = document.getElementById('walkin-toggle');
  if (walkinToggle) walkinToggle.checked = s.allowWalkIn !== false;
  const autoRelToggle = document.getElementById('auto-release-toggle');
  if (autoRelToggle) autoRelToggle.checked = s.autoRelease !== false;

  document.getElementById('admin-settings-form')?.addEventListener('submit', (e) => {
    e.preventDefault();
    const newSettings = {
      ratePerHour: {
        car:  parseFloat(document.getElementById('rate-car').value),
        bike: parseFloat(document.getElementById('rate-bike').value),
        suv:  parseFloat(document.getElementById('rate-suv').value),
      },
      maxSlotsPerUser:  parseInt(document.getElementById('max-slots').value),
      autoReleaseHours: parseInt(document.getElementById('auto-release-hours').value),
      maintenanceMode:  document.getElementById('maintenance-toggle')?.checked || false,
      allowWalkIn:      document.getElementById('walkin-toggle')?.checked !== false,
      autoRelease:      document.getElementById('auto-release-toggle')?.checked !== false,
      siteName: 'Parkify', currency: '₹', timezone: 'Asia/Kolkata'
    };
    localStorage.setItem('parkify_settings', JSON.stringify(newSettings));
    showToast('Settings saved!', 'success');
  });
}

// ─── MODAL HELPERS ────────────────────────────────────────────
function showModal(id) { const el = document.getElementById(id); if (el) { el.classList.add('show'); document.body.style.overflow = 'hidden'; } }
function closeModal(id) { const el = document.getElementById(id); if (el) { el.classList.remove('show'); document.body.style.overflow = ''; } }
