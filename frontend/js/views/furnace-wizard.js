(function (global) {
  const { defineComponent, ref, onMounted, h } = Vue;

  const FurnaceWizardView = defineComponent({
    name: "FurnaceWizardView",
    setup() {
      const step = ref(1);
      const steps = ["选择炉线", "设定目标炉温", "拉速与备注", "开次确认"];
      const form = ref({
        furnace_lane: "一号线",
        batch_source: "production",
        target_celsius: 1210,
        draw_speed_mm_min: 14,
        notes: "",
        actual_peak_celsius: 1212,
      });
      const issues = ref([]);
      const runs = ref([]);
      const message = ref("");
      const error = ref("");

      async function loadRuns() {
        const res = await GlassApi.furnace.runs();
        runs.value = res.items || [];
      }

      async function validateStep() {
        error.value = "";
        issues.value = [];
        try {
          const res = await GlassApi.validateWizard(step.value, form.value, null);
          issues.value = res.issues || [];
          return res.ok;
        } catch (e) {
          error.value = e.message;
          return false;
        }
      }

      async function next() {
        const ok = await validateStep();
        if (!ok) return;
        if (step.value < 4) step.value += 1;
      }

      function back() {
        if (step.value > 1) step.value -= 1;
      }

      async function submitRun() {
        const ok = await validateStep();
        if (!ok) return;
        try {
          const res = await GlassApi.furnace.createRun({
            furnace_lane: form.value.furnace_lane,
            target_celsius: form.value.target_celsius,
            draw_speed_mm_min: form.value.draw_speed_mm_min,
            batch_source: form.value.batch_source,
            notes: form.value.notes,
          });
          message.value = "已开立机次：" + (res.run && res.run.run_code);
          await loadRuns();
          step.value = 1;
        } catch (e) {
          error.value = e.message;
        }
      }

      onMounted(loadRuns);

      function fieldBlock() {
        if (step.value === 1) {
          return [
            h("label", {}, "炉线"),
            h(
              "select",
              {
                value: form.value.furnace_lane,
                onChange: function (e) {
                  form.value.furnace_lane = e.target.value;
                },
              },
              ["一号线", "二号线", "三号线"].map(function (l) {
                return h("option", { value: l }, l);
              })
            ),
            h("label", {}, "批次来源"),
            h(
              "select",
              {
                value: form.value.batch_source,
                onChange: function (e) {
                  form.value.batch_source = e.target.value;
                },
              },
              [
                h("option", { value: "production" }, "量产"),
                h("option", { value: "trial" }, "试拉"),
              ]
            ),
          ];
        }
        if (step.value === 2) {
          return [
            h("label", {}, "目标炉温（℃）"),
            h("input", {
              type: "number",
              value: form.value.target_celsius,
              onInput: function (e) {
                form.value.target_celsius = Number(e.target.value);
              },
            }),
          ];
        }
        if (step.value === 3) {
          return [
            h("label", {}, "拉速 mm/min"),
            h("input", {
              type: "number",
              step: "0.1",
              value: form.value.draw_speed_mm_min,
              onInput: function (e) {
                form.value.draw_speed_mm_min = Number(e.target.value);
              },
            }),
            h("label", {}, "班次备注"),
            h("textarea", {
              rows: 3,
              value: form.value.notes,
              onInput: function (e) {
                form.value.notes = e.target.value;
              },
            }),
          ];
        }
        return [
          h("p", {}, "请核对下列参数后提交开次。"),
          h(
            "table",
            { class: "data" },
            h("tbody", {}, [
              row("炉线", form.value.furnace_lane),
              row("批次来源", form.value.batch_source === "trial" ? "试拉" : "量产"),
              row("目标炉温", form.value.target_celsius + " ℃"),
              row("拉速", form.value.draw_speed_mm_min + " mm/min"),
              row("备注", form.value.notes || "—"),
            ])
          ),
        ];
      }

      function row(k, v) {
        return h("tr", {}, [h("th", {}, k), h("td", {}, v)]);
      }

      return function render() {
        return h("div", {}, [
          h("h2", { class: "page-title" }, "炉温开次向导"),
          h(GlassWizard, { steps: steps, current: step.value }),
          error.value ? h("div", { class: "alert error" }, error.value) : null,
          message.value ? h("div", { class: "alert ok" }, message.value) : null,
          issues.value.length
            ? h(
                "div",
                { class: "alert error" },
                issues.value.map(function (x) {
                  return h("div", {}, x);
                })
              )
            : null,
          h("div", { class: "card" }, fieldBlock()),
          h("div", { class: "toolbar" }, [
            h("button", { class: "secondary", disabled: step.value === 1, onClick: back }, "上一步"),
            step.value < 4
              ? h("button", { onClick: next }, "下一步")
              : h("button", { onClick: submitRun }, "确认开次"),
          ]),
          h("h3", {}, "在运机次"),
          h("div", { class: "card" }, [
            h(
              "table",
              { class: "data" },
              h("thead", {}, [
                h("tr", {}, [
                  h("th", {}, "机次号"),
                  h("th", {}, "炉线"),
                  h("th", {}, "批次来源"),
                  h("th", {}, "目标温"),
                  h("th", {}, "峰值"),
                  h("th", {}, "状态"),
                ]),
              ]),
              h(
                "tbody",
                {},
                runs.value.map(function (r) {
                  return h("tr", { key: r.id }, [
                    h("td", {}, r.run_code),
                    h("td", {}, r.furnace_lane),
                    h("td", {}, r.batch_source === "trial" ? "试拉" : "量产"),
                    h("td", {}, r.target_celsius),
                    h("td", {}, r.actual_peak_celsius != null ? r.actual_peak_celsius : "—"),
                    h("td", {}, r.batch_status),
                  ]);
                })
              )
            ),
          ]),
        ]);
      };
    },
  });

  global.GlassFurnaceWizardView = FurnaceWizardView;
})(window);