(function (global) {
  const { defineComponent, h } = Vue;

  const SidebarNav = defineComponent({
    name: "SidebarNav",
    props: { route: String, user: Object },
    emits: ["navigate", "logout"],
    setup(props, ctx) {
      const items = [
        { id: "dashboard", label: "总览看板" },
        { id: "furnace", label: "炉温开次向导" },
        { id: "anneal", label: "退火曲线" },
        { id: "gauges", label: "测厚联检" },
        { id: "shipping", label: "出窑合格" },
        { id: "slots", label: "窑位占用" },
      ];
      return function render() {
        return h("aside", { class: "sidebar" }, [
          h("div", { class: "brand" }, "玻璃拉管退火台"),
          h(
            "nav",
            {},
            items.map(function (it) {
              return h(
                "a",
                {
                  href: "#/" + it.id,
                  class: props.route === it.id ? "active" : "",
                  onClick: function (e) {
                    e.preventDefault();
                    ctx.emit("navigate", it.id);
                  },
                },
                it.label
              );
            })
          ),
          h("div", { style: "padding:1rem;font-size:0.8rem;opacity:0.8" }, [
            props.user ? "当前：" + (props.user.display || props.user.username || "") : "",
            h(
              "button",
              {
                class: "secondary",
                style: "margin-top:0.5rem;width:100%",
                onClick: function () {
                  ctx.emit("logout");
                },
              },
              "退出登录"
            ),
          ]),
        ]);
      };
    },
  });

  global.GlassSidebar = SidebarNav;
})(window);