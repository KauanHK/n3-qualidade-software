import http from 'k6/http';
import { sleep } from 'k6';
import { randomEstablishment, randomDateRange, buildUrl, checkResponse } from './helpers.js';

export const options = {
  stages: [
    { duration: '10s', target: 10 },   // linha de base
    { duration: '5s',  target: 300 },  // pico súbito
    { duration: '30s', target: 300 },  // sustenta o pico
    { duration: '10s', target: 10 },   // desce
    { duration: '30s', target: 10 },   // observa recuperação
    { duration: '5s',  target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.10'],       // erro < 10% (pico é agressivo)
    http_req_duration: ['p(95)<10000'],   // p95 < 10s
  },
};

export default function () {
  const estab = randomEstablishment();
  const dates = randomDateRange();
  const url = buildUrl(estab, dates);

  const res = http.get(url);
  checkResponse(res);

  sleep(0.2);
}
