const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";

async function request(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`${res.status} ${res.statusText}: ${body}`);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  listSpiders: () => request("/spiders"),
  getSpider: (id) => request(`/spiders/${id}`),
  runSpider: (id) => request(`/spiders/${id}/run`, { method: "POST" }),
  listSpiderRuns: (id, { page = 1, pageSize = 20 } = {}) =>
    request(`/spiders/${id}/runs?page=${page}&page_size=${pageSize}`),
  getRun: (runId) => request(`/runs/${runId}`),
  listItems: ({ spiderId, search, page = 1, pageSize = 20 } = {}) => {
    const params = new URLSearchParams({ page, page_size: pageSize });
    if (spiderId) params.set("spider_id", spiderId);
    if (search) params.set("search", search);
    return request(`/items?${params.toString()}`);
  },
  listQuarantine: ({ spiderId, page = 1, pageSize = 20 } = {}) => {
    const params = new URLSearchParams({ page, page_size: pageSize });
    if (spiderId) params.set("spider_id", spiderId);
    return request(`/quarantine?${params.toString()}`);
  },
  statsOverview: () => request("/stats/overview"),
};
