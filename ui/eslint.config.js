// ESLint: finds likely bugs and bad patterns (formatting is Prettier's job).
// `npm run lint` checks, `npm run lint:fix` fixes what can be fixed automatically.
import pluginVue from 'eslint-plugin-vue';
import { defineConfigWithVueTs, vueTsConfigs } from '@vue/eslint-config-typescript';
import skipFormatting from '@vue/eslint-config-prettier/skip-formatting';

export default defineConfigWithVueTs(
  { name: 'app/files', files: ['**/*.{ts,mts,vue}'] },
  // Build config files are outside tsconfig, so type-aware rules cannot run on them
  { name: 'app/ignores', ignores: ['dist/**', 'node_modules/**', '*.config.{js,ts}'] },

  // Vue rules: template mistakes, e.g. v-for without :key, mutating props
  pluginVue.configs['flat/recommended'],

  // TypeScript rules that use type information, e.g. a promise that is
  // neither awaited nor handled, so its error disappears silently
  vueTsConfigs.recommendedTypeChecked,

  // Turn off every rule that only concerns formatting (Prettier handles it)
  skipFormatting,
);
