(function (global) {
  const { defineComponent, ref, onMounted, h } = Vue;

  const ShippingView = defineComponent({
    name: "ShippingView",
    setup() {
      const lots = ref([]);
      const stress = ref(70);
      const outCount = ref(48);
      const selectedId = ref(1);
      const err = ref("");
      const ok = ref("");

      async function load() {
        const res = await GlassApi.shipping.lots();
        lots.value = res.items || [];
      }

      async function doStress() {
        err.value = "";
        try {
          await GlassApi.shipping.stress(selectedId.value, stress.value);
          ok.value = "应力快测已登记";
          await load();
        } catch (e) {
          err.value = e.message;
        }
      }

      async function doStamp() {
        err.value = "";
        try {
          await GlassApi.shipping.stamp(selectedId.value, stress.value);
          ok.value = "出窑合格章已盖";
          await load();
        } catch (e) {
          err.value = e.message;
        }
      }

      async function saveRetail(tag) {
        err.value = "";
        try {
          const res = await GlassApi.shipping.setRetail(selectedId.value, tag);
          ok.value = res.pending_release ? "试拉可售已留影子，待联检放行" : "零售标签已保存";
          await load();
        } catch (e) {
          err.value = e.message;
        }
      }

      async function alignOut() {
        err.value = "";
        try {
          await GlassApi.shipping.outCount(selectedId.value, outCount.value);
          ok.value = "出窑支数已对齐";
          await load();
        } catch (e) {
          err.value = e.message;
        }
      }

      onMounted(load);

      return function render() {
        return h("div", {}, [
          h("h2", { class: "page-title" }, "出窑合格"),
          err.value ? h("div", { class: "alert error" }, err.value) : null,
          ok.value ? h("div", { class: "alert ok" }, ok.value) : null,
          h("div", { class: "card" }, [
            h("h3", {}, "合格章与应力联检"),
            h("label", {}, "批次 ID"),
            h("input", {
              type: "number",
              value: selectedId.value,
              onInput: function (e) {
                selectedId.value = Number(e.target.value);
              },
            }),
            h("label", {}, "应力 MPa"),
            h("input", {
              type: "number",
              value: stress.value,
              onInput: function (e) {
                stress.value = Number(e.target.value);
              },
            }),
            h("label", {}, "出窑支数"),
            h("input", {
              type: "number",
              value: outCount.value,
              onInput: function (e) {
                outCount.value = Number(e.target.value);
              },
            }),
            h("div", { class: "toolbar" }, [
              h("button", { class: "secondary", onClick: doStress }, "登记应力"),
              h("button", { onClick: alignOut }, "对齐支数"),
              h("button", { onClick: doStamp }, "盖合格章"),
              h("button", { class: "secondary", onClick: function () { saveRetail("retail"); } }, "标可售"),
              h("button", { class: "secondary", onClick: function () { saveRetail("hold"); } }, "撤回可售"),
            ]),
          ]),
          h("div", { class: "card" }, [
            h(
              "table",
              { class: "data" },
              h("thead", {}, [
                h("tr", {}, [
                  h("th", {}, "批次"),
                  h("th", {}, "入窑"),
                  h("th", {}, "出窑"),
                  h("th", {}, "应力"),
                  h("th", {}, "合格章"),
                  h("th", {}, "零售角"),
                  h("th", {}, "状态"),
                ]),
              ]),
              h(
                "tbody",
                {},
                lots.value.map(function (l) {
                  return h("tr", { key: l.id }, [
                    h("td", {}, l.lot_code),
                    h("td", {}, l.in_tube_count),
                    h("td", {}, l.out_tube_count != null ? l.out_tube_count : "—"),
                    h("td", {}, l.stress_checked ? "已检" : "未检"),
                    h("td", {}, l.stamp_applied ? "已盖" : "未盖"),
                    h(
                      "td",
                      { class: l.retail_display === "trial" ? "retail-trial" : "" },
                      l.retail_display_label || (l.trial_batch ? "试拉" : l.retail_tag)
                    ),
                    h("td", {}, l.ship_status),
                  ]);
                })
              )
            ),
          ]),
        ]);
      };
    },
  });

  global.GlassShippingView = ShippingView;
})(window);