// Manifest V3 popup script for TuanMeoStudio Threads 1-Click Collector.
// Strictly user-initiated on the currently viewed tab; no background scraping.

let capturedPayload = null;

function extractThreadsFromDom() {
  const clean = (s) => (s || "").replace(/\s+/g, " ").trim();
  const NOISE_RE = /^(Thích|Trả lời|Đăng lại|Chia sẻ|Like|Reply|Repost|Share|Theo dõi|Follow|Xem bản dịch|See translation|\d+\s*(giờ|phút|ngày|tuần|h|m|d|w))$/i;

  const blocks = [];
  const seenText = new Set();

  // Threads posts/replies render inside pressable/article containers or dir="auto" blocks.
  const containers = Array.from(
    document.querySelectorAll('[data-pressable-container="true"], article, [role="article"]')
  );

  for (const el of containers) {
    // Find user handle link
    let handle = "@threads_user";
    const links = Array.from(el.querySelectorAll('a[href*="/@"]'));
    for (const a of links) {
      const m = (a.getAttribute("href") || "").match(/\/@([A-Za-z0-9._]+)/);
      if (m && m[1]) {
        handle = "@" + m[1];
        break;
      }
    }

    // Collect meaningful text spans inside this post/reply block
    const dirNodes = Array.from(el.querySelectorAll('[dir="auto"], span'));
    const parts = [];
    for (const node of dirNodes) {
      if (node.querySelector('[dir="auto"]')) continue;
      const t = clean(node.innerText || node.textContent);
      if (!t || t.length < 2) continue;
      if (t === handle || t === handle.slice(1)) continue;
      if (NOISE_RE.test(t)) continue;
      if (/^\d+([.,]\d+)?[KkMm]?$/.test(t)) continue;
      if (!parts.includes(t)) parts.push(t);
    }

    const text = clean(parts.join(" "));
    if (!text || text.length < 6) continue;
    const dedupeKey = handle.toLowerCase() + "|" + text.slice(0, 120).toLowerCase();
    if (seenText.has(dedupeKey)) continue;
    seenText.add(dedupeKey);

    // Extract visible engagement numbers (likes / replies) near action buttons
    let likes = "";
    let comments = "";
    const nums = Array.from(el.querySelectorAll("span"))
      .map((n) => clean(n.textContent))
      .filter((t) => /^\d+([.,]\d+)?[KkMm]?$/.test(t));
    if (nums.length >= 1) likes = nums[0];
    if (nums.length >= 2) comments = nums[1];

    blocks.push({ handle, text: text.slice(0, 320), likes, comments });
    if (blocks.length >= 35) break;
  }

  if (blocks.length === 0) {
    const sel = clean(window.getSelection ? String(window.getSelection()) : "");
    return {
      source_url: window.location.href,
      root_post: sel ? { handle: "@chu_thot", text: sel.slice(0, 320), likes: "", comments: "" } : null,
      replies: [],
    };
  }

  return {
    source_url: window.location.href,
    root_post: blocks[0],
    replies: blocks.slice(1),
  };
}

function showStatus(text, isOk) {
  const el = document.getElementById("statusMsg");
  el.textContent = text;
  el.className = "msg " + (isOk ? "ok" : "err");
}

async function loadSavedStudioUrl() {
  const { studioUrl } = await chrome.storage.local.get("studioUrl");
  if (studioUrl) {
    document.getElementById("studioUrl").value = studioUrl;
  }
}

async function scanActiveTab() {
  const badge = document.getElementById("captureBadge");
  const rootPreview = document.getElementById("rootPreview");
  const replyCountTxt = document.getElementById("replyCountTxt");

  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    const url = (tab && tab.url) || "";
    if (!tab || !tab.id || !/^https?:\/\/(www\.)?threads\.(net|com)\//i.test(url)) {
      capturedPayload = null;
      badge.textContent = "Dán thủ công";
      replyCountTxt.textContent = "Mở threads.net hoặc dán nội dung bên trên";
      return;
    }

    const results = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: extractThreadsFromDom,
    });
    const data = results && results[0] ? results[0].result : null;
    if (data && data.root_post && data.root_post.text) {
      capturedPayload = data;
      rootPreview.value = `${data.root_post.handle}: ${data.root_post.text}`;
      replyCountTxt.textContent = `Đã bắt được ${data.replies.length} bình luận trên trang`;
      badge.textContent = `Đã bắt ${1 + data.replies.length} mục`;
    } else {
      capturedPayload = { source_url: url, root_post: null, replies: [] };
      badge.textContent = "Chưa thấy bài";
      replyCountTxt.textContent = "Cuộn nhẹ trang Threads rồi bấm Quét lại";
    }
  } catch (err) {
    capturedPayload = null;
    badge.textContent = "Dán thủ công";
    replyCountTxt.textContent = "Có thể dán trực tiếp văn bản vào ô trên";
  }
}

async function sendToStudio() {
  const sendBtn = document.getElementById("sendBtn");
  const studioBase = document.getElementById("studioUrl").value.trim().replace(/\/+$/, "") || "http://127.0.0.1:8000";
  const topic = document.getElementById("topicSelect").value;
  const editedText = document.getElementById("rootPreview").value.trim();

  await chrome.storage.local.set({ studioUrl: studioBase });

  if (!editedText && (!capturedPayload || !capturedPayload.root_post)) {
    showStatus("Chưa có nội dung bài viết hoặc bình luận để gửi.", false);
    return;
  }

  sendBtn.disabled = true;
  sendBtn.textContent = "Đang gửi về Studio...";

  try {
    let body;
    if (capturedPayload && capturedPayload.root_post) {
      const colonIdx = editedText.indexOf(":");
      const rootText = colonIdx > 0 && editedText.startsWith("@")
        ? editedText.slice(colonIdx + 1).trim()
        : editedText;
      body = {
        topic,
        source_url: capturedPayload.source_url || "",
        root_post: {
          ...capturedPayload.root_post,
          text: rootText || capturedPayload.root_post.text,
        },
        replies: capturedPayload.replies || [],
      };
    } else {
      body = {
        topic,
        raw_text: editedText,
      };
    }

    const resp = await fetch(`${studioBase}/api/threads/inbox`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });

    if (!resp.ok) {
      const detail = await resp.text();
      throw new Error(detail || `Mã lỗi ${resp.status}`);
    }
    const saved = await resp.json();
    const item = saved.item || {};
    showStatus(
      `✓ Đã lưu vào Kho (${item.topic_label || "Threads"}) — ${(item.replies || []).length} bình luận sẵn sàng lọc!`,
      true
    );
  } catch (err) {
    showStatus(`Không kết nối được Studio (${studioBase}). Hãy bật Tuấn Mèo Studio trước.`, false);
  } finally {
    sendBtn.disabled = false;
    sendBtn.textContent = "Gửi vào Kho Chủ Đề Studio →";
  }
}

document.addEventListener("DOMContentLoaded", async () => {
  await loadSavedStudioUrl();
  await scanActiveTab();

  document.getElementById("rescanBtn").addEventListener("click", () => {
    scanActiveTab();
  });
  document.getElementById("sendBtn").addEventListener("click", () => {
    sendToStudio();
  });
  document.getElementById("openStudioBtn").addEventListener("click", async () => {
    const studioBase = document.getElementById("studioUrl").value.trim().replace(/\/+$/, "") || "http://127.0.0.1:8000";
    await chrome.tabs.create({ url: `${studioBase}/threads` });
  });
});
