declare module "upstream:mako" {
  import type { ReactNode } from "react";
  const plugin: () => { content?: ReactNode; onDismount?: () => void };
  export default plugin;
}
interface Window { SP_REACT: typeof import("react") }
