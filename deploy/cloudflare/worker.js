// Cổng công khai của Odoo: chuyển request qua Workers VPC vào tunnel "impossible".

// Những đường không mở ra internet: quản lý database và biểu mẫu gửi email ẩn danh.
const BLOCKED = ["/web/database", "/website/form"];

function isBlocked(pathname) {
  let path = pathname;
  try {
    path = decodeURIComponent(pathname);
  } catch {
    return true;
  }
  path = path.toLowerCase().replace(/\/{2,}/g, "/");
  return BLOCKED.some((blocked) => path.includes(blocked));
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (isBlocked(url.pathname)) {
      return new Response("Không có quyền truy cập.", { status: 403 });
    }

    // Odoo bật proxy_mode chỉ tin các header này khi có X-Forwarded-Host.
    const headers = new Headers(request.headers);
    headers.set("X-Forwarded-Host", url.host);
    headers.set("X-Forwarded-Proto", "https");
    headers.set("X-Forwarded-For", request.headers.get("CF-Connecting-IP") ?? "");
    headers.delete("transfer-encoding");

    // Buffer non-GET/HEAD body để gửi kèm Content-Length cố định qua VPC tunnel.
    const hasBody = request.method !== "GET" && request.method !== "HEAD";
    const body = hasBody ? await request.arrayBuffer() : undefined;
    if (hasBody) {
      headers.set("Content-Length", String(body.byteLength));
    }

    // Ghép chuỗi để đường dẫn bắt đầu bằng "//" không đổi được máy đích.
    const target = `http://impossible-odoo:8069${url.pathname}${url.search}`;
    try {
      return await env.ODOO.fetch(
        new Request(target, {
          method: request.method,
          headers,
          body,
          redirect: "manual",
        }),
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      return new Response(`Bad Gateway: ${msg}`, { status: 502 });
    }
  },
};
