import axios from "axios";

const client = axios.create({ baseURL: "/api" });

export const api = {
  national: (days = 395) => client.get("/index/national", { params: { days } }).then(r => r.data),
  routes: (days = 120) => client.get("/index/routes", { params: { days } }).then(r => r.data),
  alerts: (days = 120) => client.get("/alerts", { params: { days } }).then(r => r.data),
  quality: (days = 30) => client.get("/quality", { params: { days } }).then(r => r.data),
  meta: () => client.get("/meta").then(r => r.data),
  routeFares: (code, days = 30) => client.get(`/route/${code}/fares`, { params: { days } }).then(r => r.data),
};
