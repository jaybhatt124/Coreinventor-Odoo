// Auto-detect server URL — works on PC (localhost) AND mobile (LAN IP)
const API_BASE = `${window.location.protocol}//${window.location.hostname}:5000/api`;

async function apiFetch(endpoint, options = {}) {
  const token = localStorage.getItem('access_token');
  const config = {
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { 'Authorization': `Bearer ${token}` } : {})
    },
    ...options
  };
  try {
    const res = await fetch(API_BASE + endpoint, config);
    if (res.status === 401) {
      localStorage.clear();
      window.location.href = '/login';
      return;
    }
    const data = await res.json();
    // Show role error nicely instead of crashing
    if (res.status === 403) {
      showToast('⛔ ' + (data.error || 'Access denied for your role'), 'error');
      throw new Error(data.error || 'Forbidden');
    }
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    return data;
  } catch (e) {
    throw e;
  }
}

function getUser() {
  try { return JSON.parse(localStorage.getItem('user')) || {}; } catch { return {}; }
}

function getUserRole() {
  return getUser().role || 'staff';
}

// Role helpers
function isAdmin()   { return getUserRole() === 'admin'; }
function isManager() { return getUserRole() === 'manager' || getUserRole() === 'admin'; }
function isStaff()   { return true; } // all roles

// Hide elements the current role cannot use
function applyRoleUI() {
  const role = getUserRole();
  // data-min-role="manager"  → hide if staff
  // data-min-role="admin"    → hide if staff or manager
  // data-role="admin"        → only show to admin
  document.querySelectorAll('[data-min-role]').forEach(el => {
    const required = el.getAttribute('data-min-role');
    const hierarchy = { staff: 1, manager: 2, admin: 3 };
    if ((hierarchy[role] || 0) < (hierarchy[required] || 99)) {
      el.style.display = 'none';
    }
  });
  document.querySelectorAll('[data-role]').forEach(el => {
    if (el.getAttribute('data-role') !== role) {
      el.style.display = 'none';
    }
  });
}

function logout() {
  localStorage.clear();
  window.location.href = '/login';
}

function showToast(msg, type = 'info') {
  const icons = { success: '✅', error: '❌', warning: '⚠️', info: 'ℹ️' };
  const container = document.getElementById('toastContainer');
  if (!container) return;
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `
    <span class="toast-icon">${icons[type] || 'ℹ️'}</span>
    <span class="toast-msg">${msg}</span>
    <span class="toast-close" onclick="this.parentElement.remove()">✕</span>
  `;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 4000);
}

function formatDate(str) {
  if (!str) return '—';
  return new Date(str).toLocaleDateString('en-IN', { day:'2-digit', month:'short', year:'numeric' });
}

function formatDateTime(str) {
  if (!str) return '—';
  return new Date(str).toLocaleString('en-IN', { day:'2-digit', month:'short', year:'numeric', hour:'2-digit', minute:'2-digit' });
}

function formatNum(n) {
  return Number(n || 0).toLocaleString('en-IN');
}

function statusBadge(status) {
  const map = { draft:'badge-draft', waiting:'badge-waiting', ready:'badge-ready', done:'badge-done', cancelled:'badge-cancelled' };
  return `<span class="badge ${map[status]||'badge-draft'}">${status}</span>`;
}

function stockBadge(qty, min) {
  if (qty <= 0) return `<span class="badge badge-cancelled">Out of Stock</span>`;
  if (qty <= min) return `<span class="badge badge-low">Low Stock</span>`;
  return `<span class="badge badge-ok">In Stock</span>`;
}

function roleBadge(role) {
  const map = { admin:'badge-done', manager:'badge-ready', staff:'badge-draft' };
  const icons = { admin:'👑', manager:'📋', staff:'🔧' };
  return `<span class="badge ${map[role]||'badge-draft'}">${icons[role]||''} ${role}</span>`;
}

function initSidebar() {
  const user = getUser();
  const nameEl   = document.getElementById('sidebarUserName');
  const roleEl   = document.getElementById('sidebarUserRole');
  const avatarEl = document.getElementById('sidebarAvatar');
  const roleTip  = document.getElementById('sidebarRoleTip');
  if (nameEl)   nameEl.textContent   = user.name || 'User';
  if (roleEl)   roleEl.textContent   = user.role || 'staff';
  if (avatarEl) avatarEl.textContent = (user.name || 'U')[0].toUpperCase();
  if (roleTip) {
    const tips = {
      admin:   '👑 Full access',
      manager: '📋 Can validate operations',
      staff:   '🔧 Can view & create'
    };
    roleTip.textContent = tips[user.role] || '';
  }

  const toggle  = document.getElementById('menuToggle');
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('sidebarOverlay');
  if (toggle) {
    toggle.addEventListener('click', () => {
      sidebar.classList.toggle('open');
      overlay.classList.toggle('show');
    });
  }
  if (overlay) {
    overlay.addEventListener('click', () => {
      sidebar.classList.remove('open');
      overlay.classList.remove('show');
    });
  }

  applyRoleUI();
}

function requireAuth() {
  if (!localStorage.getItem('access_token')) {
    window.location.href = '/login';
    return false;
  }
  return true;
}
