// ============================================================
// PARKIFY - auth.js
// Login, Register, Session Management
// ============================================================

// Admin access key for registration
const ADMIN_ACCESS_KEY = 'parkify@admin';

document.addEventListener('DOMContentLoaded', () => {
  seedData(); // ensure data exists

  // ─── LOGIN ────────────────────────────────────────────────
  const loginForm = document.getElementById('login-form');
  if (loginForm) {
    // check if already logged in
    const existing = getCurrentUser();
    if (existing) redirectByRole(existing);

    loginForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const email    = document.getElementById('email').value.trim();
      const password = document.getElementById('password').value;
      const users    = JSON.parse(localStorage.getItem('parkify_users') || '[]');
      const user     = users.find(u => u.email === email && u.password === password);

      if (!user) { showToast('Invalid email or password', 'error'); return; }
      if (user.status === 'inactive') { showToast('Your account has been deactivated. Contact admin.', 'error'); return; }

      // Create session
      sessionStorage.setItem('parkify_session', JSON.stringify({
        id: user.id, name: user.name, email: user.email,
        role: user.role, avatar: user.avatar || user.name[0].toUpperCase(),
        phone: user.phone
      }));
      showToast(`Welcome back, ${user.name}!`, 'success');
      setTimeout(() => redirectByRole(user), 800);
    });

    // Password toggle
    const togglePwd = document.getElementById('toggle-password');
    if (togglePwd) {
      togglePwd.addEventListener('click', () => {
        const inp = document.getElementById('password');
        inp.type = inp.type === 'password' ? 'text' : 'password';
        togglePwd.querySelector('i').classList.toggle('fa-eye');
        togglePwd.querySelector('i').classList.toggle('fa-eye-slash');
      });
    }
  }

  // ─── REGISTER ─────────────────────────────────────────────
  const registerForm = document.getElementById('register-form');
  if (registerForm) {
    const existing = getCurrentUser();
    if (existing) redirectByRole(existing);

    // Handle role selection UI changes
    const roleRadios = document.querySelectorAll('input[name="account-role"]');
    const adminKeyGroup = document.getElementById('admin-key-group');
    const roleBadgeText = document.getElementById('role-badge-text');
    const roleBadgeIcon = document.getElementById('role-badge-icon');

    roleRadios.forEach(radio => {
      radio.addEventListener('change', () => {
        const selectedRole = document.querySelector('input[name="account-role"]:checked')?.value || 'user';

        if (adminKeyGroup) {
          adminKeyGroup.style.display = selectedRole === 'admin' ? 'block' : 'none';
          const adminKeyInput = document.getElementById('admin-key');
          if (selectedRole !== 'admin' && adminKeyInput) adminKeyInput.value = '';
        }

        if (roleBadgeText && roleBadgeIcon) {
          if (selectedRole === 'admin') {
            roleBadgeIcon.className = 'fas fa-shield-alt';
            roleBadgeIcon.style.color = 'var(--primary)';
            roleBadgeText.innerHTML = 'You are signing up as an <strong style="color:var(--primary);">Admin</strong> — you can manage parking slots, users, and reports.';
          } else {
            roleBadgeIcon.className = 'fas fa-user';
            roleBadgeIcon.style.color = 'var(--primary)';
            roleBadgeText.innerHTML = 'You are signing up as a <strong style="color:var(--primary);">User</strong> — you can book and manage parking slots.';
          }
        }

        const btn = document.getElementById('register-btn');
        if (btn) {
          btn.innerHTML = selectedRole === 'admin'
            ? '<i class="fas fa-shield-alt"></i> Create Admin Account'
            : '<i class="fas fa-user-plus"></i> Create Account';
        }
      });
    });

    registerForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const name      = document.getElementById('name').value.trim();
      const email     = document.getElementById('email').value.trim();
      const phone     = document.getElementById('phone').value.trim();
      const password  = document.getElementById('password').value;
      const confirm   = document.getElementById('confirm-password').value;
      const role      = document.querySelector('input[name="account-role"]:checked')?.value || 'user';
      const adminKey  = document.getElementById('admin-key')?.value || '';

      if (!name || !email || !phone || !password) { showToast('All fields are required', 'error'); return; }
      if (password.length < 6) { showToast('Password must be at least 6 characters', 'error'); return; }
      if (password !== confirm) { showToast('Passwords do not match', 'error'); return; }
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { showToast('Invalid email address', 'error'); return; }

      // Admin key validation
      if (role === 'admin') {
        if (!adminKey) { showToast('Admin access key is required', 'error'); return; }
        if (adminKey !== ADMIN_ACCESS_KEY) { showToast('Invalid admin access key', 'error'); return; }
      }

      const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
      if (users.find(u => u.email === email)) { showToast('Email already registered', 'error'); return; }

      const newUser = {
        id: generateId('u'), name, email, phone, password,
        role: role,
        avatar: name[0].toUpperCase(),
        status: 'active',
        createdAt: new Date().toISOString(),
        wallet: 0
      };
      users.push(newUser);
      localStorage.setItem('parkify_users', JSON.stringify(users));

      // Auto-login after registration
      sessionStorage.setItem('parkify_session', JSON.stringify({
        id: newUser.id, name: newUser.name, email: newUser.email,
        role: newUser.role, avatar: newUser.avatar,
        phone: newUser.phone
      }));

      const roleLabel = role === 'admin' ? 'Admin' : 'User';
      showToast(`Account created! Welcome to Parkify, ${name}!`, 'success');
      setTimeout(() => redirectByRole(newUser), 1000);
    });

    // strength meter
    const pwdInput = document.getElementById('password');
    if (pwdInput) {
      pwdInput.addEventListener('input', () => updateStrength(pwdInput.value));
    }

    // Password toggle
    document.querySelectorAll('.toggle-password').forEach(btn => {
      btn.addEventListener('click', () => {
        const inp = btn.previousElementSibling;
        inp.type = inp.type === 'password' ? 'text' : 'password';
        btn.querySelector('i').classList.toggle('fa-eye');
        btn.querySelector('i').classList.toggle('fa-eye-slash');
      });
    });
  }
});

function redirectByRole(user) {
  if (user.role === 'admin') window.location.href = '/admin-dashboard';
  else window.location.href = '/user-dashboard';
}

function updateStrength(pwd) {
  const bar = document.getElementById('strength-bar');
  const text = document.getElementById('strength-text');
  if (!bar || !text) return;
  let score = 0;
  if (pwd.length >= 6) score++;
  if (pwd.length >= 10) score++;
  if (/[A-Z]/.test(pwd)) score++;
  if (/[0-9]/.test(pwd)) score++;
  if (/[^A-Za-z0-9]/.test(pwd)) score++;
  const levels = ['', 'Weak', 'Fair', 'Good', 'Strong', 'Very Strong'];
  const colors = ['', '#e74c3c', '#e67e22', '#f1c40f', '#2ecc71', '#00b894'];
  bar.style.width = (score * 20) + '%';
  bar.style.background = colors[score];
  text.textContent = levels[score] || '';
  text.style.color = colors[score];
}
