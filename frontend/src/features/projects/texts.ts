import type { Phase } from "@/features/projects/types";

/** User-facing text of the projects feature. Each string lives here. */
export const PROJECT_TEXTS = {
  title: "Bộ slide của bạn",
  count: (total: number): string => `${total} bộ slide`,
  newDeck: "Bộ slide mới",
  empty: { title: "Chưa có bộ slide nào", hint: "Tạo một bộ slide và trợ lý sẽ hỏi những gì nó cần." },
  untitled: "Bộ slide chưa đặt tên",
  creating: "Đang tạo bộ slide",
  delete: {
    action: (name: string): string => `Xóa bộ slide ${name}`,
    confirm: "Xóa bộ slide",
    title: "Xóa bộ slide này?",
    body: (name: string): string => `Bộ slide "${name}" và cuộc trò chuyện của nó sẽ bị xóa. Không thể hoàn tác.`,
    submitting: "Đang xóa bộ slide",
  },
  slides: (count: number): string => `${count} slide`,
  noSlides: "Chưa có slide",
  thumbnailTitle: (name: string): string => `Slide đầu tiên của ${name}`,
  noThumbnail: "Chưa có bản xem trước",
  working: "Trợ lý đang làm việc",
  phase: {
    draft: "Bản nháp",
    interviewing: "Cần bạn trả lời",
    review: "Kế hoạch cần xem",
    approved: "Đã duyệt kế hoạch",
    generating: "Đang tạo",
    generated: "Sẵn sàng",
  } satisfies Record<Phase, string>,
} as const;
