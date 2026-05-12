// src/api/client.js
const BASE = import.meta.env.VITE_API_URL || "http://localhost:5000/api";

export class ApiError extends Error {
  constructor(message, status, code = null, fields = null) {
    super(message);
    this.status = status;
    this.code   = code;
    this.fields = fields;
  }
}

async function req(method, path, { body, token, isForm = false } = {}) {
  const headers = {};
  if (token)   headers["Authorization"] = `Bearer ${token}`;
  if (!isForm) headers["Content-Type"]  = "application/json";

  const res  = await fetch(`${BASE}${path}`, {
    method,
    headers,
    body: isForm ? body : body ? JSON.stringify(body) : undefined,
  });
  let data;
  try { data = await res.json(); } catch { data = {}; }
  if (!res.ok) throw new ApiError(data.error || "Request failed", res.status, data.code || null, data.fields || null);
  return data;
}

export const authApi = {
  register:       (d)              => req("POST", "/auth/register",          { body: d }),
  login:          (email, pw)      => req("POST", "/auth/login",             { body: { email, password: pw } }),
  adminLogin:     (email, pw)      => req("POST", "/auth/admin/login",       { body: { email, password: pw } }),
  me:             (token)          => req("GET",  "/auth/me",                { token }),
  changePassword: (token, d)       => req("POST", "/auth/change-password",   { token, body: d }),
};

export const itemsApi = {
  lookup:     (slug, barcode)       => req("GET",    `/items/lookup/${slug}/${encodeURIComponent(barcode)}`),
  list:       (token, params = {}) => {
    const qs = new URLSearchParams(Object.fromEntries(Object.entries(params).filter(([,v]) => v !== "" && v !== undefined))).toString();
    return req("GET", `/items/${qs ? "?" + qs : ""}`, { token });
  },
  stats:      (token)              => req("GET",    "/items/stats",          { token }),
  audit:      (token)              => req("GET",    "/items/audit",          { token }),
  create:     (token, item)        => req("POST",   "/items/",              { token, body: item }),
  update:     (token, barcode, d)  => req("PUT",    `/items/${barcode}`,    { token, body: d }),
  delete:     (token, barcode)     => req("DELETE", `/items/${barcode}`,    { token }),
  bulkJson:   (token, items)       => req("POST",   "/items/bulk",          { token, body: { items } }),
  csvUpload:  (token, file)        => {
    const fd = new FormData(); fd.append("file", file);
    return req("POST", "/items/csv", { token, body: fd, isForm: true });
  },
};

export const storeApi = {
  profile:    (token)         => req("GET",   "/store/profile",              { token }),
  update:     (token, d)      => req("PATCH", "/store/profile",              { token, body: d }),
  subscription:(token)        => req("GET",   "/store/subscription",         { token }),
  upgrade:    (token, plan)   => req("POST",  "/store/subscription/upgrade", { token, body: { plan } }),
  invoices:   (token)         => req("GET",   "/store/invoices",             { token }),
  team:       (token)         => req("GET",   "/store/team",                 { token }),
  inviteUser: (token, d)      => req("POST",  "/store/team",                 { token, body: d }),
  removeUser: (token, userId) => req("DELETE",`/store/team/${userId}`,       { token }),
};

export const adminApi = {
  stats:       (token)              => req("GET",   "/admin/stats",          { token }),
  stores:      (token, params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return req("GET", `/admin/stores${qs ? "?" + qs : ""}`, { token });
  },
  store:       (token, id)          => req("GET",    `/admin/stores/${id}`,  { token }),
  suspendStore:(token, id)          => req("PATCH",  `/admin/stores/${id}/suspend`,  { token }),
  activateStore:(token,id)          => req("PATCH",  `/admin/stores/${id}/activate`, { token }),
  changePlan:  (token, id, plan)    => req("PATCH",  `/admin/stores/${id}/plan`,     { token, body: { plan } }),
};
