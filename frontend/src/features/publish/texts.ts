import type { PublishHoldCode } from "@/features/publish/types";

/** User-facing text of the publish feature. Each string lives here. */
export const PUBLISH_TEXTS = {
  open: "Phát hành",
  title: "Phát hành bộ slide",
  checking: "Đang kiểm tra các slide",
  ready: "Không còn gì chặn. Bạn phát hành đúng bản đang xem.",
  held: "Cần xử lý các mục sau, hoặc bấm Cho qua, trước khi phát hành.",
  slide: (n: number): string => `Slide ${n}`,
  deck: "Cả bộ slide",
  hold: {
    placeholder: "Đang là bản tạm, chưa có nội dung.",
    layout: "Còn lỗi bố cục.",
    unchecked: "Chưa kiểm tra được bằng trình duyệt.",
    no_verdict: "Chưa được kiểm tra cho phiên bản này.",
    findings: "Người kiểm tra thấy vấn đề.",
    writing: "Trợ lý đang viết slide. Hãy đợi xong hoặc dừng tạo.",
  } satisfies Record<PublishHoldCode, string>,
  override: "Cho qua",
  overridden: "Đã cho qua",
  review: "Kiểm tra lại",
  reviewing: "Đang kiểm tra",
  publish: "Phát hành bản này",
  publishing: "Đang phát hành",
  close: "Đóng",
  published: (at: string): string => `Đã phát hành lúc ${new Date(at).toLocaleString("vi-VN")}.`,
  outdated: "Bộ slide đã đổi sau bản phát hành này.",
  view: "Mở bản phát hành",
  download: "Tải về",
  failed: {
    StaleDeckRevisionError: "Bộ slide đã đổi. Hãy xem lại rồi phát hành.",
    PublishHeldError: "Vẫn còn slide chưa đạt.",
  } as Readonly<Record<string, string>>,
} as const;
