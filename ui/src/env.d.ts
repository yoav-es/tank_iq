/// <reference types="vite/client" />

// Let TypeScript resolve imports of single-file components.
declare module '*.vue' {
  import type { DefineComponent } from 'vue';
  const component: DefineComponent<object, object, unknown>;
  export default component;
}
