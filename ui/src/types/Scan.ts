// ui/src/types/Scan.ts
import type { components } from './api';

/** What a photo shows: a receipt, the pump's screen or the trip meter. */
export type ScanKind = components['schemas']['ScanResult']['kind'];

/**
 * POST /scan/{kind}: the numbers read from one photo, each with `sure`. Always
 * in litres, km and the price per litre, whatever units the car shows.
 */
export type ScanResult = components['schemas']['ScanResult'];

/** One number read from a photo. */
export type ScanField = components['schemas']['ScanField'];
