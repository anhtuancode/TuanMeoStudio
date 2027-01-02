export type PasswordStrengthResult = {
  score: 0 | 1 | 2 | 3 | 4;
  label: string;
  colorClass: string;
  barColorClass: string;
  hints: string[];
};

const HAS_LOWER = /[a-z]/;
const HAS_UPPER = /[A-Z]/;
const HAS_DIGIT = /\d/;
const HAS_SPECIAL = /[^A-Za-z0-9\s]/;

export function evaluatePasswordStrength(password: string): PasswordStrengthResult {
  if (!password) {
    return {
      score: 0,
      label: "",
      colorClass: "text-[#64748B]",
      barColorClass: "bg-[#232C3F]",
      hints: ["Tối thiểu 8 ký tự"],
    };
  }

  const hints: string[] = [];
  let raw = 0;

  if (password.length >= 8) {
    raw += 1;
  } else {
    hints.push("Thêm ít nhất 8 ký tự");
  }

  const hasMixedCase = HAS_LOWER.test(password) && HAS_UPPER.test(password);
  if (hasMixedCase) {
    raw += 1;
  } else {
    hints.push("Kết hợp chữ hoa và chữ thường");
  }

  if (HAS_DIGIT.test(password)) {
    raw += 1;
  } else {
    hints.push("Thêm ít nhất 1 chữ số");
  }

  if (HAS_SPECIAL.test(password) || password.length >= 12) {
    raw += 1;
  } else {
    hints.push("Thêm ký tự đặc biệt (!@#$...) hoặc dùng từ 12 ký tự");
  }

  const score = Math.min(4, Math.max(1, raw)) as 1 | 2 | 3 | 4;

  switch (score) {
    case 1:
      return {
        score: 1,
        label: "Yếu",
        colorClass: "text-[#EF4444]",
        barColorClass: "bg-[#EF4444]",
        hints,
      };
    case 2:
      return {
        score: 2,
        label: "Trung bình",
        colorClass: "text-[#FF6B2C]",
        barColorClass: "bg-[#FF6B2C]",
        hints,
      };
    case 3:
      return {
        score: 3,
        label: "Khá",
        colorClass: "text-[#FACC15]",
        barColorClass: "bg-[#FACC15]",
        hints,
      };
    case 4:
      return {
        score: 4,
        label: "Mạnh",
        colorClass: "text-[#10B981]",
        barColorClass: "bg-[#10B981]",
        hints,
      };
  }
}
