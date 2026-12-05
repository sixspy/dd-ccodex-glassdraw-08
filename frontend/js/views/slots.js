(function (global) {
  const { defineComponent, ref, onMounted, h } = Vue;

  const SlotsView = defineComponent({
    name: "SlotsView",
    setup() {
      const slots = ref([]);
      const pick = ref("K-A01");
      const msg = ref("");
      const err = ref("");

      async function load() {
        const res = await GlassApi.shipping.slots();
        slots.value = res.items || [];
      }

      async function acquire() {
        err.value = "";
        try {
          const r = await GlassApi.shipping.acquireLock(pick.value);
          msg.value = "占用成功：" + (r.token || "");
        } catch (e) {
          err.value = e.message;
        }
      }

      async function release() {
        err.value = "";
        try {
          await GlassApi.shipping.releaseLock(pick.value);
          msg.value = "已释放占用牌";
        } catch (e) {
          err.value = e.message;
        }
      }

      onMounted(load);

      function pct(s) {
        return Math.round((s.occupied_count / s.capacity_tubes) * 100);
      }

      return function render() {
        return h("div", {}, [
          h("h2", { class: "page-title" }, "窑位占用"),
          err.value ? h("div", { class: "alert error" }, err.value) : null,
          msg.value ? h("div", { class: "alert ok" }, msg.value) : null,
          h("div", { class: "card" }, [
            h("label", {}, "窑位编码"),
            h("input", {
              value: pick.value,
              onInput: function (e) {
                pick.value = e.target.value;
              },
            }),
            h("div", { class: "toolbar" }, [
              h("button", { onClick: acquire }, "领取占用牌"),
              h("button", { class: "secondary", onClick: release }, "释放"),
            ]),
          ]),
          h("div", { class: "card" }, [
            h(
              "table",
              { class: "data" },
              h("thead", {}, [
                h("tr", {}, [
                  h("th", {}, "窑位"),
                  h("th", {}, "区段"),
                  h("th", {}, "占用"),
                  h("th", {}, "占用率"),
                  h("th", {}, "持有人"),
                ]),
              ]),
              h(
                "tbody",
                {},
                slots.value.map(function (s) {
                  return h("tr", { key: s.id }, [
                    h("td", {}, s.slot_code),
                    h("td", {}, s.zone),
                    h("td", {}, s.occupied_count + " / " + s.capacity_tubes),
                    h("td", {}, pct(s) + "%"),
                    h("td", {}, s.lock_owner || "—"),
                  ]);
                })
              )
            ),
          ]),
        ]);
      };
    },
  });

  global.GlassSlotsView = SlotsView;
})(window);