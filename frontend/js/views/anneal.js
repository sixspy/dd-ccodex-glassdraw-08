(function (global) {
  const { defineComponent, ref, onMounted, h } = Vue;

  const AnnealView = defineComponent({
    name: "AnnealView",
    setup() {
      const curves = ref([]);
      const runId = ref(1);
      const segForm = ref({
        segment_no: 1,
        hold_minutes: 30,
        setpoint_celsius: 500,
        cool_rate_c_per_min: 0.6,
        fan_feedback_ok: 1,
      });
      const msg = ref("");
      const err = ref("");

      async function refresh() {
        try {
          const res = await GlassApi.anneal.runCurves(runId.value);
          curves.value = res.items || [];
        } catch (e) {
          err.value = e.message;
        }
      }

      async function saveSeg() {
        err.value = "";
        try {
          await GlassApi.anneal.saveSegment(runId.value, segForm.value);
          msg.value = "已保存第 " + segForm.value.segment_no + " 段";
          await refresh();
        } catch (e) {
          err.value = e.message;
        }
      }

      async function activate(segNo) {
        err.value = "";
        try {
          await GlassApi.anneal.activate(runId.value, segNo);
          msg.value = "已切换段控至 " + segNo;
          await refresh();
        } catch (e) {
          err.value = e.message;
        }
      }

      onMounted(refresh);

      function statusBadge(s) {
        if (s === "broken") return h("span", { class: "badge err" }, "断点");
        if (s === "running") return h("span", { class: "badge warn" }, "运行中");
        if (s === "logged") return h("span", { class: "badge ok" }, "已入窑志");
        return h("span", { class: "badge" }, s);
      }

      return function render() {
        return h("div", {}, [
          h("h2", { class: "page-title" }, "退火曲线"),
          err.value ? h("div", { class: "alert error" }, err.value) : null,
          msg.value ? h("div", { class: "alert ok" }, msg.value) : null,
          h("div", { class: "grid-2" }, [
            h("div", { class: "card" }, [
              h("h3", {}, "段参数录入"),
              h("label", {}, "机次 ID"),
              h("input", {
                type: "number",
                value: runId.value,
                onInput: function (e) {
                  runId.value = Number(e.target.value);
                },
              }),
              h("button", { class: "secondary", onClick: refresh }, "载入曲线"),
              h("label", {}, "段号"),
              h("input", {
                type: "number",
                value: segForm.value.segment_no,
                onInput: function (e) {
                  segForm.value.segment_no = Number(e.target.value);
                },
              }),
              h("label", {}, "保温分钟"),
              h("input", {
                type: "number",
                value: segForm.value.hold_minutes,
                onInput: function (e) {
                  segForm.value.hold_minutes = Number(e.target.value);
                },
              }),
              h("label", {}, "设定温度 ℃"),
              h("input", {
                type: "number",
                value: segForm.value.setpoint_celsius,
                onInput: function (e) {
                  segForm.value.setpoint_celsius = Number(e.target.value);
                },
              }),
              h("label", {}, "降温速率 ℃/min"),
              h("input", {
                type: "number",
                step: "0.1",
                value: segForm.value.cool_rate_c_per_min,
                onInput: function (e) {
                  segForm.value.cool_rate_c_per_min = Number(e.target.value);
                },
              }),
              h("label", {}, "风机反馈正常"),
              h(
                "select",
                {
                  value: String(segForm.value.fan_feedback_ok),
                  onChange: function (e) {
                    segForm.value.fan_feedback_ok = Number(e.target.value);
                  },
                },
                [h("option", { value: "1" }, "正常"), h("option", { value: "0" }, "中断")]
              ),
              h("button", { onClick: saveSeg }, "保存段"),
            ]),
            h("div", { class: "card" }, [
              h("h3", {}, "曲线分段表"),
              h(
                "table",
                { class: "data" },
                h("thead", {}, [
                  h("tr", {}, [
                    h("th", {}, "段"),
                    h("th", {}, "保温"),
                    h("th", {}, "设定温"),
                    h("th", {}, "状态"),
                    h("th", {}, "操作"),
                  ]),
                ]),
                h(
                  "tbody",
                  {},
                  curves.value.map(function (c) {
                    return h("tr", { key: c.id }, [
                      h("td", {}, c.segment_no),
                      h("td", {}, c.hold_minutes + " min"),
                      h("td", {}, c.setpoint_celsius + " ℃"),
                      h("td", {}, statusBadge(c.segment_status)),
                      h(
                        "td",
                        {},
                        h(
                          "button",
                          { class: "secondary", onClick: function () { activate(c.segment_no); } },
                          "开下一段"
                        )
                      ),
                    ]);
                  })
                )
              ),
            ]),
          ]),
        ]);
      };
    },
  });

  global.GlassAnnealView = AnnealView;
})(window);