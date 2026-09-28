import axios from "axios";

const client = axios.create({ baseURL: "/api" });

export const api = {
  national: (days = 395, data_mode = "CONTROLLED", basis = "fare") =>
    client.get("/index/national", { params: { days, data_mode, basis } }).then(r => r.data),
  basket: () => client.get("/basket").then(r => r.data),
  leadTime: (data_mode = "CONTROLLED") =>
    client.get("/lead-time", { params: { data_mode } }).then(r => r.data),
  weekly: (data_mode = "CONTROLLED", basis = "fare") =>
    client.get("/index/weekly", { params: { data_mode, basis } }).then(r => r.data),
  monthly: (data_mode = "CONTROLLED", basis = "fare") =>
    client.get("/index/monthly", { params: { data_mode, basis } }).then(r => r.data),
  raw: (path) => client.get(path).then(r => r.data),
  routes: (days = 120, data_mode = "CONTROLLED") =>
    client.get("/index/routes", { params: { days, data_mode } }).then(r => r.data),
  alerts: (days = 120, data_mode = "CONTROLLED") =>
    client.get("/alerts", { params: { days, data_mode } }).then(r => r.data),
  quality: (days = 30, data_mode) =>
    client.get("/quality", { params: { days, data_mode } }).then(r => r.data),
  meta: () => client.get("/meta").then(r => r.data),
  routeFares: (code, days = 30, data_mode) =>
    client.get(`/route/${code}/fares`, { params: { days, data_mode } }).then(r => r.data),
  sources: () => client.get("/sources").then(r => r.data),
  validation: () => client.get("/validation").then(r => r.data),
  diagnostics: (data_mode = "CONTROLLED") =>
    client.get("/diagnostics", { params: { data_mode } }).then(r => r.data),
  reference: () => client.get("/reference").then(r => r.data),
  collectLive: () => client.post("/collect/live").then(r => r.data),
};
