(function (global) {
  const { defineComponent, ref, onMounted, h } = Vue;

  const GaugesView = defineComponent({
    name: "GaugesView",
    setup() {
      const rows = ref([]);
      const summary = ref({});
      const releases = ref([]);
      const releaseLot = ref(3);
      const form = ref({
        sample_tube_no: "",
        kiln_slot_code: "K-A01",
        measured_mm: 1.4,
        gauge_reading_ok: true,
      });
      const err = ref("");

      async function load() {
        try {
          const a = await GlassApi.gauges.list();
          rows.value = a.items || [];
          summary.value = await GlassApi.gauges.summary();
          const rel = await GlassApi.gauges.releases();
          releases.value = rel.items || [];
        } catch (e) {
          err.value = e.message;
        }
      }

      async function approve(lotId) {
        err.value = "";
        try {
          await GlassApi.gauges.approveRelease(lotId);
          await load();
        } catch (e) {
          err.value = e.message;
        }
      }

      async function submit() {
        err.value = "";
        try {
          await GlassApi.gauges.create(form.value);
          form.value.sample_tube_no = "";
          await load();
        } catch (e) {
          err.value = e.message;
        }
      }

      async function markReturn(id) {
        await GlassApi.gauges.markReturn(id);
        await load();
      }

      onMounted(load);

      return function render() {
        return h("div", {}, [
          h("h2", { class: "page-title" }, "测厚联检"),
          err.value ? h("div", { class: "alert error" }, err.value) : null,
          h("div", { class: "grid-3" }, [
            tile("待回样", summary.value.pending_samples),
            tile("空读次数", summary.value.bad_reads),
            tile("均值壁厚", summary.value.avg_wall_mm || "—"),
            tile("已放行批", summary.value.active_releases || 0),
          ]),
          h("div", { class: "card" }, [
            h("h3", {}, "联检放行核准"),
            h("label", {}, "批次 ID"),
            h("input", {
              type: "number",
              value: releaseLot.value,
              onInput: function (e) {
                releaseLot.value = Number(e.target.value);
              },
            }),
            h("button", { onClick: function () { approve(releaseLot.value); } }, "放行核准"),
            releases.value.length
              ? h(
                  "table",
                  { class: "data" },
                  h("tbody", {}, releases.value.map(function (r) {
                    return h("tr", { key: r.id }, [
                      h("td", {}, r.lot_code || r.lot_id),
                      h("td", {}, r.kiln_slot_code),
                      h("td", {}, r.released_by_name),
                    ]);
                  }))
                )
              : null,
          ]),
          h("div", { class: "card" }, [
            h("h3", {}, "新测录入"),
            h("label", {}, "样管号"),
            h("input", {
              value: form.value.sample_tube_no,
              onInput: function (e) {
                form.value.sample_tube_no = e.target.value;
              },
            }),
            h("label", {}, "窑位"),
            h("input", {
              value: form.value.kiln_slot_code,
              onInput: function (e) {
                form.value.kiln_slot_code = e.target.value;
              },
            }),
            h("label", {}, "壁厚 mm"),
            h("input", {
              type: "number",
              step: "0.01",
              value: form.value.measured_mm,
              onInput: function (e) {
                form.value.measured_mm = Number(e.target.value);
              },
            }),
            h("label", {}, "仪读状态"),
            h(
              "select",
              {
                value: form.value.gauge_reading_ok ? "1" : "0",
                onChange: function (e) {
                  form.value.gauge_reading_ok = e.target.value === "1";
                },
              },
              [h("option", { value: "1" }, "有效读数"), h("option", { value: "0" }, "空读")]
            ),
            h("button", { onClick: submit }, "登记联检"),
          ]),
          h("div", { class: "card" }, [
            h(
              "table",
              { class: "data" },
              h("thead", {}, [
                h("tr", {}, [
                  h("th", {}, "样管号"),
                  h("th", {}, "窑位"),
                  h("th", {}, "壁厚"),
                  h("th", {}, "状态"),
                  h("th", {}, "操作"),
                ]),
              ]),
              h(
                "tbody",
                {},
                rows.value.map(function (r) {
                  return h("tr", { key: r.id }, [
                    h("td", {}, r.sample_tube_no),
                    h("td", {}, r.kiln_slot_code),
                    h("td", {}, r.measured_mm != null ? r.measured_mm : "—"),
                    h("td", {}, r.status_label || "—"),
                    h(
                      "td",
                      {},
                      !r.sample_returned
                        ? h(
                            "button",
                            { class: "secondary", onClick: function () { markReturn(r.id); } },
                            "样已回"
                          )
                        : "已回"
                    ),
                  ]);
                })
              )
            ),
          ]),
        ]);
      };

      function tile(lbl, num) {
        return h("div", { class: "card stat-tile" }, [
          h("div", { class: "num" }, String(num)),
          h("div", { class: "lbl" }, lbl),
        ]);
      }
    },
  });

  global.GlassGaugesView = GaugesView;
})(window);