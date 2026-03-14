function getSidebarHTML(activePage) {
  return `
  <div class="sidebar" id="sidebar">
    <div class="sidebar-logo">
      <div class="logo-icon">📦</div>
      <div class="logo-text">Core<span>Inventory</span></div>
    </div>
    <nav class="sidebar-nav">
      <div class="nav-section-label">Main</div>
      <a href="/dashboard" class="nav-item ${activePage==='dashboard'?'active':''}">
        <span class="nav-icon">🏠</span> Dashboard
      </a>

      <div class="nav-section-label">Inventory</div>
      <a href="/products" class="nav-item ${activePage==='products'?'active':''}">
        <span class="nav-icon">📦</span> Products
      </a>

      <div class="nav-section-label">Operations</div>
      <a href="/receipts" class="nav-item ${activePage==='receipts'?'active':''}">
        <span class="nav-icon">📥</span> Receipts
      </a>
      <a href="/deliveries" class="nav-item ${activePage==='deliveries'?'active':''}">
        <span class="nav-icon">📤</span> Deliveries
      </a>
      <a href="/transfers" class="nav-item ${activePage==='transfers'?'active':''}">
        <span class="nav-icon">🔄</span> Transfers
      </a>
      <a href="/adjustments" class="nav-item ${activePage==='adjustments'?'active':''}" data-min-role="manager">
        <span class="nav-icon">⚖️</span> Adjustments
      </a>
      <a href="/history" class="nav-item ${activePage==='history'?'active':''}">
        <span class="nav-icon">📋</span> Move History
      </a>

      <div class="nav-section-label" data-min-role="manager">Config</div>
      <a href="/warehouses" class="nav-item ${activePage==='warehouses'?'active':''}" data-min-role="manager">
        <span class="nav-icon">🏭</span> Warehouses
      </a>
      <a href="/users" class="nav-item ${activePage==='users'?'active':''}" data-role="admin">
        <span class="nav-icon">👥</span> Users
      </a>
    </nav>

    <div class="sidebar-user">
      <div style="padding:8px 12px 4px; font-family:var(--font-mono); font-size:10px; color:var(--text3);" id="sidebarRoleTip"></div>
      <div class="user-card" onclick="logout()">
        <div class="user-avatar" id="sidebarAvatar">U</div>
        <div class="user-info">
          <div class="user-name" id="sidebarUserName">Loading...</div>
          <div class="user-role" id="sidebarUserRole">staff</div>
        </div>
        <span style="color:var(--text3); font-size:14px;" title="Logout">↩</span>
      </div>
    </div>
  </div>
  <div class="sidebar-overlay" id="sidebarOverlay"></div>
  `;
}
