(function (global) {
  const { defineComponent, ref, h } = Vue;

  const LoginView = defineComponent({
    name: "LoginView",
    emits: ["logged-in"],
    setup(props, ctx) {
      const username = ref("op01");
      const password = ref("op01");
      const error = ref("");
      const loading = ref(false);

      async function submit() {
        error.value = "";
        loading.value = true;
        try {
          const res = await GlassApi.login(username.value, password.value);
          GlassApi.setToken(res.token);
          ctx.emit("logged-in", {
            token: res.token,
            display: res.display_name,
            role: res.role,
          });
        } catch (e) {
          error.value = e.message || "登录失败";
        } finally {
          loading.value = false;
        }
      }

      return function render() {
        return h("div", { class: "login-wrap card" }, [
          h("h1", { class: "page-title" }, "登录"),
          h("p", { style: "font-size:0.9rem;color:#5a8fb0" }, "退火台全线操作入口，默认账号 op01"),
          error.value ? h("div", { class: "alert error" }, error.value) : null,
          h("label", {}, "工号"),
          h("input", {
            value: username.value,
            onInput: function (e) {
              username.value = e.target.value;
            },
          }),
          h("label", {}, "口令"),
          h("input", {
            type: "password",
            value: password.value,
            onInput: function (e) {
              password.value = e.target.value;
            },
          }),
          h(
            "button",
            { disabled: loading.value, onClick: submit },
            loading.value ? "正在校验…" : "进入系统"
          ),
        ]);
      };
    },
  });

  global.GlassLoginView = LoginView;
})(window);