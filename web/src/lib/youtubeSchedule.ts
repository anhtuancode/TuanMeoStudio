export function youtubeSchedule(date: string, hour: string, minute: string) {
  if (!date || !hour || !minute || (hour === "24" && minute !== "00")) return "";
  // 24:00 là nửa đêm ngày kế tiếp. API nhận giờ Việt Nam theo dạng YYYY-MM-DDTHH:mm.
  const local = new Date(`${date}T${hour}:${minute}Z`);
  return Number.isFinite(local.getTime()) ? local.toISOString().slice(0, 16) : "";
}
