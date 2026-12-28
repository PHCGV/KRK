// Maximum-weight chronological alignment. A missing syllable must not borrow
// the next syllable's exact onset. Search only pairs inside the tolerance.
interface Pair {
  index: number;
  score: number;
  credit: number;
  prev?: Pair;
}

// When the same displacement repeats throughout the phrase, a purely local
// match aliases a late attack to the next beat. Estimate the displacement for
// pairing only. The singer is always scored against the original clock.
function consistentOffset(expected: number[], attacks: number[], tolerance: number) {
  if (expected.length < 6) return 0;
  const offsets: number[] = [];
  let first = 0;
  for (const start of expected) {
    while (first < attacks.length && attacks[first] < start - tolerance) first++;
    for (let i = first; i < attacks.length && attacks[i] <= start + tolerance; i++)
      offsets.push(attacks[i] - start);
  }
  // 80 ms is narrower than the 120 ms refractory interval on both clocks,
  // so each onset votes at most once within any candidate window.
  offsets.sort((a,b) => a-b);
  const onTime = offsets.filter(x => Math.abs(x) <= .04).length;
  let count = 0, offset = 0, left = 0;
  for (let right = 0; right < offsets.length; right++) {
    while (offsets[right] - offsets[left] > .08) left++;
    const size = right - left + 1;
    const median = offsets[(left + right) >> 1];
    if (size > count || (size === count && Math.abs(median) < Math.abs(offset))) {
      count = size;
      offset = median;
    }
  }
  return count > expected.length / 2 && count - onTime > expected.length / 5 && Math.abs(offset) >= .08
    ? offset : 0;
}

export function alignOnsets(expected: number[], attacks: number[], tolerance: number) {
  // Fenwick tree of best chains ending before each microphone onset.
  const shift = consistentOffset(expected, attacks, tolerance);
  const tree: (Pair | undefined)[] = Array(attacks.length + 1);
  function bestBefore(end: number) {
    let best: Pair | undefined;
    for (let i = end; i > 0; i -= i & -i) {
      const item = tree[i];
      if (item && (!best || item.score > best.score)) best = item;
    }
    return best;
  }
  const comparable = new Set<number>();
  let first = 0;
  for (const start of expected) {
    while (first < attacks.length && attacks[first] < start - tolerance) first++;
    let end = first;
    while (end < attacks.length && attacks[end] <= start + tolerance) end++;
    // Descending order prevents two matches for the same reference onset.
    for (let index = end - 1; index >= first; index--) {
      comparable.add(index);
      const prev = bestBefore(index);
      const delta = attacks[index] - start;
      const score = (prev?.score ?? 0) + Math.max(0, 1 - Math.abs(delta - shift) / tolerance);
      const credit = (prev?.credit ?? 0) + Math.max(0, 1 - Math.abs(delta) / tolerance);
      const pair = { index, score, credit, prev };
      for (let i = index + 1; i < tree.length; i += i & -i) {
        if ((tree[i]?.score ?? 0) < score) tree[i] = pair;
      }
    }
  }
  const best = bestBefore(attacks.length);
  const used = new Set<number>();
  for (let pair = best; pair; pair = pair.prev) used.add(pair.index);
  return { sum: best?.credit ?? 0, used, comparable };
}
