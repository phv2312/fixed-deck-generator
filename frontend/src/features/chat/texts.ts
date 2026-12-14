import type { ToolStatus } from "@/features/chat/types";

interface ToolCounts {
  running: number;
  failed: number;
}

/** User-facing text of the chat feature. Each string lives here. */
export const CHAT_TEXTS = {
  panelLabel: "Trò chuyện",
  composer: {
    label: "Tin nhắn",
    placeholder: "Mô tả bộ slide bạn muốn, hoặc yêu cầu chỉnh sửa",
    send: "Gửi tin nhắn",
    hint: "Enter để gửi. Shift + Enter để xuống dòng.",
  },
  pictures: {
    attach: "Đính kèm ảnh",
    uploading: "Đang tải ảnh lên",
    listLabel: "Ảnh của bộ slide này",
    mentionLabel: "Ảnh để nhắc đến",
    mention: (id: string, name: string): string => `Nhắc đến ${name} bằng @${id}`,
  },
  empty: {
    title: "Bộ slide này dùng để làm gì?",
    body: "Cho trợ lý biết chủ đề và người sẽ xem. Gõ @ để dùng ảnh bạn đã đính kèm.",
  },
  assistantWorking: "Trợ lý đang làm việc",
  unavailable: "Không mở được cuộc trò chuyện này. Quay lại Tất cả bộ slide và mở một bộ slide còn tồn tại.",
  turnFailed: "Tin nhắn vừa rồi gửi không được. Hãy gửi lại.",
  tools: {
    used: (count: number): string => `Đã dùng ${count} công cụ`,
    using: "Đang dùng công cụ",
    summary: ({ running, failed }: ToolCounts): string => {
      const parts = [running > 0 ? `${running} đang chạy` : "", failed > 0 ? `${failed} lỗi` : ""].filter(Boolean);
      return parts.length > 0 ? parts.join(", ") : "Đã xong";
    },
    status: { running: "Đang chạy", done: "Xong", error: "Lỗi" } satisfies Record<ToolStatus, string>,
  },
} as const;
