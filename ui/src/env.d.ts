/// <reference types="vite/client" />

/** The app version from package.json, filled in by Vite (vite.config.ts). */
declare const __APP_VERSION__: string;

// Let TypeScript resolve imports of single-file components.
declare module '*.vue' {
  import type { DefineComponent } from 'vue';
  const component: DefineComponent<object, object, unknown>;
  export default component;
}
