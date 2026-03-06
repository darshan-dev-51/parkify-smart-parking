// ============================================================
// PARKIFY - common.js
// Shared utilities, auth, toast, dark mode, seed data
// ============================================================

// ─── SEED DATA ───────────────────────────────────────────────
function seedData() {
  // When Flask backend is active, data comes from DB — skip all localStorage seeding
  if (window._parkifyCache !== undefined) return;
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  if (!users.find(u => u.email === 'admin@smartpark.com')) {
    users.push({
      id: 'admin_001',
      name: 'System Admin',
      email: 'admin@smartpark.com',
      password: 'admin123',
      role: 'admin',
      phone: '+91-9000000001',
      avatar: 'A',
      status: 'active',
      createdAt: '2024-01-01T00:00:00Z',
      wallet: 0
    });
  }
  // Seed demo users
  const demoUsers = [
    { id: 'u001', name: 'Aryan Mehta',   email: 'aryan@demo.com',   password: 'demo123', role: 'user', phone: '+91-9812345678', avatar: 'A', status: 'active',   createdAt: '2024-03-15T10:00:00Z', wallet: 350 },
    { id: 'u002', name: 'Priya Sharma',  email: 'priya@demo.com',   password: 'demo123', role: 'user', phone: '+91-9923456789', avatar: 'P', status: 'active',   createdAt: '2024-04-02T09:30:00Z', wallet: 120 },
    { id: 'u003', name: 'Rohan Kapoor',  email: 'rohan@demo.com',   password: 'demo123', role: 'user', phone: '+91-9034567890', avatar: 'R', status: 'inactive', createdAt: '2024-05-10T11:00:00Z', wallet: 0 },
    { id: 'u004', name: 'Sneha Patel',   email: 'sneha@demo.com',   password: 'demo123', role: 'user', phone: '+91-9145678901', avatar: 'S', status: 'active',   createdAt: '2024-06-01T08:00:00Z', wallet: 500 },
  ];
  demoUsers.forEach(u => { if (!users.find(x => x.email === u.email)) users.push(u); });
  localStorage.setItem('parkify_users', JSON.stringify(users));

  // Seed vehicles
  if (!localStorage.getItem('parkify_vehicles')) {
    localStorage.setItem('parkify_vehicles', JSON.stringify([
      { id: 'v001', userId: 'u001', plate: 'MH-12-AB-1234', make: 'Honda',   model: 'City',    type: 'car',  color: 'White',  rfid: 'RFID-A1B2C3', status: 'active',  createdAt: '2024-03-16T10:00:00Z' },
      { id: 'v002', userId: 'u001', plate: 'MH-12-CD-5678', make: 'Yamaha',  model: 'FZ-S',    type: 'bike', color: 'Black',  rfid: 'RFID-D4E5F6', status: 'active',  createdAt: '2024-03-20T11:00:00Z' },
      { id: 'v003', userId: 'u002', plate: 'DL-01-EF-9012', make: 'Maruti',  model: 'Swift',   type: 'car',  color: 'Red',    rfid: 'RFID-G7H8I9', status: 'active',  createdAt: '2024-04-03T09:00:00Z' },
      { id: 'v004', userId: 'u004', plate: 'GJ-05-GH-3456', make: 'Hyundai', model: 'Creta',   type: 'suv',  color: 'Silver', rfid: 'RFID-J1K2L3', status: 'blocked', createdAt: '2024-06-02T08:00:00Z' },
      { id: 'v005', userId: 'u004', plate: 'GJ-05-IJ-7890', make: 'Toyota',  model: 'Fortuner', type: 'suv', color: 'Blue',   rfid: 'RFID-M4N5O6', status: 'active',  createdAt: '2024-06-05T10:00:00Z' },
    ]));
  }

  // Seed parking slots
  if (!localStorage.getItem('parkify_slots')) {
    const slots = [];
    const zones = ['A','B','C'];
    zones.forEach(zone => {
      for (let i = 1; i <= 10; i++) {
        const num = String(i).padStart(2,'0');
        slots.push({
          id: `${zone}${num}`,
          zone, number: num,
          type: i <= 6 ? 'car' : i <= 8 ? 'bike' : 'suv',
          status: 'available',
          reservedBy: null,
          reservedAt: null,
          vehicleId: null
        });
      }
    });
    // Pre-occupy some slots
    slots[0].status='occupied'; slots[0].reservedBy='u001'; slots[0].vehicleId='v001'; slots[0].reservedAt=new Date(Date.now()-7200000).toISOString();
    slots[2].status='occupied'; slots[2].reservedBy='u002'; slots[2].vehicleId='v003'; slots[2].reservedAt=new Date(Date.now()-3600000).toISOString();
    slots[5].status='reserved';
    slots[12].status='occupied'; slots[12].reservedBy='u004'; slots[12].vehicleId='v005'; slots[12].reservedAt=new Date(Date.now()-1800000).toISOString();
    slots[20].status='maintenance';
    localStorage.setItem('parkify_slots', JSON.stringify(slots));
  }

  // Seed transactions
  if (!localStorage.getItem('parkify_transactions')) {
    localStorage.setItem('parkify_transactions', JSON.stringify([
      { id: 'tx001', userId: 'u001', type: 'credit',  amount: 500,  method: 'UPI',         desc: 'Wallet Top-up',       date: '2024-07-10T09:00:00Z', balance: 500 },
      { id: 'tx002', userId: 'u001', type: 'debit',   amount: 60,   method: 'Wallet',      desc: 'Parking A01 - 2hrs',  date: '2024-07-10T12:00:00Z', balance: 440 },
      { id: 'tx003', userId: 'u001', type: 'debit',   amount: 30,   method: 'Wallet',      desc: 'Parking B03 - 1hr',   date: '2024-07-11T15:00:00Z', balance: 410 },
      { id: 'tx004', userId: 'u001', type: 'credit',  amount: 200,  method: 'Card',        desc: 'Wallet Top-up',       date: '2024-07-12T10:00:00Z', balance: 610 },
      { id: 'tx005', userId: 'u001', type: 'debit',   amount: 120,  method: 'Wallet',      desc: 'Parking A03 - 4hrs',  date: '2024-07-13T14:00:00Z', balance: 490 },
      { id: 'tx006', userId: 'u001', type: 'debit',   amount: 90,   method: 'Wallet',      desc: 'Parking C05 - 3hrs',  date: '2024-07-14T11:00:00Z', balance: 400 },
      { id: 'tx007', userId: 'u001', type: 'debit',   amount: 50,   method: 'Wallet',      desc: 'Parking B07 - 1.5hr', date: '2024-07-15T16:00:00Z', balance: 350 },
      { id: 'tx008', userId: 'u002', type: 'credit',  amount: 300,  method: 'Net Banking', desc: 'Wallet Top-up',       date: '2024-07-10T08:00:00Z', balance: 300 },
      { id: 'tx009', userId: 'u002', type: 'debit',   amount: 60,   method: 'Wallet',      desc: 'Parking A05 - 2hrs',  date: '2024-07-11T14:00:00Z', balance: 240 },
      { id: 'tx010', userId: 'u002', type: 'debit',   amount: 120,  method: 'Wallet',      desc: 'Parking C02 - 4hrs',  date: '2024-07-12T10:00:00Z', balance: 120 },
      { id: 'tx011', userId: 'u004', type: 'credit',  amount: 1000, method: 'UPI',         desc: 'Wallet Top-up',       date: '2024-07-08T09:00:00Z', balance: 1000},
      { id: 'tx012', userId: 'u004', type: 'debit',   amount: 200,  method: 'Wallet',      desc: 'Parking A02 - 6hrs',  date: '2024-07-09T13:00:00Z', balance: 800 },
      { id: 'tx013', userId: 'u004', type: 'debit',   amount: 300,  method: 'Wallet',      desc: 'Parking B01 - 10hrs', date: '2024-07-10T09:00:00Z', balance: 500 },
    ]));
  }

  // Seed parking history
  if (!localStorage.getItem('parkify_history')) {
    localStorage.setItem('parkify_history', JSON.stringify([
      { id: 'ph001', userId:'u001', vehicleId:'v001', slotId:'A01', entryTime:'2024-07-10T10:00:00Z', exitTime:'2024-07-10T12:00:00Z', duration:2,   charge:60,  status:'completed' },
      { id: 'ph002', userId:'u001', vehicleId:'v001', slotId:'B03', entryTime:'2024-07-11T14:00:00Z', exitTime:'2024-07-11T15:00:00Z', duration:1,   charge:30,  status:'completed' },
      { id: 'ph003', userId:'u001', vehicleId:'v002', slotId:'A03', entryTime:'2024-07-13T10:00:00Z', exitTime:'2024-07-13T14:00:00Z', duration:4,   charge:120, status:'completed' },
      { id: 'ph004', userId:'u001', vehicleId:'v001', slotId:'C05', entryTime:'2024-07-14T08:00:00Z', exitTime:'2024-07-14T11:00:00Z', duration:3,   charge:90,  status:'completed' },
      { id: 'ph005', userId:'u001', vehicleId:'v001', slotId:'A01', entryTime:'2024-07-15T15:00:00Z', exitTime:null,                  duration:null, charge:0,   status:'active'    },
      { id: 'ph006', userId:'u002', vehicleId:'v003', slotId:'A05', entryTime:'2024-07-11T12:00:00Z', exitTime:'2024-07-11T14:00:00Z', duration:2,   charge:60,  status:'completed' },
      { id: 'ph007', userId:'u002', vehicleId:'v003', slotId:'C02', entryTime:'2024-07-12T06:00:00Z', exitTime:'2024-07-12T10:00:00Z', duration:4,   charge:120, status:'completed' },
      { id: 'ph008', userId:'u002', vehicleId:'v003', slotId:'A03', entryTime:'2024-07-15T12:00:00Z', exitTime:null,                  duration:null, charge:0,   status:'active'    },
      { id: 'ph009', userId:'u004', vehicleId:'v005', slotId:'A02', entryTime:'2024-07-09T07:00:00Z', exitTime:'2024-07-09T13:00:00Z', duration:6,   charge:200, status:'completed' },
      { id: 'ph010', userId:'u004', vehicleId:'v005', slotId:'B01', entryTime:'2024-07-10T00:00:00Z', exitTime:'2024-07-10T09:00:00Z', duration:10,  charge:300, status:'completed' },
      { id: 'ph011', userId:'u004', vehicleId:'v005', slotId:'C06', entryTime:'2024-07-15T09:30:00Z', exitTime:null,                  duration:null, charge:0,   status:'active'    },
    ]));
  }

  // Seed settings
  if (!localStorage.getItem('parkify_settings')) {
    localStorage.setItem('parkify_settings', JSON.stringify({
      ratePerHour: { car: 30, bike: 15, suv: 50 },
      maxSlotsPerUser: 2,
      allowWalkIn: true,
      autoRelease: true,
      autoReleaseHours: 12,
      maintenanceMode: false,
      siteName: 'Parkify',
      currency: '₹',
      timezone: 'Asia/Kolkata'
    }));
  }
}

// ─── AUTH HELPERS ─────────────────────────────────────────────
function getCurrentUser() {
  const s = sessionStorage.getItem('parkify_session');
  return s ? JSON.parse(s) : null;
}

function requireAuth(role) {
  const user = getCurrentUser();
  // If bridge is loading session async, don't redirect yet - return a dummy
  // The bridge will handle auth redirect once session loads
  if (!user) {
    // Only redirect if bridge has finished loading (flag set after init)
    if (window._parkifyReady) {
      window.location.href = '/login';
    }
    return null;
  }
  if (role && user.role !== role) {
    if (user.role === 'admin') window.location.href = '/admin-dashboard';
    else window.location.href = '/user-dashboard';
    return null;
  }
  return user;
}

function getRoot() {
  const path = window.location.pathname;
  if (path.includes('/user/') || path.includes('/admin/')) return '../';
  return '';
}

function logout() {
  sessionStorage.removeItem('parkify_session');
  window.location.href = '/logout';
}

// ─── TOAST NOTIFICATIONS ─────────────────────────────────────
function showToast(message, type = 'info', duration = 3500) {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    document.body.appendChild(container);
  }
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  const icons = { success:'fa-check-circle', error:'fa-times-circle', warning:'fa-exclamation-triangle', info:'fa-info-circle' };
  toast.innerHTML = `<i class="fas ${icons[type] || icons.info}"></i><span>${message}</span><button onclick="this.parentElement.remove()"><i class="fas fa-times"></i></button>`;
  container.appendChild(toast);
  setTimeout(() => toast.classList.add('show'), 10);
  setTimeout(() => { toast.classList.remove('show'); setTimeout(() => toast.remove(), 400); }, duration);
}

// ─── CONFIRM MODAL ────────────────────────────────────────────
function showConfirm(message, onConfirm, title = 'Confirm Action') {
  let overlay = document.getElementById('confirm-overlay');
  if (overlay) overlay.remove();
  overlay = document.createElement('div');
  overlay.id = 'confirm-overlay';
  overlay.innerHTML = `
    <div class="confirm-modal">
      <div class="confirm-icon"><i class="fas fa-exclamation-triangle"></i></div>
      <h3>${title}</h3>
      <p>${message}</p>
      <div class="confirm-btns">
        <button class="btn-cancel" id="confirm-cancel">Cancel</button>
        <button class="btn-confirm" id="confirm-ok">Confirm</button>
      </div>
    </div>`;
  document.body.appendChild(overlay);
  setTimeout(() => overlay.classList.add('show'), 10);
  document.getElementById('confirm-cancel').onclick = () => { overlay.classList.remove('show'); setTimeout(() => overlay.remove(), 300); };
  document.getElementById('confirm-ok').onclick = () => { overlay.classList.remove('show'); setTimeout(() => overlay.remove(), 300); onConfirm(); };
}

// ─── LOADING SPINNER ─────────────────────────────────────────
function showLoading() {
  const el = document.createElement('div');
  el.id = 'global-loader';
  el.innerHTML = `<div class="loader-spinner"></div>`;
  document.body.appendChild(el);
}
function hideLoading() {
  const el = document.getElementById('global-loader');
  if (el) el.remove();
}

// ─── DARK MODE ────────────────────────────────────────────────
function initDarkMode() {
  const saved = localStorage.getItem('parkify_darkmode');
  if (saved === 'true') document.documentElement.setAttribute('data-theme', 'dark');
  const toggle = document.getElementById('dark-mode-toggle');
  if (toggle) {
    toggle.checked = saved === 'true';
    toggle.addEventListener('change', () => {
      const on = toggle.checked;
      localStorage.setItem('parkify_darkmode', on);
      document.documentElement.setAttribute('data-theme', on ? 'dark' : 'light');
    });
  }
  // icon button dark mode
  const btn = document.getElementById('darkmode-btn');
  if (btn) {
    btn.innerHTML = saved === 'true' ? '<i class="fas fa-sun"></i>' : '<i class="fas fa-moon"></i>';
    btn.addEventListener('click', () => {
      const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
      document.documentElement.setAttribute('data-theme', isDark ? 'light' : 'dark');
      localStorage.setItem('parkify_darkmode', !isDark);
      btn.innerHTML = isDark ? '<i class="fas fa-moon"></i>' : '<i class="fas fa-sun"></i>';
    });
  }
}

// ─── FORMAT HELPERS ───────────────────────────────────────────
function formatDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleString('en-IN', { dateStyle:'medium', timeStyle:'short' });
}
function formatCurrency(n) {
  const s = JSON.parse(localStorage.getItem('parkify_settings') || '{}');
  return (s.currency || '₹') + Number(n).toLocaleString('en-IN');
}
function formatDuration(hours) {
  if (!hours) return '—';
  const h = Math.floor(hours), m = Math.round((hours - h) * 60);
  return h > 0 ? `${h}h ${m}m` : `${m}m`;
}
function timeSince(iso) {
  const diff = Math.floor((Date.now() - new Date(iso)) / 1000);
  if (diff < 60) return `${diff}s ago`;
  if (diff < 3600) return `${Math.floor(diff/60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff/3600)}h ago`;
  return `${Math.floor(diff/86400)}d ago`;
}
function generateId(prefix='id') {
  return prefix + '_' + Date.now() + '_' + Math.random().toString(36).substr(2,6);
}

// ─── SIDEBAR TOGGLE ───────────────────────────────────────────
function initSidebar() {
  const toggle = document.getElementById('sidebar-toggle');
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('sidebar-overlay');
  if (toggle && sidebar) {
    toggle.addEventListener('click', () => {
      sidebar.classList.toggle('open');
      if (overlay) overlay.classList.toggle('show');
    });
  }
  if (overlay) {
    overlay.addEventListener('click', () => {
      sidebar.classList.remove('open');
      overlay.classList.remove('show');
    });
  }
  // highlight active nav
  const links = document.querySelectorAll('.nav-link');
  links.forEach(l => {
    if (l.href && window.location.href.includes(l.getAttribute('href'))) {
      l.classList.add('active');
    }
  });
}

// ─── CSV EXPORT ───────────────────────────────────────────────
function exportCSV(data, filename) {
  if (!data.length) { showToast('No data to export', 'warning'); return; }
  const keys = Object.keys(data[0]);
  const rows = [keys.join(','), ...data.map(row => keys.map(k => `"${row[k] ?? ''}"`).join(','))];
  const blob = new Blob([rows.join('\n')], { type: 'text/csv' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename + '_' + new Date().toISOString().slice(0,10) + '.csv';
  a.click();
  showToast('CSV exported successfully!', 'success');
}

// ─── PAGINATION ───────────────────────────────────────────────
function renderPagination(container, total, page, perPage, onChange) {
  const pages = Math.ceil(total / perPage);
  if (pages <= 1) { container.innerHTML = ''; return; }
  let html = `<div class="pagination">`;
  html += `<button class="pg-btn" ${page===1?'disabled':''} onclick="(${onChange})(${page-1})"><i class="fas fa-chevron-left"></i></button>`;
  for (let i = 1; i <= pages; i++) {
    if (i === 1 || i === pages || Math.abs(i - page) <= 1) {
      html += `<button class="pg-btn ${i===page?'active':''}" onclick="(${onChange})(${i})">${i}</button>`;
    } else if (Math.abs(i - page) === 2) {
      html += `<span class="pg-dots">…</span>`;
    }
  }
  html += `<button class="pg-btn" ${page===pages?'disabled':''} onclick="(${onChange})(${page+1})"><i class="fas fa-chevron-right"></i></button>`;
  html += `</div>`;
  container.innerHTML = html;
}

// ─── INIT ─────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  seedData();       // no-op when Flask bridge is active
  initDarkMode();
  initSidebar();
  // Header user info is set by backend_bridge.js after session loads
  // Only set here if bridge is not present (standalone mode)
  if (!window._parkifyCache) {
    const user = getCurrentUser();
    const nameEl = document.getElementById('header-user-name');
    const avatarEl = document.getElementById('header-avatar');
    if (nameEl && user) nameEl.textContent = user.name;
    if (avatarEl && user) avatarEl.textContent = user.avatar || user.name[0].toUpperCase();
  }
});
