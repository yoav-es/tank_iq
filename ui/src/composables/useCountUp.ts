// ui/src/composables/useCountUp.ts
import { onBeforeUnmount, ref, watch, type Ref } from 'vue';

/**
 * A number that counts up from zero to its value when the value arrives or changes
 * (about 0.9 s, slowing down at the end). People who ask their system for less
 * motion get the value at once.
 */
export function useCountUp(
  source: () => number | null | undefined,
  duration = 900,
): Ref<number | null> {
  const shown = ref<number | null>(null);
  let frame = 0;

  watch(
    source,
    (target) => {
      cancelAnimationFrame(frame);
      if (target === null || target === undefined || isNaN(target)) {
        shown.value = null;
        return;
      }
      const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
      if (reduce) {
        shown.value = target;
        return;
      }
      const from = shown.value ?? 0;
      const start = performance.now();
      const step = (now: number) => {
        const t = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - t, 3);
        shown.value = from + (target - from) * eased;
        if (t < 1) frame = requestAnimationFrame(step);
      };
      frame = requestAnimationFrame(step);
    },
    { immediate: true },
  );

  onBeforeUnmount(() => cancelAnimationFrame(frame));
  return shown;
}
