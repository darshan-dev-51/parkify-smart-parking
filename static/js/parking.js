// ============================================================
// PARKIFY - parking.js
// Extended parking utilities (stub - core in user.js/admin.js)
// ============================================================

// Calculate estimated charge for a vehicle type and duration
function calcCharge(vehicleType, hours) {
  const s = JSON.parse(localStorage.getItem('parkify_settings') || '{}');
  const rate = (s.ratePerHour || { car: 30, bike: 15, suv: 50 })[vehicleType] || 30;
  return Math.round(rate * hours);
}

// Get current active session for a user
function getActiveSession(userId) {
  const history = JSON.parse(localStorage.getItem('parkify_history') || '[]');
  return history.find(h => h.userId === userId && h.status === 'active') || null;
}

// Get slot details with user/vehicle info
function getSlotDetail(slotId) {
  const slots = JSON.parse(localStorage.getItem('parkify_slots') || '[]');
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  const vehicles = JSON.parse(localStorage.getItem('parkify_vehicles') || '[]');
  const slot = slots.find(s => s.id === slotId);
  if (!slot) return null;
  return {
    ...slot,
    user: users.find(u => u.id === slot.reservedBy) || null,
    vehicle: vehicles.find(v => v.id === slot.vehicleId) || null
  };
}
