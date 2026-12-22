"""Run from repo root: python portal/smoke_test.py (Playwright + Chromium)."""
import json, os, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

def run():
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f"http://127.0.0.1:{server.server_port}/"
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
        for width in (320,360,412,1280):
            page=browser.new_page(viewport={"width":width,"height":800},is_mobile=width<500,has_touch=width<500)
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(url)
            page.get_by_text("No reviewed records have been published.",exact=False).wait_for()
            assert page.locator("#count").inner_text()=="0"
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.get_by_role("link",name="Inspect archive and review history").get_attribute("href").endswith("/pull/2")
            assert len(errors)==0,errors
            page.close()
        page=browser.new_page(viewport={"width":360,"height":800},is_mobile=True,has_touch=True)
        fixture={"id":"TEST-0001","claim":"Synthetic <img src=x onerror=alert(1)> classroom study","source":"https://example.org/test","locator":"p. 1","limitations":"Fixture only","status":"reviewed","review":"https://github.com/jeremiahspelas-a11y/Open--evidence/pull/999"}
        def serve(value):
            page.route("**/reviewed.json",lambda route:route.fulfill(status=200,content_type="application/json",body=json.dumps(value)))
            page.goto(url)
        serve([fixture])
        page.get_by_text("1 of 1 reviewed records").wait_for()
        assert page.locator("#results img").count()==0
        page.locator("#q").fill("classroom TEST")
        assert page.locator(".record").count()==1
        page.locator("#q").fill("unmatched")
        page.get_by_text("No results.",exact=False).wait_for()
        page.get_by_role("button",name="Clear").click()
        assert page.locator(".record").count()==1
        assert page.locator("#results a").first.get_attribute("href")=="https://example.org/test"
        for bad in [[dict(fixture,status="provisional")],[dict(fixture,source="javascript:alert(1)")],[fixture,fixture],[dict(fixture,review="https://example.org/review")],{}]:
            page.unroute("**/reviewed.json")
            serve(bad)
            page.get_by_text("Reviewed snapshot unavailable or invalid.",exact=False).wait_for()
            assert page.locator(".record").count()==0 and page.locator("#q").is_disabled()
        page.unroute("**/reviewed.json")
        page.route("**/reviewed.json",lambda route:route.abort())
        page.goto(url)
        page.get_by_text("Reviewed snapshot unavailable or invalid.",exact=False).wait_for()
        browser.close()
    server.shutdown()
    print("PASS: 4 responsive viewports; empty state; search and clear; literal HTML; source link; 5 malformed/unreviewed cases; network failure.")
if __name__=="__main__":run()
