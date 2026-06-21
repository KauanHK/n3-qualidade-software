import { check } from 'k6';

export const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export function randomEstablishment() {
  return Math.floor(Math.random() * 5) + 1;
}

export function randomDateRange() {
  const startMonth = Math.floor(Math.random() * 9) + 1; // 1-9
  const endMonth = startMonth + Math.floor(Math.random() * 3) + 1; // +1 a +4 meses
  const clampedEnd = Math.min(endMonth, 12);

  const pad = (n) => String(n).padStart(2, '0');

  return {
    start: `2025-${pad(startMonth)}-01`,
    end: `2025-${pad(clampedEnd)}-28`,
  };
}

export function buildUrl(establishmentId, dateRange) {
  return `${BASE_URL}/establishments/${establishmentId}/reports/revenue?start=${dateRange.start}&end=${dateRange.end}`;
}

export function checkResponse(res) {
  return check(res, {
    'status 200': (r) => r.status === 200,
    'total_revenue_brl presente': (r) => {
      try {
        const body = JSON.parse(r.body);
        return typeof body.total_revenue_brl === 'number';
      } catch {
        return false;
      }
    },
    'by_service é array': (r) => {
      try {
        const body = JSON.parse(r.body);
        return Array.isArray(body.by_service);
      } catch {
        return false;
      }
    },
  });
}
