"""Translate technical Python/FFmpeg/API exceptions into clear Vietnamese messages."""
from __future__ import annotations

from typing import Any


def translate_error(raw_error: str | None, logs: str = "") -> dict[str, Any]:
    """Map raw error/log strings to a structured user-friendly Vietnamese payload."""
    combined = f"{raw_error or ''}\n{logs or ''}".lower()
    if "vision_qa_blocked" in combined:
        import re
        match = re.search(r"vision_qa_blocked ([a-z0-9_-]+) (.{1,150})", combined)
        detail = match.group(1) + " · " + match.group(2) if match else "Ảnh chưa đạt"
        return {"error_code": "VISION_QA_BLOCKED", "user_message_vi": detail,
                "suggested_action": "Tạo lại ảnh ở cảnh bị lỗi rồi tiếp tục dựng.",
                "recoverable": True}
    if "unboundlocalerror" in combined:
        return {"error_code": "PIPELINE_RUNTIME", "user_message_vi": "Lỗi xử lý nội bộ khi dựng cảnh.",
                "suggested_action": "Xem nhật ký tác vụ để xác định bước lỗi.", "recoverable": False}

    if (
        "unique constraint failed: publish_schedules.idempotency_key" in combined
        or "đã được đăng trước đó" in combined
        or "bỏ qua upload trùng" in combined
    ):
        return {
            "error_code": "DUPLICATE_UPLOAD",
            "user_message_vi": "Video này đã được đăng lên kênh YouTube này trước đó nên hệ thống tự bỏ qua để tiết kiệm lượt đăng.",
            "suggested_action": "Mở mục Lịch đăng & Kênh để xem link YouTube Studio của bản đã đăng.",
            "recoverable": True,
        }

    if "quotaexceeded" in combined or "daily quota exceeded" in combined:
        return {
            "error_code": "YOUTUBE_QUOTA_EXCEEDED",
            "user_message_vi": "Kênh YouTube đã hết hạn mức đăng trong ngày.",
            "suggested_action": "Chờ hạn mức tự đặt lại vào ngày mới (14:00–15:00 giờ Việt Nam) hoặc chọn kênh khác.",
            "recoverable": True,
        }

    if "invalid_scope" in combined:
        return {
            "error_code": "YOUTUBE_OAUTH_SCOPE_MISMATCH",
            "user_message_vi": "Quyền truy cập YouTube cũ chưa khớp danh sách quyền mới (invalid_scope).",
            "suggested_action": "Vào Lịch đăng & Kênh → kết nối lại kênh YouTube để cấp đủ quyền mới (nhất là quyền bình luận tự động).",
            "recoverable": True,
        }

    if "invalid_grant" in combined or "token_expired" in combined or "oauth token expired" in combined:
        return {
            "error_code": "YOUTUBE_TOKEN_EXPIRED",
            "user_message_vi": "Phiên đăng nhập YouTube đã hết hạn hoặc bị thu hồi quyền.",
            "suggested_action": "Vào Cấu hình → bấm '+ Kết nối kênh mới' để đăng nhập lại kênh này.",
            "recoverable": True,
        }

    if "not audit-verified" in combined or "unverified" in combined:
        return {
            "error_code": "YOUTUBE_UNVERIFIED_AUDIT",
            "user_message_vi": "Ứng dụng Google chưa được xác minh nên YouTube chỉ cho phép đăng ở chế độ Riêng tư.",
            "suggested_action": "Đăng ở chế độ Bản nháp riêng tư rồi bật Công khai/Lên lịch trực tiếp trên YouTube Studio.",
            "recoverable": True,
        }

    if "connectionclosedbeforeaudio" in combined or "close code 1006" in combined or "edge_tts" in combined:
        return {
            "error_code": "EDGE_TTS_RATE_LIMIT",
            "user_message_vi": "Máy chủ giọng đọc Edge TTS vừa tạm ngắt kết nối do giới hạn tần suất.",
            "suggested_action": "Các cảnh đã đọc trước đó đã được lưu sẵn. Chờ khoảng 30 giây rồi bấm Chạy tiếp tự động.",
            "recoverable": True,
        }

    if "manual provider requires an existing scene image" in combined:
        return {
            "error_code": "IMAGE_MANUAL_MISSING",
            "user_message_vi": "Dự án đang để chế độ ảnh Thủ công ($0) nhưng cảnh này chưa có ảnh tải lên.",
            "suggested_action": "Tải ảnh cho cảnh còn thiếu hoặc đổi dịch vụ ảnh trong Cấu hình sang Tự động / Cloudflare.",
            "recoverable": True,
        }

    if (
        "invalid api token" in combined
        or "invalid access token" in combined
        or ("cloudflare" in combined and ("401" in combined or "authentication error" in combined))
    ):
        return {
            "error_code": "CLOUDFLARE_TOKEN_INVALID",
            "user_message_vi": "Khóa Cloudflare Workers AI bị sai, hết hạn hoặc chưa cấp quyền Workers AI (HTTP 401).",
            "suggested_action": "Vào Cấu hình → Kết nối & Máy tính → tạo token Cloudflare mới có quyền Workers AI và bấm Kiểm tra.",
            "recoverable": True,
        }

    if "all_image_providers_unavailable" in combined:
        return {
            "error_code": "IMAGE_AUTO_UNAVAILABLE",
            "user_message_vi": "Hiện chưa có nguồn tạo ảnh tự động nào phản hồi (kịch bản của bạn vẫn được giữ nguyên).",
            "suggested_action": "Vào Cấu hình → Kết nối & Máy tính để thêm khóa Cloudflare Workers AI miễn phí, hoặc tải ảnh thủ công rồi bấm Chạy tiếp tự động.",
            "recoverable": True,
        }

    if "402" in combined or "payment required" in combined:
        return {
            "error_code": "IMAGE_PROVIDER_PAYMENT_REQUIRED",
            "user_message_vi": "Dịch vụ tạo ảnh yêu cầu trả phí cho lượt gọi này (HTTP 402).",
            "suggested_action": "Chuyển sang chế độ tải ảnh thủ công ($0) hoặc thêm khóa Cloudflare miễn phí trong Cấu hình.",
            "recoverable": True,
        }

    if "read operation timed out" in combined or "timed out" in combined or "timeouterror" in combined:
        return {
            "error_code": "GEMINI_TIMEOUT",
            "user_message_vi": "Máy chủ AI phản hồi quá chậm (hết thời gian chờ).",
            "suggested_action": "Các model đang quá tải tạm thời — chờ vài giây rồi bấm Thử lại.",
            "recoverable": True,
        }

    if (
        "http error 503" in combined
        or "service unavailable" in combined
        or ("503" in combined and any(tok in combined for tok in ("overloaded", "unavailable", "gemini_json")))
    ):
        return {
            "error_code": "GEMINI_OVERLOADED",
            "user_message_vi": "Máy chủ AI đang quá tải tạm thời (HTTP 503).",
            "suggested_action": "Hệ thống đã thử chuyển qua các model dự phòng nhưng máy chủ đang bận — chờ vài giây rồi bấm Thử lại.",
            "recoverable": True,
        }

    if "429" in combined or "resource_exhausted" in combined or "too many requests" in combined:
        return {
            "error_code": "IMAGE_PROVIDER_RATE_LIMIT",
            "user_message_vi": "Dịch vụ AI đang bị giới hạn tần suất hoặc tạm hết lượt miễn phí (HTTP 429).",
            "suggested_action": "Chờ vài phút rồi bấm Thử lại, hoặc dùng luồng ảnh thủ công ($0).",
            "recoverable": True,
        }

    if (
        "http error 404" in combined
        or "not_found" in combined
        or "no longer available to new users" in combined
        or "is not found for api version" in combined
    ):
        return {
            "error_code": "GEMINI_MODEL_NOT_FOUND",
            "user_message_vi": "Model AI đang cấu hình không còn khả dụng hoặc sai tên (HTTP 404).",
            "suggested_action": "Vào Cấu hình → Kết nối & Máy tính, đổi về model mặc định (gemini-3.5-flash-lite) rồi bấm Thử lại.",
            "recoverable": True,
        }

    if "cloudflare_api_token" in combined or "cloudflare_account_id" in combined:
        return {
            "error_code": "CLOUDFLARE_CONFIG_MISSING",
            "user_message_vi": "Chưa cấu hình đầy đủ khóa tạo ảnh miễn phí (Cloudflare).",
            "suggested_action": "Vào Cấu hình → Kết nối & Máy tính để nhập đủ mã tài khoản và khóa Cloudflare rồi lưu lại.",
            "recoverable": True,
        }

    if "connectionclosedbeforeaudio" in combined or "close code 1006" in combined or "edge_tts" in combined or "edge-tts" in combined:
        return {
            "error_code": "EDGE_TTS_CONNECTION_ERROR",
            "user_message_vi": "Kết nối tới máy chủ giọng đọc tiếng Việt bị ngắt tạm thời.",
            "suggested_action": "Kiểm tra kết nối Internet rồi bấm Thử lại (các cảnh đã có giọng sẽ tự dùng lại).",
            "recoverable": True,
        }

    if "too many states" in combined or (
        "generativelanguage.googleapis.com" in combined
        and ("http error 400" in combined or "invalid_argument" in combined)
    ):
        return {
            "error_code": "GEMINI_BAD_REQUEST",
            "user_message_vi": "Yêu cầu gửi tới AI vượt quá giới hạn cấu trúc dữ liệu (HTTP 400), không phải lỗi khóa Gemini.",
            "suggested_action": "Thử tạo lại video; nếu vẫn gặp lỗi hãy gửi chi tiết kỹ thuật để xử lý.",
            "recoverable": True,
        }

    if "gemini_api_key" in combined or "generativelanguage.googleapis.com" in combined:
        return {
            "error_code": "GEMINI_API_ERROR",
            "user_message_vi": "Thiếu khóa Gemini hoặc khóa không hợp lệ / bị từ chối.",
            "suggested_action": "Vào Cấu hình → Kết nối & Máy tính → kiểm tra khóa Gemini và bấm Kiểm tra kết nối AI.",
            "recoverable": True,
        }

    if "autopilot_manual_images_missing" in combined:
        return {
            "error_code": "AUTOPILOT_MANUAL_IMAGES_MISSING",
            "user_message_vi": "Chế độ tự động đang chọn tải ảnh thủ công ($0) nhưng dự án chưa có đủ ảnh các cảnh.",
            "suggested_action": "Thêm ảnh cho các cảnh còn thiếu trong Chỉnh sửa Video hoặc đổi cách tạo hình ảnh.",
            "recoverable": True,
        }

    if "auto-qa" in combined or "qa_report.json" in combined or "qa gate" in combined:
        return {
            "error_code": "QA_GATE_FAILED",
            "user_message_vi": "Video chưa đạt bước kiểm tra chất lượng tự động.",
            "suggested_action": "Xem lưu ý kiểm tra trong trang Chỉnh sửa Video, sửa cảnh lỗi rồi xuất lại.",
            "recoverable": True,
        }

    if (
        "winerror 5" in combined
        or "winerror 32" in combined
        or "permissionerror" in combined
        or "access is denied" in combined
        or "used by another process" in combined
    ):
        return {
            "error_code": "FILE_LOCKED_WINDOWS",
            "user_message_vi": "Tệp video hoặc hình ảnh đang được mở xem trước trên máy tính nên Windows tạm chặn ghi đè.",
            "suggested_action": "Bấm Xuất video MP4 một lần nữa để hệ thống tự ghi đè an toàn.",
            "recoverable": True,
        }

    if (
        "rendered video not found" in combined
        or "output mp4 not found" in combined
        or "output_vi.mp4" in combined
        or "output_en.mp4" in combined
        or "missing media" in combined
    ):
        return {
            "error_code": "MISSING_RENDERED_VIDEO",
            "user_message_vi": "Chưa tìm thấy file video MP4 đã xuất hoặc thiếu ảnh/clip của một số cảnh.",
            "suggested_action": "Đảm bảo đủ ảnh các cảnh rồi bấm Xuất video MP4 trước khi thực hiện bước này.",
            "recoverable": True,
        }

    if "ffmpeg" in combined or "nvenc" in combined or "ffprobe" in combined or "command failed" in combined:
        return {
            "error_code": "FFMPEG_ERROR",
            "user_message_vi": "Lỗi trong quá trình ghép hoặc xuất video trên máy tính.",
            "suggested_action": "Kiểm tra ảnh/clip đầu vào không bị hỏng và kiểm tra tình trạng máy trong Cấu hình.",
            "recoverable": True,
        }

    return {
        "error_code": "UNKNOWN_ERROR",
        "user_message_vi": "Tác vụ gặp sự cố không xác định trong quá trình xử lý.",
        "suggested_action": "Mở mục Xem chi tiết kỹ thuật bên dưới hoặc kiểm tra kết nối rồi bấm Thử lại.",
        "recoverable": True,
    }
