(function () {
  const { createApp, ref, computed, h } = Vue;

  const routes = {
    dashboard: GlassDashboardView,
    furnace: GlassFurnaceWizardView,
    anneal: GlassAnnealView,
    gauges: GlassGaugesView,
    shipping: GlassShippingView,
    slots: GlassSlotsView,
  };

  function parseRoute() {
    const hash = location.hash.replace(/^#\/?/, "") || "dashboard";
    return routes[hash] ? hash : "dashboard";
  }

  createApp({
    setup() {
      const authed = ref(!!GlassApi.getToken());
      const user = ref({ display: "操作员" });
      const route = ref(parseRoute());

      window.addEventListener("hashchange", function () {
        route.value = parseRoute();
      });

      function onLogin(u) {
        user.value = u;
        authed.value = true;
        location.hash = "#/dashboard";
        route.value = "dashboard";
      }

      async function logout() {
        try {
          await GlassApi.logout();
        } catch (_e) {
          /* ignore */
        }
        GlassApi.setToken("");
        authed.value = false;
        location.hash = "#/login";
      }

      const ActiveView = computed(function () {
        if (!authed.value) return GlassLoginView;
        return routes[route.value] || GlassDashboardView;
      });

      return function render() {
        if (!authed.value) {
          return h("div", { class: "main" }, [
            h(GlassLoginView, { onLoggedIn: onLogin }),
          ]);
        }
        return h("div", { class: "layout" }, [
          h(GlassSidebar, {
            route: route.value,
            user: user.value,
            onNavigate: function (id) {
              location.hash = "#/" + id;
              route.value = id;
            },
            onLogout: logout,
          }),
          h("main", { class: "main" }, [
            h(ActiveView.value, { key: route.value }),
          ]),
        ]);
      };
    },
  }).mount("#app");
})();