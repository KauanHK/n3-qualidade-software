import http from 'k6/http';
import { sleep } from 'k6';
import { randomEstablishment, randomDateRange, buildUrl, checkResponse } from './helpers.js';

export const options = {
  stages: [
    { duration: '1m', target: 10 },   // aquecimento
    { duration: '1m', target: 50 },   // carga normal
    { duration: '1m', target: 100 },  // acima do normal
    { duration: '1m', target: 200 },  // stress
    { duration: '1m', target: 0 },    // recuperação
  ],
  thresholds: {
    http_req_failed: ['rate<0.05'],       // erro < 5%
    http_req_duration: ['p(95)<8000'],    // p95 < 8s (frouxo, foco é ver degradação)
  },
};

export default function () {
  const estab = randomEstablishment();
  const dates = randomDateRange();
  const url = buildUrl(estab, dates);

  const res = http.get(url);
  checkResponse(res);

  sleep(0.3);
}
