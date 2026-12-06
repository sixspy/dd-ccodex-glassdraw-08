/* 玻璃拉管退火台 API 客户端 */
(function (global) {
  const TOKEN_KEY = "glassdraw_token";

  function getToken() {
    return localStorage.getItem(TOKEN_KEY) || "";
  }

  function setToken(t) {
    if (t) localStorage.setItem(TOKEN_KEY, t);
    else localStorage.removeItem(TOKEN_KEY);
  }

  async function request(path, options) {
    const opts = options || {};
    const headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
    const token = getToken();
    if (token) headers.Authorization = "Bearer " + token;
    const resp = await fetch(path, Object.assign({}, opts, { headers }));
    let body = null;
    const ct = resp.headers.get("content-type") || "";
    if (ct.includes("application/json")) body = await resp.json();
    else body = await resp.text();
    if (!resp.ok) {
      const detail = body && body.detail ? body.detail : body;
      throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    }
    return body;
  }

  const api = {
    getToken,
    setToken,
    login(username, password) {
      return request("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
    },
    logout() {
      return request("/api/v1/auth/logout", { method: "POST" });
    },
    furnace: {
      runs(status) {
        const q = status ? "?status=" + encodeURIComponent(status) : "";
        return request("/api/v1/furnace/runs" + q);
      },
      stats() {
        return request("/api/v1/furnace/stats");
      },
      validateWizard(step, payload, runId) {
        return request("/api/v1/furnace/wizard/validate", {
          method: "POST",
          body: JSON.stringify({ step, payload, run_id: runId }),
        });
      },
      createRun(data) {
        return request("/api/v1/furnace/runs", { method: "POST", body: JSON.stringify(data) });
      },
      closeRun(id) {
        return request("/api/v1/furnace/runs/" + id + "/close", { method: "POST" });
      },
    },
    anneal: {
      curves() {
        return request("/api/v1/anneal/curves");
      },
      runCurves(runId) {
        return request("/api/v1/anneal/runs/" + runId + "/curves");
      },
      saveSegment(runId, seg) {
        return request("/api/v1/anneal/runs/" + runId + "/segments", {
          method: "PUT",
          body: JSON.stringify(seg),
        });
      },
      activate(runId, segmentNo) {
        return request("/api/v1/anneal/runs/" + runId + "/segments/" + segmentNo + "/activate", {
          method: "POST",
        });
      },
      stats() {
        return request("/api/v1/anneal/stats");
      },
    },
    gauges: {
      list() {
        return request("/api/v1/gauges/wall");
      },
      create(row) {
        return request("/api/v1/gauges/wall", { method: "POST", body: JSON.stringify(row) });
      },
      summary() {
        return request("/api/v1/gauges/summary");
      },
      markReturn(id) {
        return request("/api/v1/gauges/wall/" + id + "/return", { method: "POST" });
      },
    },
    shipping: {
      lots() {
        return request("/api/v1/shipping/lots");
      },
      slots() {
        return request("/api/v1/shipping/slots");
      },
      stress(lotId, stress_mpa) {
        return request("/api/v1/shipping/lots/" + lotId + "/stress", {
          method: "POST",
          body: JSON.stringify({ stress_mpa }),
        });
      },
      stamp(lotId, stress_mpa) {
        return request("/api/v1/shipping/lots/" + lotId + "/stamp", {
          method: "POST",
          body: JSON.stringify({ stress_mpa }),
        });
      },
      outCount(lotId, out_tube_count) {
        return request("/api/v1/shipping/lots/" + lotId + "/out-count", {
          method: "POST",
          body: JSON.stringify({ out_tube_count }),
        });
      },
      setRetail(lotId, retail_tag) {
        return request("/api/v1/shipping/lots/" + lotId + "/retail", {
          method: "PATCH",
          body: JSON.stringify({ retail_tag }),
        });
      },
      releases() {
        return request("/api/v1/gauges/releases");
      },
      approveRelease(lotId) {
        return request("/api/v1/gauges/releases", {
          method: "POST",
          body: JSON.stringify({ lot_id: lotId }),
        });
      },
      stats() {
        return request("/api/v1/shipping/stats");
      },
      acquireLock(slot_code) {
        return request("/api/v1/mutex/slot/acquire", {
          method: "POST",
          body: JSON.stringify({ slot_code, ttl_seconds: 180 }),
        });
      },
      releaseLock(slot_code) {
        return request("/api/v1/mutex/slot/release", {
          method: "POST",
          body: JSON.stringify({ slot_code, ttl_seconds: 120 }),
        });
      },
    },
    overview() {
      return Promise.all([
        api.furnace.stats(),
        api.anneal.stats(),
        api.gauges.summary(),
        api.shipping.stats(),
      ]).then(function (parts) {
        return {
          furnace: parts[0],
          anneal: parts[1],
          gauges: parts[2],
          shipping: parts[3],
        };
      });
    },
  };

  global.GlassApi = api;
})(window);