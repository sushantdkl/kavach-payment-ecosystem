// Relative, like the other modules with unit tests, so the test runner needs no alias.
import { count, figure, onDayAtTime, words } from "../../lib/format";
import type { TrainingStatus } from "@/types/kavach";

const names: Record<string, string> = {
  random_forest: "Random Forest",
  xgboost: "XGBoost",
  ewma: "EWMA",
  isolation_forest: "Isolation Forest",
};
export const algorithm = (a: string) => names[a] ?? words(a);

/** Why a new model was not used: "ewma: worse_on_day" -> "Worse than EWMA on day". */
export function objection(reason: string): string {
  const at = reason.indexOf(": ");
  const rival = at < 0 ? "" : reason.slice(0, at);
  const why = at < 0 ? reason : reason.slice(at + 2);
  if (!rival) return words(why);
  // In a sentence: "EWMA" and "Random Forest" keep their capitals, "last value" does not.
  const than = rival.startsWith("model_") ? `model #${rival.slice(6)}` : (names[rival] ?? rival.replaceAll("_", " "));
  if (why === "not_3_percent_better") return `Not 3% better than ${than}`;
  if (why === "misses_more_of_rising_demand") return `Misses more rising demand than ${than}`;
  if (why.startsWith("worse_on_")) return `Worse than ${than} on ${why.slice(9).replaceAll("_", " ")}`;
  return `${than}: ${why.replaceAll("_", " ")}`;
}

/** A training's outcome is that of its forecast; the detector's is shown with the models. */
export function result(outcome: string | null, started: boolean): string {
  const said: Record<string, string> = {
    promoted: "Forecast promoted",
    kept: "Forecast rejected",
    not_enough_data: "Not enough data",
    failed: "Failed",
  };
  if (!outcome) return started ? "Running" : "Waiting";
  return said[outcome] ?? words(outcome);
}

export type Explained = { tone: "quiet" | "good" | "warn"; title: string; detail: string; health?: string };

function reason(code: string, s: TrainingStatus): string {
  const reasons: Record<string, string> = {
    first_model: "there is no model yet",
    forecasts_got_worse: `live forecasts were more than ${s.rule.degraded} times worse than promised`,
    enough_new_data: `at least ${count(s.rule.enough_new)} new windows`,
    scheduled: `${s.rule.every_hours} hours since the last training`,
    operator: "an operator asked",
  };
  return reasons[code] ?? code.replaceAll("_", " ");
}

function holder(s: TrainingStatus): string {
  const run = s.held_by;
  if (!run) return "";
  const since = onDayAtTime(run.started_at);
  return run.family === "pause"
    ? `Training has been paused since ${since} (${run.name}).`
    : `Run ${run.name} has been measured since ${since}.`;
}

/** The champion's recent live error against the error measured before it was promoted. */
function health(s: TrainingStatus): string | undefined {
  if (s.promised_error === null) return undefined;
  if (s.live_error === null)
    return `The model in use has fewer than ${s.rule.checked} checked forecasts in the last 30 minutes.`;
  return `Live error ${figure(s.live_error)} against ${figure(s.promised_error)} measured before promotion. Above ${s.rule.degraded} times that, it is retrained.`;
}

/** What the trainer is doing or waiting for, in words. It says plainly why nothing happens. */
export function trainingNow(s: TrainingStatus): Explained {
  const fresh = s.new_windows
    ? `${count(s.new_windows)} new ${s.new_windows === 1 ? "window" : "windows"}`
    : "No new windows";
  const ready = s.new_windows
    ? `${fresh} ${s.new_windows === 1 ? "is" : "are"} ready`
    : "No new windows were measured since the last training";
  const found = { health: health(s) };
  if (s.state === "training" && s.open?.started_at)
    return {
      ...found,
      tone: "good",
      title: "Training now",
      detail: `Started ${onDayAtTime(s.open.started_at)} because ${reason(s.open.trigger, s)}.`,
    };
  if (s.state === "waiting_for_measurement")
    return {
      ...found,
      tone: "warn",
      title: "Waiting for a measurement to end",
      detail: `${holder(s)} Training uses processor time and would disturb it. ${ready}${s.next ? `; training starts within a minute of the end because ${reason(s.next, s)}` : ""}.`,
    };
  if (s.state === "asked" && s.open)
    return {
      ...found,
      tone: "quiet",
      title: "Asked for, starts within a minute",
      detail: `Asked ${onDayAtTime(s.open.asked_at)} because ${reason(s.open.trigger, s)}.`,
    };
  if (s.state === "due" && s.next)
    return {
      ...found,
      tone: "quiet",
      title: "Starts within a minute",
      detail: `Because ${reason(s.next, s)}. ${fresh} since the last training.`,
    };
  if (s.state === "up_to_date")
    return {
      ...found,
      tone: "good",
      title: "Up to date",
      detail: `${fresh} since the last training. The next starts at ${count(s.rule.enough_new)} new windows, or ${s.rule.every_hours} hours after the last one.`,
    };
  return s.last
    ? {
        ...found,
        tone: "quiet",
        title: "Waiting for new data",
        detail: `${fresh} since the last training. Another needs at least ${count(s.rule.fewest)}.`,
      }
    : {
        ...found,
        tone: "quiet",
        title: "Not enough data for a first model",
        detail: `${count(s.new_windows)} of the ${count(s.rule.fewest)} usable windows needed are measured.`,
      };
}
