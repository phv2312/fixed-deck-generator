import type { UsageTier } from "@/features/usage/types";

/** User-facing text of the usage feature. Each string lives here. */
export const USAGE_TEXTS = {
  open: (percent: number): string => `Mức dùng token: đã dùng ${percent}% ngân sách`,
  heading: "ngân sách token đã dùng",
  remaining: (left: string): string => `còn ${left}`,
  exhausted: "Đã hết ngân sách",
  usedOfBudget: (percent: number, budget: string): string => `token còn lại. Đã dùng ${percent}% của ${budget}`,
  tier: {
    cheap: "Tiết kiệm",
    moderate: "Vừa phải",
    near: "Gần hết",
    limit: "Hết ngân sách",
  } satisfies Record<UsageTier, string>,
  hint: {
    cheap: "Còn nhiều ngân sách. Các phản hồi vẫn tiết kiệm.",
    moderate: "Đã dùng khoảng một nửa ngân sách. Hãy cân nhắc các yêu cầu tiếp theo.",
    near: "Ngân sách sắp hết. Tăng ngân sách để tiếp tục làm việc.",
    limit: "Đã hết ngân sách. Tăng ngân sách để gửi tin nhắn hoặc dùng AI chỉnh sửa.",
  } satisfies Record<UsageTier, string>,
  used: (used: string, budget: string): string => `Đã dùng ${used}/${budget} token`,
  left: (left: string): string => `Còn ${left} token`,
  input: "Đầu vào",
  output: "Đầu ra",
  cached: (cached: string, share: number): string => `${cached} được lưu đệm (${share}% đầu vào)`,
  budget: { label: "Ngân sách token", save: "Lưu ngân sách", saving: "Đang lưu ngân sách", invalid: "Nhập số nguyên từ 1 đến 1.000.000.000." },
  loadFailed: "Không tải được mức dùng token.",
  blocked: "Bộ slide này đã dùng hết ngân sách token. Tăng ngân sách trong bảng mức dùng để tiếp tục.",
} as const;
