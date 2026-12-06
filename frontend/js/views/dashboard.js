(function (global) {
  const { defineComponent, ref, onMounted, h } = Vue;

  const DashboardView = defineComponent({
    name: "DashboardView",
    setup() {
      const data = ref(null);
      const err = ref("");

      onMounted(async function () {
        try {
          data.value = await GlassApi.overview();
        } catch (e) {
          err.value = e.message;
        }
      });

      return function render() {
        const d = data.value;
        return h("div", {}, [
          h("h2", { class: "page-title" }, "总览看板"),
          err.value ? h("div", { class: "alert error" }, err.value) : null,
          !d
            ? h("p", {}, "正在汇总炉温、退火、测厚与出窑指标…")
            : h("div", { class: "grid-3" }, [
                group("炉温开次", [
                  ["在运机次", d.furnace.active_runs],
                  ["已结批", d.furnace.closed_runs],
                  ["未达线", d.furnace.below_line_runs],
                ]),
                group("退火曲线", [
                  ["运行段", d.anneal.running_segments],
                  ["断点段", d.anneal.broken_segments],
                  ["已入窑志", d.anneal.logged_segments],
                ]),
                group("测厚联检", [
                  ["待回样", d.gauges.pending_samples],
                  ["空读", d.gauges.bad_reads],
                  ["均值壁厚", d.gauges.avg_wall_mm || "—"],
                ]),
                group("出窑", [
                  ["在窑批", d.shipping.in_kiln_lots],
                  ["已盖章", d.shipping.stamped_lots],
                  ["可售批", d.shipping.sellable_lots],
                  ["试拉可售", d.shipping.trial_sellable_lots],
                  ["窑位数", (d.shipping.slots || []).length],
                ]),
              ]),
        ]);
      };

      function group(title, pairs) {
        return h("div", { class: "card" }, [
          h("h3", {}, title),
          ...pairs.map(function (p) {
            return h("div", { style: "display:flex;justify-content:space-between;padding:0.35rem 0" }, [
              h("span", {}, p[0]),
              h("strong", {}, String(p[1])),
            ]);
          }),
        ]);
      }
    },
  });

  global.GlassDashboardView = DashboardView;
})(window);