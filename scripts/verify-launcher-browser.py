"""Cold-launch the real application with an occupied preferred port, then play."""
import argparse
import http.server
import json
import os
import queue
import re
import signal
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

class WrongPage(http.server.BaseHTTPRequestHandler):
    requests=0
    def do_GET(self):
        type(self).requests+=1
        self.send_response(200)
        self.send_header("Content-Type","text/html")
        self.end_headers()
        self.wfile.write(b"<h1>Unrelated service</h1>")
    def log_message(self,*_args):
        pass

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--chromium",required=True)
    a=p.parse_args()
    occupied=http.server.ThreadingHTTPServer(("127.0.0.1",0),WrongPage)
    port=occupied.server_address[1]
    threading.Thread(target=occupied.serve_forever,daemon=True).start()
    root=Path(__file__).resolve().parents[1]
    proc=subprocess.Popen(["node","scripts/launch-game.mjs",f"--port={port}","--no-browser"],
        cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1,
        start_new_session=os.name!="nt",creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=="nt" else 0)
    lines=queue.Queue()
    def read():
        for line in proc.stdout:
            lines.put(line)
        lines.put(None)
    threading.Thread(target=read,daemon=True).start()
    output=[]
    try:
        deadline=time.monotonic()+135
        actual=None
        while time.monotonic()<deadline:
            line=lines.get(timeout=max(.1,deadline-time.monotonic()))
            if line is None:break
            output.append(line.rstrip())
            match=re.search(r"Game ready: (http://127\.0\.0\.1:(\d+)/)",line)
            if match:
                actual=match.group(1)
                actual_port=int(match.group(2))
                break
        assert actual,output
        assert actual_port!=port and port<actual_port<=port+11,output
        assert WrongPage.requests==0,"launcher probed the unrelated server"
        assert b"Unrelated service" in urllib.request.urlopen(f"http://127.0.0.1:{port}/").read()
        with sync_playwright() as pl:
            browser=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
            report=[]
            for width,height in [(1368,912),(1024,768)]:
                page=browser.new_page(viewport={"width":width,"height":height})
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(actual,wait_until="networkidle")
                expect(page.get_by_test_id("main-menu")).to_be_visible()
                page.get_by_test_id("hero-ranger").click()
                page.get_by_test_id("start-game").click()
                expect(page.get_by_test_id("battle-canvas")).to_be_visible()
                page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.heroes===10")
                page.keyboard.press("p")
                expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
                assert not errors,errors
                report.append({"viewport":[width,height],"battleStarted":True,"pageErrors":errors})
                page.close()
            browser.close()
        assert WrongPage.requests==1,"browser visited the unrelated service"
        print(json.dumps({"occupiedPort":port,"actualPort":actual_port,"wrongServiceUntouched":True,
            "coldGameReady":True,"browser":report},ensure_ascii=False,indent=2))
    finally:
        if proc.poll() is None:
            if os.name=="nt": proc.send_signal(signal.CTRL_BREAK_EVENT)
            else: os.killpg(proc.pid,signal.SIGTERM)
            try: proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                if os.name=="nt":proc.kill()
                else:os.killpg(proc.pid,signal.SIGKILL)
                proc.wait(timeout=5)
        occupied.shutdown()
        occupied.server_close()
if __name__=="__main__":main()
