"""Import the private image pack over HTTP and screenshot list + character pages.
Usage: python -X utf8 test_img.py <dist_dir> <pack_file> <shot_dir>
"""
import http.server, sys, threading, functools
from pathlib import Path
from playwright.sync_api import sync_playwright

dist, pack, shots = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3])
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(dist))
h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(**p.devices["iPhone 13"])
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    pg.goto(url)
    pg.evaluate("location.hash='images'"); pg.wait_for_timeout(200)
    pg.set_input_files("#impf", str(pack)); pg.wait_for_timeout(2500)
    print("msg:", pg.inner_text("#imgmsg"))
    print("count text:", pg.inner_text(".box p"))
    pg.reload(); pg.wait_for_timeout(800)
    pg.evaluate("location.hash='c/scorpion'"); pg.wait_for_timeout(500)
    print("img on char page:", pg.evaluate("!!document.querySelector('.cimg img')"))
    pg.screenshot(path=str(shots / "img_char.png"))
    pg.evaluate("location.hash=''"); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('.alist').scrollIntoView()")
    print("thumbs:", pg.evaluate("document.querySelectorAll('.alist img.th').length"))
    pg.screenshot(path=str(shots / "img_list.png"))
    b.close()
print("errors:", errs)
