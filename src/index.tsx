import { definePlugin, routerHook, toaster } from "@decky/api";
import { Navigation } from "@decky/ui";
import type { News } from "./model";
import { choose, set, start } from "./state";
import { Icon, Sign } from "./ui/parts";
import { FullScreen, ROUTE, SmallPanel, Title } from "./views/screens";
import { startMako } from "./views/tools";

const notice = ({ good, title, body }: News, appid: string) => toaster.toast({
  title, body, duration: good ? 4000 : 8000, critical: !good,
  logo: <Sign name={good ? "ok" : "no"} size={26} />,
  onClick: () => { choose(appid); set({ tab: "game" }); Navigation.Navigate(ROUTE); },
});

export default definePlugin(() => {
  const stops = [start(notice), startMako()];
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
