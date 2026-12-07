<!-- A large, faded wheel outline behind the content (decoration only, hidden from screen readers) -->
<template>
  <svg
    class="wheel"
    aria-hidden="true"
    focusable="false"
    viewBox="0 0 200 200"
    fill="none"
    stroke="currentColor"
  >
    <circle cx="100" cy="100" r="92" stroke-width="14" />
    <circle
      cx="100"
      cy="100"
      r="92"
      stroke-width="2"
      stroke-dasharray="3 9"
      transform="scale(0.86) translate(16.3 16.3)"
    />
    <circle cx="100" cy="100" r="60" stroke-width="6" />
    <circle cx="100" cy="100" r="16" stroke-width="6" />
    <path
      d="M100 84V40M115.2 95.1l41.8-13.6M109.4 112.9l25.9 35.6M90.6 112.9l-25.9 35.6M84.8 95.1 43 81.5"
      stroke-width="8"
      stroke-linecap="round"
    />
    <circle cx="100" cy="100" r="4" fill="currentColor" stroke="none" />
  </svg>
</template>

<style scoped>
/* Sits in a positioned, isolated parent: above its background, below its content */
.wheel {
  position: absolute;
  z-index: -1;
  top: 50%;
  right: -170px;
  width: 620px;
  height: 620px;
  margin-top: -310px;
  color: var(--color-accent);
  opacity: 0.16;
  pointer-events: none;
}

@media (max-width: 768px) {
  .wheel {
    right: -120px;
    width: 340px;
    height: 340px;
    margin-top: -170px;
  }
}
</style>
