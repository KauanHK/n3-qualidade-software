import http from 'k6/http';
import { sleep } from 'k6';
import { randomEstablishment, randomDateRange, buildUrl, checkResponse } from './helpers.js';

export const options = {
  vus: 1,
  duration: '30s',
  thresholds: {
    http_req_failed: ['rate==0'],       // zero erros
    http_req_duration: ['p(95)<3000'],  // p95 < 3s
  },
};

export default function () {
  const estab = randomEstablishment();
  const dates = randomDateRange();
  const url = buildUrl(estab, dates);

  const res = http.get(url);
  checkResponse(res);

  sleep(1);
}
