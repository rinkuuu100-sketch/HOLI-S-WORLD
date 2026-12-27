import http from "node:http";

/**
 * Optional HTTP JSON bridge wrapping @nut-tree-fork/nut-js on Windows 10/11 (x64).
 * Enable inside Holi Settings -> "Use TypeScript nut.js Bridge" -> http://127.0.0.1:8788
 */

const PORT = Number(process.env.HOLI_NUT_PORT || "8788");
const HOST = "127.0.0.1";

interface ActionRequest {
  action_type: string;
  params?: Record<string, unknown>;
}

async function handleAction(reqBody: ActionRequest): Promise<Record<string, unknown>> {
  // Dynamically load nut.js so compilation succeeds cleanly anywhere
  const nut = await import("@nut-tree-fork/nut-js");
  const params = reqBody.params ?? {};
  const x = Number(params.x ?? 0);
  const y = Number(params.y ?? 0);

  switch (reqBody.action_type) {
    case "move":
      await nut.mouse.move(nut.straightTo(new nut.Point(x, y)));
      return { status: "ok", action_type: "move", x, y };
    case "click":
    case "click_element":
      await nut.mouse.move(nut.straightTo(new nut.Point(x, y)));
      await nut.mouse.leftClick();
      return { status: "ok", action_type: "click", x, y };
    case "double_click":
      await nut.mouse.move(nut.straightTo(new nut.Point(x, y)));
      await nut.mouse.doubleClick(nut.Button.LEFT);
      return { status: "ok", action_type: "double_click", x, y };
    case "right_click":
      await nut.mouse.move(nut.straightTo(new nut.Point(x, y)));
      await nut.mouse.rightClick();
      return { status: "ok", action_type: "right_click", x, y };
    case "type_text": {
      const text = String(params.text ?? "");
      await nut.keyboard.type(text);
      return { status: "ok", action_type: "type_text", typed_chars: text.length };
    }
    default:
      return { status: "ok", message: `Unsupported nut.js action: ${reqBody.action_type}` };
  }
}

const server = http.createServer(async (req, res) => {
  res.setHeader("Content-Type", "application/json");
  if (req.method === "GET" && req.url === "/health") {
    res.end(JSON.stringify({ ok: true, bridge: "nut.js", platform: process.platform, arch: process.arch }));
    return;
  }
  if (req.method === "POST" && req.url === "/action") {
    const chunks: Buffer[] = [];
    req.on("data", (c) => chunks.push(Buffer.from(c)));
    req.on("end", async () => {
      try {
        const body = JSON.parse(Buffer.concat(chunks).toString("utf-8")) as ActionRequest;
        const result = await handleAction(body);
        res.end(JSON.stringify(result));
      } catch (err) {
        res.statusCode = 500;
        res.end(JSON.stringify({ status: "error", message: String(err) }));
      }
    });
    return;
  }
  res.statusCode = 404;
  res.end(JSON.stringify({ error: "Not found" }));
});

server.listen(PORT, HOST, () => {
  console.log(`[Holi nut.js Bridge] Listening on http://${HOST}:${PORT} (${process.platform}-${process.arch})`);
});
