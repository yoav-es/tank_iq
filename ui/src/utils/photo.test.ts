// The size a photo is shrunk to before it is sent (utils/photo.ts).
import { describe, expect, it } from 'vitest';
import { fitWithin, MAX_SIDE } from './photo';

describe('fitWithin', () => {
  it('shrinks a phone photo to the reader’s size, keeping its proportions', () => {
    expect(fitWithin(4032, 3024)).toEqual({ width: MAX_SIDE, height: 1500 });
    expect(fitWithin(3024, 4032)).toEqual({ width: 1500, height: MAX_SIDE });
  });

  it('never enlarges a small photo', () => {
    expect(fitWithin(1200, 900)).toEqual({ width: 1200, height: 900 });
  });

  it('rounds to whole pixels', () => {
    expect(fitWithin(3000, 1001, 2000)).toEqual({ width: 2000, height: 667 });
  });
});
