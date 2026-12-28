const visualRefreshMs = 1000 / 30;

export function createMediaVisualClock(reportTime: () => void) {
  let timer: ReturnType<typeof setInterval> | undefined;

  return {
    start() {
      if (timer !== undefined) return;
      timer = setInterval(reportTime, visualRefreshMs);
      reportTime();
    },
    stop() {
      if (timer === undefined) return;
      clearInterval(timer);
      timer = undefined;
    },
  };
}
