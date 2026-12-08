export function formatMoney(paise) {
  const value = paise || 0;
  const formatter = new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  });
  if (!Number.isSafeInteger(value)) return formatter.format(value / 100);
  // Divide integer paise exactly: floating division loses cents near the safe-integer limit.
  const amount = BigInt(value);
  const absolute = amount < 0n ? -amount : amount;
  const cents = absolute % 100n;
  return `${amount < 0n ? '-' : ''}${formatter.format(absolute / 100n)}${cents ? '.' + String(cents).padStart(2, '0') : ''}`;
}

export function formatNumber(value) {
  return new Intl.NumberFormat('en-IN').format(value || 0);
}

export function formatPercent(value) {
  if (value === null || value === undefined) return '—';
  const sign = value > 0 ? '+' : '';
  return `${sign}${value.toFixed(2)}%`;
}

export function formatPaymentDate(value) {
  const day = typeof value === 'string' ? value.slice(0, 10) : '';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return 'Date unavailable';
  const date = new Date(`${day}T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return 'Date unavailable';
  return new Intl.DateTimeFormat('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(date);
}
