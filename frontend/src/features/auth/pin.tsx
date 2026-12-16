import { Field } from "@/components/ui/field";

export function Pin({ label = "MPIN", name = "pin", error }: { label?: string; name?: string; error?: string }) {
  return (
    <Field
      label={label}
      name={name}
      type="password"
      inputMode="numeric"
      autoComplete="off"
      pattern="[0-9]{4}"
      minLength={4}
      maxLength={4}
      required
      error={error}
      title="Enter four digits"
    />
  );
}
export function NewPin({ error }: { error?: string }) {
  return (
    <fieldset className="grid min-w-0 gap-3">
      <legend className="mb-2 text-sm text-muted">
        Choose four digits to approve payments. Avoid repeated pairs and sequences.
      </legend>
      <div className="grid grid-cols-2 gap-3">
        <Pin label="New MPIN" error={error} />
        <Pin name="confirm" label="Confirm MPIN" />
      </div>
    </fieldset>
  );
}
