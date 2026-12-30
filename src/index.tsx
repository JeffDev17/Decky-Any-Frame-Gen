import { definePlugin, routerHook } from "@decky/api";
import { start } from "./state";
import { Icon } from "./ui/parts";
import { FullScreen, ROUTE, SmallPanel, Title } from "./views/screens";
import { startMako } from "./views/tools";

export default definePlugin(() => {
  const stops = [start(), startMako()];
  routerHook.addRoute(ROUTE, FullScreen, { exact: true });
  return {
    name: "Any Frame Gen",
    titleView: <Title />,
    content: <SmallPanel />,
    icon: <Icon name="M2 7h9v10H2z M14 7h1v10 M18 7h1v10 M22 7v10" size={18} />,
    onDismount() {
      routerHook.removeRoute(ROUTE);
      stops.forEach((stop) => stop());
    },
  };
});
