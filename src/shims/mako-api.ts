// The Decky API as MAKO's own panel sees it: its backend calls and events carry "mako__",
// matching py_modules/afg/tools/mako/host.py. Everything else is Decky's.
import * as api from "@decky/api";

const own = "mako__";
type Listener = (...args: unknown[]) => void;

export const callable = ((route: string) => api.callable(own + route)) as typeof api.callable;
export const call = ((route: string, ...args: unknown[]) =>
  (api.call as (r: string, ...a: unknown[]) => Promise<unknown>)(own + route, ...args)) as typeof api.call;
export const addEventListener = ((event: string, fn: Listener) => api.addEventListener(own + event, fn)) as typeof api.addEventListener;
export const removeEventListener = ((event: string, fn: Listener) => api.removeEventListener(own + event, fn)) as typeof api.removeEventListener;
export const { definePlugin, toaster, openFilePicker, routerHook, useQuickAccessVisible } = api;
export { FileSelectionType } from "@decky/api";
