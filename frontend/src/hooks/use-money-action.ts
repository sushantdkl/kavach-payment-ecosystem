"use client";

import { useActionState, useRef } from "react";

/**
 * For forms that move money. Every attempt of one form carries the same key, so pressing again after
 * a lost answer cannot pay twice. A new form gets a new key.
 */
export function useMoneyAction<State>(action: (state: State, form: FormData) => Promise<State>, start: State) {
  const key = useRef("");
  return useActionState(async (state: State, form: FormData) => {
    key.current ||= crypto.randomUUID();
    form.set("key", key.current);
    return action(state, form);
  }, start as Awaited<State>);
}
