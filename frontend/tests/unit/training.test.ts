import { expect, test } from "vitest";
import { objection, result, trainingNow } from "../../src/features/kavach/training";
import type { TrainingStatus } from "../../src/types/kavach";

const status = (more: Partial<TrainingStatus>): TrainingStatus => ({
  state: "not_enough_data",
  next: null,
  held_by: null,
  collecting: null,
  open: null,
  last: null,
  hours_since: null,
  new_windows: 0,
  live_error: null,
  promised_error: null,
  rule: { fewest: 720, enough_new: 1440, every_hours: 6, degraded: 1.5, checked: 60 },
  ...more,
});

test("a measurement that holds training is named, with the data that waits", () => {
  const held_by = { name: "collect-pause-1", purpose: "comparison", family: "pause", started_at: "2026-12-20T19:37:02Z" };
  const found = trainingNow(status({ state: "waiting_for_measurement", held_by, new_windows: 11752, next: "enough_new_data" }));
  expect(found.tone).toBe("warn");
  expect(found.detail).toContain("Training has been paused since");
  expect(found.detail).toContain("collect-pause-1");
  expect(found.detail).toContain("11,752 new windows are ready");
  expect(found.detail).toContain("at least 1,440 new windows");
  const none = trainingNow(status({ state: "waiting_for_measurement", held_by, new_windows: 0 }));
  expect(none.detail).toContain("No new windows were measured since the last training.");
});

test("too little data is counted against what a first model needs", () => {
  expect(trainingNow(status({ new_windows: 300 })).detail).toBe("300 of the 720 usable windows needed are measured.");
  const after = trainingNow(status({ new_windows: 1, last: "2026-12-20T01:46:00Z" }));
  expect(after.title).toBe("Waiting for new data");
  expect(after.detail).toContain("1 new window since");
});

test("reasons against a model name the rule it lost to", () => {
  expect(objection("ewma: worse_on_day")).toBe("Worse than EWMA on day");
  expect(objection("ewma: worse_on_attack_credentials")).toBe("Worse than EWMA on attack credentials");
  expect(objection("model_58: not_3_percent_better")).toBe("Not 3% better than model #58");
  expect(objection("moving_average: misses_more_of_rising_demand")).toBe("Misses more rising demand than moving average");
  expect(objection("last_value: not_3_percent_better")).toBe("Not 3% better than last value");
  expect(objection("test_lacks_spike")).toBe("Test lacks spike");
  expect(result("kept", true)).toBe("Forecast rejected");
  expect(result(null, false)).toBe("Waiting");
});

test("the model in use is judged on its live error only when enough forecasts were checked", () => {
  expect(trainingNow(status({})).health).toBeUndefined();
  expect(trainingNow(status({ promised_error: 0.8 })).health).toContain("fewer than 60 checked forecasts");
  expect(trainingNow(status({ promised_error: 0.8, live_error: 0.9 })).health).toContain("Live error 0.90 against 0.80");
});
