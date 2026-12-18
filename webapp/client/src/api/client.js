import axios from "axios";

const rawBase = (import.meta.env.VITE_API_URL || "/api").trim().replace(/\/+$/, "");
const baseURL = rawBase === "/api" || rawBase.endsWith("/api") ? rawBase : `${rawBase}/api`;

const api = axios.create({
  baseURL,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("tg_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const status = err?.response?.status;
    const url = err?.config?.url || "";
    if (status === 401 && !url.includes("/auth/login") && !url.includes("/auth/signup")) {
      localStorage.removeItem("tg_token");
      window.dispatchEvent(new Event("tg:unauthorized"));
    }
    return Promise.reject(err);
  }
);

export default api;
