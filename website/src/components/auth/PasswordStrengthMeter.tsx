import { evaluatePasswordStrength } from "@/lib/passwordStrength";

export function PasswordStrengthMeter({
  password,
  id,
}: {
  password: string;
  id?: string;
}) {
  const strength = evaluatePasswordStrength(password);
  const segments = [1, 2, 3, 4];

  return (
    <div id={id} className="space-y-1 pt-1">
      <div className="flex items-center gap-2.5">
        <div className="grid flex-1 grid-cols-4 gap-1.5" aria-hidden="true">
          {segments.map((step) => {
            const active = strength.score >= step;
            return (
              <span
                key={step}
                className={`h-1 rounded-full transition-colors duration-200 ${
                  active ? strength.barColorClass : "bg-[#232C3F]"
                }`}
              />
            );
          })}
        </div>
        <span
          className={`min-w-[68px] text-right text-xs font-semibold ${
            strength.score > 0 ? strength.colorClass : "text-[#64748B]"
          }`}
        >
          {strength.label || "Tối thiểu 8"}
        </span>
      </div>
      {password.length > 0 && strength.hints.length > 0 && (
        <p className="text-[11px] text-[#94A3B8]">
          Gợi ý: {strength.hints[0]}
        </p>
      )}
    </div>
  );
}
