// ui/src/composables/useToast.ts
import { ref } from 'vue';

/** A short message after an action, optionally with Undo. */
export interface Toast {
  id: number;
  text: string;
  type: 'success' | 'error';
  undo?: () => Promise<void>;
}

// One message for the whole app (shown by AppToast in App.vue), so a page can
// show a message and the next page still shows it
const toast = ref<Toast | null>(null);
let timer: ReturnType<typeof setTimeout> | undefined;

/** Show a message; one with Undo stays longer, to leave time to use it. */
function showToast(text: string, type: Toast['type'], undo?: Toast['undo']): void {
  clearTimeout(timer);
  toast.value = { id: Date.now(), text, type, undo };
  timer = setTimeout(() => (toast.value = null), undo ? 8000 : 4000);
}

function clearToast(): void {
  clearTimeout(timer);
  toast.value = null;
}

/** Run the message's Undo, once. */
async function undoToast(): Promise<void> {
  const undo = toast.value?.undo;
  clearToast();
  await undo?.();
}

export function useToast() {
  return { toast, showToast, clearToast, undoToast };
}
