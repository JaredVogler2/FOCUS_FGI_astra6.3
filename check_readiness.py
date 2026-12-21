"""Optional complete three-shift timing through real local browser readback."""

import argparse
from contextlib import contextmanager
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from audit_report import audit
from benchmark import run
from workload import Calendar


# The verified board is a single static document. No requests for partial results.
class LeadBoard(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/lead":
            self.send_error(404)
            return
        body = self.server.board.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


DISPLAY = """
async () => {
  const frame = () => new Promise(r => requestAnimationFrame(r));
  await document.fonts.ready;
  await frame();
  await frame();
  const visible = n => n.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})
                       && n.getBoundingClientRect().height>0 && n.getBoundingClientRect().width>0;
  if (!document.querySelector("h1") || !visible(document.querySelector("h1")) ||
      !document.body.innerText.includes("Credited ") ||
      document.documentElement.scrollWidth > innerWidth)
    throw Error("Unusable layout");
  const rows = Array.from(document.querySelectorAll("tbody tr"));
  if(!rows.length) throw Error("Empty display");
  const body=rows.map(row=>{
    const cells=Array.from(row.cells);
    if(!visible(row) || cells.length!==9) throw Error("Missing row or column");
    return cells.map(cell=>{
      if(cell.textContent && (!visible(cell) || cell.scrollWidth>cell.clientWidth+1 ||
         cell.scrollHeight>cell.clientHeight+1)) throw Error("Clipped or hidden cell: "+cell.textContent);
      if(innerWidth<=390 && !cell.dataset.label) throw Error("Missing phone label");
      return cell.innerText;
    });
  });
  // Check the final crew and SOI are reachable, not simply present below a clipped container.
  const last=rows.at(-1);
  for(const n of [last.cells[3],last.cells[5]]) {
    n.scrollIntoView({block:"center"});
    await frame();
    const rect=n.getBoundingClientRect();
    if(rect.top<0 || rect.bottom>innerHeight || rect.left<0 || rect.right>innerWidth ||
       document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2)!==n)
      throw Error("Final job or crew obscured");
  }
  window.scrollTo(0,0);
  await frame();
  return {body,width:innerWidth};
}
"""


@contextmanager
def browser_probe():
    with (
        ThreadingHTTPServer(("127.0.0.1", 0), LeadBoard) as server,
        sync_playwright() as pw,
    ):
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            # Only the engine and empty delivery service are warm. Each board gets a clean context.
            browser = pw.chromium.launch(
                executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium")
            )

            def probe(path, display):
                phone = display == "phone"
                width = 390 if phone else 1440
                server.board = path
                page = browser.new_page(
                    viewport=dict(width=width, height=844 if phone else 920),
                    has_touch=phone,
                    is_mobile=phone,
                    device_scale_factor=2 if phone else 1,
                )
                try:
                    response = page.goto(f"http://127.0.0.1:{server.server_port}/lead")
                    if (
                        not response
                        or not response.ok
                        or response.body() != path.read_bytes()
                    ):
                        raise ValueError("Browser received a different board")
                    result = page.evaluate(DISPLAY)
                    if result["width"] != width:
                        raise ValueError("Wrong display width")
                    return result["body"]
                finally:
                    page.close()

            probe.chromium_version = browser.version
            yield probe
            browser.close()
        finally:
            server.shutdown()


def exercise(home, size, order_offset=0):
    with browser_probe() as probe:
        report = run(
            size,
            home,
            calendar=Calendar.THREE_SHIFT,
            experience=True,
            probe=probe,
            order_offset=order_offset,
        )
        if size == 50000:
            print(f"Worst ordinary complete display {audit(report, home):.4f} s.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=50000)
    parser.add_argument(
        "--order-offset",
        type=int,
        choices=range(3),
        default=0,
        help="Rotate which refresh path goes first on every cut",
    )
    args = parser.parse_args()
    exercise(args.out, args.jobs, args.order_offset)
