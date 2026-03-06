// ============================================================
// PARKIFY - reports.js
// Report generation utilities
// ============================================================

function generateRevenueReport(period) {
  const txs = JSON.parse(localStorage.getItem('parkify_transactions') || '[]')
    .filter(t => t.type === 'debit');
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  return txs.map(t => ({
    transactionId: t.id,
    user: users.find(u => u.id === t.userId)?.name || 'Unknown',
    amount: t.amount,
    description: t.desc,
    date: t.date
  }));
}

function generateSessionReport() {
  const history = JSON.parse(localStorage.getItem('parkify_history') || '[]')
    .filter(h => h.status === 'completed');
  const users = JSON.parse(localStorage.getItem('parkify_users') || '[]');
  const vehicles = JSON.parse(localStorage.getItem('parkify_vehicles') || '[]');
  return history.map(h => ({
    sessionId: h.id,
    user: users.find(u => u.id === h.userId)?.name || 'Unknown',
    vehicle: vehicles.find(v => v.id === h.vehicleId)?.plate || 'Unknown',
    slot: h.slotId,
    entryTime: h.entryTime,
    exitTime: h.exitTime,
    durationHrs: h.duration,
    charge: h.charge
  }));
}
