import type { HoldCode } from "@/features/runs/types";

/** User-facing text of the runs feature. Each string lives here. */
export const RUN_TEXTS = {
  cancel: "Dừng tạo",
  retry: "Thử lại",
  held: (count: number): string => `${count} slide chưa viết được và đang dùng bản tạm. Thử lại sẽ viết lại các slide còn dùng bản tạm.`,
  hold: {
    provider: "Dịch vụ AI không phản hồi. Hãy thử lại sau.",
    budget: "Đã hết ngân sách token. Tăng ngân sách rồi thử lại.",
    crashed: "Máy chủ đã dừng nhiều lần khi viết slide. Sửa slide đó trong kế hoạch rồi thử lại.",
    error: "Có lỗi khi viết slide. Hãy thử lại.",
  } satisfies Record<HoldCode, string>,
  kept: (count: number): string => `Đã giữ ${count} slide bạn sửa trong lúc tạo.`,
  cancelled: "Đã dừng tạo bộ slide. Hãy nhắn trợ lý nếu bạn muốn tạo lại.",
  failed: "Tạo bộ slide không thành công. Hãy nhắn trợ lý tạo lại.",
  cancelFailed: "Không dừng được. Hãy thử lại.",
  actionFailed: "Không thực hiện được. Hãy thử lại khi trợ lý đã xong.",
} as const;
