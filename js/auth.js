/* ==========================================================================
   Smart Civic Connect - Enterprise Authentication & Role-Based Access Control
   3 Distinct Login Portals: Citizen, Municipal & Electricity, Food Safety
   ========================================================================== */

const STORAGE_SESSION_KEY = 'smart_civic_auth_session';

// Registered Official System Accounts
export const SYSTEM_ACCOUNTS = {
  citizen: { department: 'citizen', deptTitle: 'Citizen Portal', role: 'citizen' },
  municipal: { department: 'municipal', deptTitle: 'Municipal & Electricity Command', role: 'government_admin' },
  food: { department: 'food', deptTitle: 'Food Safety & Standards Authority', role: 'food_officer' }
};

class AuthManager {
  constructor() {
    this.session = this.loadSession();
    this.listeners = [];
  }

  loadSession() {
    try {
      const stored = localStorage.getItem(STORAGE_SESSION_KEY);
      if (stored) {
        return JSON.parse(stored);
      }
    } catch (e) {
      console.warn("Auth session parse error:", e);
    }
    return null; // Not logged in initially
  }

  saveSession(sessionData) {
    this.session = sessionData;
    try {
      if (sessionData) {
        localStorage.setItem(STORAGE_SESSION_KEY, JSON.stringify(sessionData));
      } else {
        localStorage.removeItem(STORAGE_SESSION_KEY);
      }
    } catch (e) {
      console.warn("Auth session write error:", e);
    }
    this.notify();
  }

  isAuthenticated() {
    return this.session !== null;
  }

  getUser() {
    return this.session ? this.session.user : null;
  }

  getDepartment() {
    return this.session ? this.session.department : null;
  }

  // Attempt Login via authoritative server API only
  async login(department, email, password) {
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ department, email: email.trim().toLowerCase(), password: password.trim() })
    });
    const data = await res.json();
    if (!res.ok || !data.success || !data.token) {
      throw new Error(data.error || "Invalid email or password for this department portal.");
    }
    const sessionData = {
      token: data.token,
      department: data.department || department,
      user: data.user,
      loginTime: new Date().toISOString()
    };
    this.saveSession(sessionData);
    return sessionData;
  }

  // Logout
  logout() {
    this.saveSession(null);
  }

  subscribe(callback) {
    this.listeners.push(callback);
    callback(this.session);
  }

  notify() {
    this.listeners.forEach(cb => cb(this.session));
  }

  // Add reward to Citizen wallet
  addReward(amount, points = 50) {
    if (this.session && this.session.user && this.session.department === 'citizen') {
      this.session.user.walletBalance = (this.session.user.walletBalance || 0) + amount;
      this.session.user.rewardPoints = (this.session.user.rewardPoints || 0) + points;
      this.saveSession(this.session);
    }
  }
}

export const auth = new AuthManager();
