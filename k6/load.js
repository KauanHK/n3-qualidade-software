import http from 'k6/http';
import { sleep } from 'k6';
import { Trend } from 'k6/metrics';
import { randomEstablishment, randomDateRange, buildUrl, checkResponse } from './helpers.js';

const revenueRequestDuration = new Trend('revenue_request_duration', true);

export const options = {
  stages: [
    { duration: '15s', target: 500 },
    { duration: '30s', target: 500 },
    { duration: '15s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],        // erro < 1%
    http_req_duration: ['p(95)<2000', 'p(99)<4000'],
    revenue_request_duration: ['p(95)<2000'],
  },
};

export default function () {
  const estab = randomEstablishment();
  const dates = randomDateRange();
  const url = buildUrl(estab, dates);

  const res = http.get(url);
  checkResponse(res);
  revenueRequestDuration.add(res.timings.duration);

  sleep(0.5);
}
