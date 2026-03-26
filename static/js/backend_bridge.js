// ============================================================
// PARKIFY - backend_bridge.js  v4  — COMPLETE FIX
// Fixes: vehicles empty, wallet empty, history empty,
//        dashboard stats empty, infinite loop, add vehicle fail
// ============================================================
(function () {
  'use strict';

  const _cache = {
    parkify_session: null,
    parkify_users: null,
    parkify_vehicles: null,
    parkify_slots: null,
    parkify_transactions: null,
    parkify_history: null,
    parkify_settings: JSON.stringify({ ratePerHour: { car: 30, bike: 15, suv: 50 }, maxSlotsPerUser: 2, currency: '₹', timezone: 'Asia/Kolkata' }),
    parkify_darkmode: localStorage.getItem('parkify_darkmode') || 'false',
  };

  // ─── API ──────────────────────────────────────────────────
  async function api(method, url, body) {
    try {
      const opts = { method, credentials: 'same-origin', headers: {} };
      if (body) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
      const r = await fetch(url, opts);
      return await r.json();
    } catch (e) { return { success: false, message: 'Network error' }; }
  }
  const apiGet = url => api('GET', url);
  const apiPost = (url, b) => api('POST', url, b);
  const apiPut = (url, b) => api('PUT', url, b);
  const apiDel = url => api('DELETE', url);

  // ─── LOADERS ──────────────────────────────────────────────
  async function loadSession() {
    const d = await apiGet('/api/session');
    _cache.parkify_session = (d && d.id) ? JSON.stringify({
      id: String(d.id), name: d.name, email: d.email, role: d.role,
      avatar: d.avatar || (d.name ? d.name[0].toUpperCase() : '?'),
      phone: d.phone || '', wallet: d.wallet || 0
    }) : null;
  }

  async function loadVehicles() {
    const d = await apiGet('/api/vehicles'); if (!d) return;
    _cache.parkify_vehicles = JSON.stringify(d.map(v => ({
      id: String(v.id), userId: String(v.user_id), plate: v.plate,
      make: v.make || '', model: v.model || '', type: v.type,
      color: v.color || '', rfid: v.rfid || '', status: v.status,
      createdAt: v.created_at || new Date().toISOString()
    })));
  }
  async function loadSlots() {
    const d = await apiGet('/api/slots'); if (!d) return;
    _cache.parkify_slots = JSON.stringify(d.map(s => ({
      id: s.slot_code, zone: s.zone,
      number: s.slot_code ? s.slot_code.slice(1) : '',
      type: s.type, status: s.status,
      vehicleId: s.vehicle_id ? String(s.vehicle_id) : null,
      reservedBy: s.reserved_by ? String(s.reserved_by) : null,
      reservedAt: s.reserved_at || null
    })));
  }
  async function loadTransactions() {
    const d = await apiGet('/api/transactions'); if (!d) return;
    _cache.parkify_transactions = JSON.stringify(d.map(t => ({
      id: String(t.id), userId: String(t.user_id), type: t.type,
      amount: t.amount, method: t.method || 'Wallet',
      desc: t.desc || '', date: t.date, balance: t.balance
    })));
  }
  async function loadHistory() {
    const d = await apiGet('/api/parking/history'); if (!d) return;
    _cache.parkify_history = JSON.stringify(d.map(r => ({
      id: String(r.id), userId: r.user_id ? String(r.user_id) : null,
      vehicleId: String(r.vehicle_id), slotId: r.slot_code,
      entryTime: r.entry_time, exitTime: r.exit_time,
      duration: r.duration, charge: r.amount, status: r.status
    })));
  }
  async function loadUsers() {
    const d = await apiGet('/api/admin/users'); if (!d) return;
    _cache.parkify_users = JSON.stringify(d.map(u => ({
      id: String(u.id), name: u.name, email: u.email, phone: u.phone || '',
      role: u.role, status: u.status, avatar: u.avatar,
      wallet: u.wallet || 0, createdAt: u.created_at
    })));
  }

  // ─── INTERCEPT sessionStorage ─────────────────────────────
  const _ss = { g: sessionStorage.getItem.bind(sessionStorage), s: sessionStorage.setItem.bind(sessionStorage), d: sessionStorage.removeItem.bind(sessionStorage) };
  Object.defineProperty(window, 'sessionStorage', {
    configurable: true, value: new Proxy(sessionStorage, {
      get(t, p) {
        if (p === 'getItem') return k => k === 'parkify_session' ? _cache.parkify_session : _ss.g(k);
        if (p === 'setItem') return (k, v) => { if (k === 'parkify_session') { _cache.parkify_session = v; return; } _ss.s(k, v); };
        if (p === 'removeItem') return k => { if (k === 'parkify_session') { _cache.parkify_session = null; return; } _ss.d(k); };
        return typeof t[p] === 'function' ? t[p].bind(t) : t[p];
      }
    })
  });

  // ─── INTERCEPT localStorage ───────────────────────────────
  const _ls = { g: localStorage.getItem.bind(localStorage), s: localStorage.setItem.bind(localStorage), d: localStorage.removeItem.bind(localStorage) };
  Object.defineProperty(window, 'localStorage', {
    configurable: true, value: new Proxy(localStorage, {
      get(t, p) {
        if (p === 'getItem') return k => (k in _cache && _cache[k] !== undefined) ? _cache[k] : _ls.g(k);
        if (p === 'setItem') return (k, v) => { if (k in _cache) { _cache[k] = v; return; } _ls.s(k, v); };
        if (p === 'removeItem') return k => { if (k in _cache) { _cache[k] = null; return; } _ls.d(k); };
        return typeof t[p] === 'function' ? t[p].bind(t) : t[p];
      }
    })
  });

  // ─── CORE OVERRIDES (set before auth.js runs) ─────────────
  window.getCurrentUser = () => { const s = _cache.parkify_session; return s ? JSON.parse(s) : null; };
  window.logout = () => { window.location.href = '/logout'; };
  window._parkifyReady = false;
  window._parkifyCache = _cache;

  // ── FIX BUG 2: Prevent auth.js from auto-redirecting on login/register ──
  // auth.js does: if(getCurrentUser()) redirectByRole(user)  ← causes old-account bug
  // We neutralize redirectByRole on these pages so user can always log in fresh
  const _curPath = window.location.pathname;
  if (_curPath === '/login' || _curPath === '/register') {
    window.redirectByRole = function () { /* blocked on auth pages — bridge handles redirect */ };
    _cache.parkify_session = null; // clear stale session so auth.js sees no user
  } else {
    window.redirectByRole = u => { window.location.href = (u && u.role === 'admin') ? '/admin-dashboard' : '/user-dashboard'; };
  }

  // ─── FORM + FUNCTION PATCHES ──────────────────────────────

  function patchLogin() {
    const f = document.getElementById('login-form'); if (!f) return;
    const nf = f.cloneNode(true); f.parentNode.replaceChild(nf, f);
    // password toggle
    const tog = nf.querySelector('#toggle-password');
    if (tog) tog.addEventListener('click', () => { const i = nf.querySelector('#password'); i.type = i.type === 'password' ? 'text' : 'password'; tog.querySelector('i')?.classList.toggle('fa-eye'); tog.querySelector('i')?.classList.toggle('fa-eye-slash'); });
    nf.addEventListener('submit', async e => {
      e.preventDefault(); e.stopImmediatePropagation();
      const email = nf.querySelector('#email').value.trim();
      const pass = nf.querySelector('#password').value;
      const btn = nf.querySelector('button[type="submit"]');
      if (btn) { btn.disabled = true; btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Signing in...'; }
      const res = await apiPost('/login', { email, password: pass });
      if (btn) { btn.disabled = false; btn.innerHTML = '<i class="fas fa-sign-in-alt"></i> Sign In'; }
      if (res && res.success) {
        _cache.parkify_session = JSON.stringify(res.user);
        if (typeof showToast === 'function') showToast(res.message, 'success');
        setTimeout(() => window.location.href = res.redirect, 600);
      } else {
        if (typeof showToast === 'function') showToast((res && res.message) || 'Invalid email or password', 'error');
      }
    });
  }

  function patchRegister() {
    const f = document.getElementById('register-form'); if (!f) return;
    const nf = f.cloneNode(true); f.parentNode.replaceChild(nf, f);
    // Role cards
    nf.querySelectorAll('input[name="account-role"]').forEach(r => {
      r.addEventListener('change', () => {
        const sel = nf.querySelector('input[name="account-role"]:checked')?.value || 'user';
        const akg = document.getElementById('admin-key-group');
        if (akg) akg.style.display = sel === 'admin' ? 'block' : 'none';
        const btn = document.getElementById('register-btn');
        if (btn) btn.innerHTML = sel === 'admin' ? '<i class="fas fa-shield-alt"></i> Create Admin Account' : '<i class="fas fa-user-plus"></i> Create Account';
        const bi = document.getElementById('role-badge-icon'), bx = document.getElementById('role-badge-text');
        if (bi) bi.className = sel === 'admin' ? 'fas fa-shield-alt' : 'fas fa-user';
        if (bx) bx.innerHTML = sel === 'admin'
          ? 'You are signing up as an <strong style="color:var(--primary);">Admin</strong> — you can manage parking slots, users, and reports.'
          : 'You are signing up as a <strong style="color:var(--primary);">User</strong> — you can book and manage parking slots.';
      });
    });
    nf.querySelectorAll('.toggle-password').forEach(btn => {
      btn.addEventListener('click', () => { const i = btn.previousElementSibling; if (i) { i.type = i.type === 'password' ? 'text' : 'password'; btn.querySelector('i')?.classList.toggle('fa-eye'); btn.querySelector('i')?.classList.toggle('fa-eye-slash'); } });
    });
    const pi = nf.querySelector('#password');
    if (pi) pi.addEventListener('input', () => { if (typeof updateStrength === 'function') updateStrength(pi.value); });
    nf.addEventListener('submit', async e => {
      e.preventDefault(); e.stopImmediatePropagation();
      const name = document.getElementById('name')?.value.trim();
      const email = document.getElementById('email')?.value.trim();
      const phone = document.getElementById('phone')?.value.trim() || '';
      const password = document.getElementById('password')?.value;
      const confirm = document.getElementById('confirm-password')?.value;
      const role = nf.querySelector('input[name="account-role"]:checked')?.value || 'user';
      const adminKey = document.getElementById('admin-key')?.value || '';
      if (!name || !email || !password) { showToast && showToast('All fields are required', 'error'); return; }
      if (password.length < 6) { showToast && showToast('Password must be at least 6 characters', 'error'); return; }
      if (password !== confirm) { showToast && showToast('Passwords do not match', 'error'); return; }
      const btn = document.getElementById('register-btn');
      if (btn) { btn.disabled = true; btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Creating...'; }
      const res = await apiPost('/register', { name, email, phone, password, role, admin_key: adminKey });
      if (btn) { btn.disabled = false; }
      if (res && res.success) {
        showToast && showToast(res.message, 'success');
        setTimeout(() => window.location.href = res.redirect, 800);
      } else {
        showToast && showToast((res && res.message) || 'Registration failed', 'error');
      }
    });
  }

  function patchVehicles() {
    window.saveVehicle = async function () {
      // Grab all field values with fallback
      const id = document.getElementById('vehicle-id')?.value?.trim() || '';
      const plate = document.getElementById('v-plate')?.value?.trim().toUpperCase() || '';
      const make = document.getElementById('v-make')?.value?.trim() || '';
      const model = document.getElementById('v-model')?.value?.trim() || '';
      const type = document.getElementById('v-type')?.value || 'car';
      const color = document.getElementById('v-color')?.value?.trim() || '';
      const rfidRaw = document.getElementById('v-rfid')?.value?.trim() || '';
      const rfid = rfidRaw || ('RFID-' + Math.random().toString(36).substr(2, 6).toUpperCase());

      // ── FIX BUG 1: validate only plate (make/model/color optional) ──
      if (!plate) {
        if (typeof showToast === 'function') showToast('Plate number is required', 'error');
        return;
      }

      // Disable save button to prevent double-click
      const saveBtn = document.getElementById('save-vehicle-btn') || document.querySelector('[onclick="saveVehicle()"]');
      if (saveBtn) { saveBtn.disabled = true; saveBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...'; }

      const payload = { plate, make, model, type, color, rfid };
      const res = id ? await apiPut(`/api/vehicles/${id}`, payload)
        : await apiPost('/api/vehicles', payload);

      if (saveBtn) { saveBtn.disabled = false; saveBtn.innerHTML = '<i class="fas fa-save"></i> Save Vehicle'; }

      if (res && res.success) {
        if (typeof showToast === 'function') showToast(res.message || 'Vehicle saved!', 'success');
        await loadVehicles();
        if (typeof closeModal === 'function') closeModal('vehicle-modal');
        if (typeof loadVehicleTable === 'function') loadVehicleTable(getCurrentUser());
      } else {
        if (typeof showToast === 'function') showToast((res && res.message) || 'Error saving vehicle', 'error');
      }
    };
    // ── FIX: Override loadVehicleTable to use backend cache, not raw localStorage ──
    window.loadVehicleTable = function (user) {
      if (!user) return;
      const vehicles = JSON.parse(_cache.parkify_vehicles || '[]')
        .filter(v => String(v.userId) === String(user.id));

      const tbody = document.getElementById('vehicles-tbody');
      if (!tbody) return;

      if (!vehicles.length) {
        tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--text-muted);padding:32px">No vehicles registered yet. Click "Add Vehicle" to get started.</td></tr>`;
        return;
      }

      tbody.innerHTML = vehicles.map(v => `
        <tr>
          <td><strong>${v.plate}</strong></td>
          <td>${v.make} ${v.model}</td>
          <td><span class="badge badge-${v.type}">${v.type}</span></td>
          <td>${v.color || '—'}</td>
          <td><code>${v.rfid || '—'}</code></td>
          <td>
            <div class="action-btns">
              <button class="btn-icon btn-edit" onclick="editVehicle('${v.id}')" title="Edit"><i class="fas fa-edit"></i></button>
              <button class="btn-icon btn-danger" onclick="deleteVehicle('${v.id}')" title="Delete"><i class="fas fa-trash"></i></button>
            </div>
          </td>
        </tr>`).join('');
    };
    window.deleteVehicle = function (id) {
      if (typeof showConfirm === 'function') showConfirm('Remove this vehicle from your account?', async () => {
        const res = await apiDel(`/api/vehicles/${id}`);
        if (res && res.success) {
          if (typeof showToast === 'function') showToast('Vehicle removed.', 'success');
          await loadVehicles();
          if (typeof loadVehicleTable === 'function') loadVehicleTable(getCurrentUser());
        } else {
          if (typeof showToast === 'function') showToast('Error deleting vehicle', 'error');
        }
      }, 'Delete Vehicle');
    };

    // ── Wire "Add Vehicle" button to open modal ──
    const addBtn = document.getElementById('add-vehicle-btn');
    if (addBtn) {
      addBtn.addEventListener('click', () => {
        const t = document.getElementById('vehicle-modal-title');
        if (t) t.textContent = 'Add Vehicle';
        document.getElementById('vehicle-id').value = '';
        document.getElementById('v-plate').value = '';
        document.getElementById('v-make').value = '';
        document.getElementById('v-model').value = '';
        document.getElementById('v-type').value = 'car';
        document.getElementById('v-color').value = '';
        document.getElementById('v-rfid').value = '';
        if (typeof showModal === 'function') showModal('vehicle-modal');
      });
    }

    // ── Edit vehicle ──
    window.editVehicle = function (id) {
      const vehicles = JSON.parse(_cache.parkify_vehicles || '[]');
      const v = vehicles.find(x => String(x.id) === String(id));
      if (!v) return;
      const t = document.getElementById('vehicle-modal-title');
      if (t) t.textContent = 'Edit Vehicle';
      document.getElementById('vehicle-id').value = v.id;
      document.getElementById('v-plate').value = v.plate || '';
      document.getElementById('v-make').value = v.make || '';
      document.getElementById('v-model').value = v.model || '';
      document.getElementById('v-type').value = v.type || 'car';
      document.getElementById('v-color').value = v.color || '';
      document.getElementById('v-rfid').value = v.rfid || '';
      if (typeof showModal === 'function') showModal('vehicle-modal');
    };
  }

  function patchWallet() {
    // Patch topup-form — clone to remove user.js listener
    const f = document.getElementById('topup-form'); if (!f) return;
    const nf = f.cloneNode(true); f.parentNode.replaceChild(nf, f);
    // Re-attach payment method cards
    nf.querySelectorAll('input[name="pay-method"]').forEach(r => {
      r.addEventListener('change', () => { const hid = document.getElementById('topup-method'); if (hid) hid.value = r.value; });
    });
    nf.addEventListener('submit', async e => {
      e.preventDefault(); e.stopImmediatePropagation();
      const amount = parseFloat(document.getElementById('topup-amount')?.value);
      const method = document.getElementById('topup-method')?.value || 'UPI';
      if (!amount || amount < 10) { showToast('Minimum top-up is ₹10', 'error'); return; }
      const res = await apiPost('/api/wallet/topup', { amount, method });
      if (res && res.success) {
        showToast(res.message, 'success');
        await Promise.all([loadTransactions(), loadSession()]);
        document.getElementById('topup-amount').value = '';
        if (typeof refreshWalletUI === 'function') refreshWalletUI(getCurrentUser());
      } else showToast((res && res.message) || 'Top-up failed', 'error');
    });
  }

  function patchParking() {
    window.confirmBooking = async function () {
      const slotId = document.getElementById('book-slot-id')?.value;
      const vehicleId = document.getElementById('book-vehicle-select')?.value;
      const res = await apiPost('/api/parking/book', { slot_id: slotId, vehicle_id: vehicleId });
      if (res && res.success) {
        showToast(res.message, 'success');
        await Promise.all([loadSlots(), loadHistory()]);
        if (typeof closeModal === 'function') closeModal('book-modal');
        if (typeof renderSlotGrid === 'function') renderSlotGrid(getCurrentUser());
      } else {
        showToast((res && res.message) || 'Booking failed', 'error');
        if (typeof closeModal === 'function') closeModal('book-modal');
      }
    };
    window.checkoutSession = function (sessionId) {
      if (typeof showConfirm === 'function') showConfirm('Are you sure you want to check out?', async () => {
        const res = await apiPost('/api/parking/checkout', { session_id: sessionId });
        if (res && res.success) {
          showToast(res.message, 'success');
          await Promise.all([loadSlots(), loadHistory(), loadTransactions(), loadSession()]);
          setTimeout(() => location.reload(), 1200);
        } else showToast((res && res.message) || 'Checkout failed', 'error');
      }, 'Checkout');
    };
  }

  function patchSettings() {
    // Populate settings fields with current user data
    const user = getCurrentUser();
    if (user) {
      const sn = document.getElementById('s-name'); if (sn) sn.value = user.name || '';
      const se = document.getElementById('s-email'); if (se) se.value = user.email || '';
      const sp = document.getElementById('s-phone'); if (sp) sp.value = user.phone || '';
    }
    const pf = document.getElementById('profile-form');
    if (pf) {
      const nf = pf.cloneNode(true); pf.parentNode.replaceChild(nf, pf);
      // re-populate after clone
      const u = getCurrentUser();
      if (u) { const sn = nf.querySelector('#s-name'); if (sn) sn.value = u.name || ''; const se = nf.querySelector('#s-email'); if (se) se.value = u.email || ''; const sp = nf.querySelector('#s-phone'); if (sp) sp.value = u.phone || ''; }
      nf.addEventListener('submit', async e => {
        e.preventDefault(); e.stopImmediatePropagation();
        const res = await apiPut('/api/user/profile', { name: nf.querySelector('#s-name')?.value.trim(), phone: nf.querySelector('#s-phone')?.value.trim() });
        showToast(res?.success ? 'Profile updated!' : (res?.message || 'Error'), res?.success ? 'success' : 'error');
        if (res?.success) await loadSession();
      });
    }
    const wf = document.getElementById('password-form');
    if (wf) {
      const nf = wf.cloneNode(true); wf.parentNode.replaceChild(nf, wf);
      nf.addEventListener('submit', async e => {
        e.preventDefault(); e.stopImmediatePropagation();
        const nw = nf.querySelector('#s-new-pwd')?.value, cf = nf.querySelector('#s-confirm-pwd')?.value;
        if (nw !== cf) { showToast('Passwords do not match', 'error'); return; }
        const res = await apiPut('/api/user/password', { current_password: nf.querySelector('#s-current-pwd')?.value, new_password: nw });
        showToast(res?.success ? 'Password changed!' : (res?.message || 'Error'), res?.success ? 'success' : 'error');
        if (res?.success) nf.reset();
      });
    }
  }

  function patchAdmin() {
    window.toggleUserStatus = function (id) {
      const users = JSON.parse(_cache.parkify_users || '[]'); const u = users.find(x => String(x.id) === String(id));
      if (typeof showConfirm === 'function') showConfirm(`${u?.status === 'active' ? 'Deactivate' : 'Activate'} this user?`, async () => {
        const res = await apiPost(`/api/admin/users/${id}/toggle`, {});
        if (res?.success) { showToast(`User ${res.status}!`, 'success'); await loadUsers(); if (typeof loadUserTable === 'function') loadUserTable(1); }
      });
    };
    window.deleteUser = function (id) {
      if (typeof showConfirm === 'function') showConfirm('Permanently delete this user?', async () => {
        const res = await apiDel(`/api/admin/users/${id}`);
        if (res?.success) { showToast('User deleted.', 'success'); await loadUsers(); if (typeof loadUserTable === 'function') loadUserTable(1); }
      }, 'Delete User');
    };
  }

  // ─── MAIN INIT ────────────────────────────────────────────
  async function init() {
    const path = window.location.pathname;
    const isLogin = path === '/login';
    const isRegister = path === '/register';
    const isPublic = path === '/' || isLogin || isRegister;

    // 1. Load session
    await loadSession();
    const user = _cache.parkify_session ? JSON.parse(_cache.parkify_session) : null;

    // 2. One-shot auth guard (no loop — runs once after session confirmed)

    // Landing page: never redirect
    if (path === '/') {
      // Let user see landing page regardless of login status
    }
    // Login/Register pages: NEVER auto-redirect (let user create new account)
    else if (isLogin || isRegister) {
      // Don't redirect - user might want to logout or create new account
    }
    // Protected pages: redirect to login if not logged in
    else if (!user && !isPublic) {
      window.location.href = '/login';
      return;
    }

    // 3. Load all data caches BEFORE the UI init functions run
    if (!isPublic && user) {
      const loads = [loadVehicles(), loadSlots(), loadTransactions(), loadHistory()];
      if (path.startsWith('/admin')) loads.push(loadUsers());
      await Promise.all(loads);
    }

    // 4. Mark bridge ready (disables requireAuth's own redirect)
    window._parkifyReady = true;

    // 5. Patch all functions
    patchLogin();
    patchRegister();
    patchVehicles();
    patchWallet();
    patchParking();
    patchSettings();
    patchAdmin();

    // 6. Update header name/avatar
    if (user) {
      const n = user.name, av = user.avatar || (n ? n[0].toUpperCase() : '?');
      ['header-user-name', 'header-user-name-top'].forEach(id => { const el = document.getElementById(id); if (el) el.textContent = n; });
      ['header-avatar', 'header-avatar-top'].forEach(id => { const el = document.getElementById(id); if (el) el.textContent = av; });
    }

    // 7. NOW trigger the page init functions (after data is ready)
    // The original DOMContentLoaded already ran, so we call them again
    const p = path;
    if (p === '/user-dashboard' && typeof initUserDashboard === 'function') initUserDashboard();
    if (p === '/user/vehicles' && typeof initVehicles === 'function') initVehicles();
    if (p === '/user/wallet' && typeof initWallet === 'function') initWallet();
    if (p === '/user/history' && typeof initHistory === 'function') initHistory();
    if (p === '/user/settings' && typeof initSettings === 'function') initSettings();
    if (p === '/admin-dashboard' && typeof initAdminDashboard === 'function') initAdminDashboard();
    if (p === '/admin/users' && typeof initAdminUsers === 'function') initAdminUsers();
    if (p === '/admin/vehicles' && typeof initAdminVehicles === 'function') initAdminVehicles();
    if (p === '/admin/parking' && typeof initAdminParking === 'function') initAdminParking();
    if (p === '/admin/wallet' && typeof initAdminWallet === 'function') initAdminWallet();
    if (p === '/admin/reports' && typeof initAdminReports === 'function') initAdminReports();
    if (p === '/admin/settings' && typeof initAdminSettings === 'function') initAdminSettings();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

  window._parkifyApi = { get: apiGet, post: apiPost, put: apiPut, del: apiDel };
})();