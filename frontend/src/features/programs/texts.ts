import type { Program } from "@/features/programs/types";

/** User-facing text of the programs feature. Each string lives here. */
export const PROGRAM_TEXTS = {
  open: "Nghiên cứu",
  title: "Nghiên cứu nhiều bước",
  hint: "Trợ lý viết một chương trình chia việc cho nhiều tác vụ. Chương trình đọc được trang web công khai theo địa chỉ, không tìm kiếm được, và không tự sửa bộ slide.",
  goal: "Mục tiêu",
  start: "Bắt đầu",
  cancel: "Dừng",
  close: "Đóng",
  status: {
    writing: "Đang viết chương trình",
    running: "Đang chạy",
    waiting: "Đang chờ bạn trả lời",
    done: "Đã xong",
    failed: "Không thành công",
    cancelled: "Đã dừng",
  } satisfies Record<Program["status"], string>,
  progress: (calls: number, bound: number): string => `${calls}/${bound} lượt gọi`,
  result: "Kết quả",
  startFailed: "Chưa bắt đầu được. Máy chủ có thể không có sandbox, hoặc đã hết ngân sách token.",
  cancelFailed: "Không dừng được. Hãy thử lại.",
} as const;
