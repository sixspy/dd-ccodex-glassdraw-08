(function (global) {
  const { defineComponent, h } = Vue;

  const StepWizard = defineComponent({
    name: "StepWizard",
    props: {
      steps: { type: Array, required: true },
      current: { type: Number, default: 1 },
    },
    emits: ["update:current"],
    setup(props, ctx) {
      return function render() {
        return h("div", { class: "wizard-steps" }, [
          ...props.steps.map(function (s, idx) {
            const n = idx + 1;
            let cls = "";
            if (n === props.current) cls = "current";
            else if (n < props.current) cls = "done";
            return h("span", { class: cls, key: s }, n + ". " + s);
          }),
        ]);
      };
    },
  });

  global.GlassWizard = StepWizard;
})(window);