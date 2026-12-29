"""Exercise native battle death and respawn through the browser entry point."""
import argparse
import json
from playwright.sync_api import sync_playwright, expect

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--url",required=True)
    p.add_argument("--chromium",required=True)
    a=p.parse_args()
    report=[]
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        for width,height in [(1368,912),(1024,768)]:
            page=b.new_page(viewport={"width":width,"height":height})
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(a.url,wait_until="networkidle")
            page.get_by_test_id("hero-ranger").click()
            page.get_by_test_id("start-game").click()
            page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
            page.keyboard.press("p")
            expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
            page.keyboard.press("Escape")
            page.wait_for_function("document.pointerLockElement===null")
            def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
            assert snap()["playerDeathSource"] is None
            mm=page.get_by_test_id("minimap").bounding_box()
            assert mm
            # Native movement towards an enemy tower. Do not inject health, deaths or DOM.
            page.mouse.click(mm["x"]+mm["width"]*2080/3200,mm["y"]+mm["height"]*815/2200,button="right")
            page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='move'")
            for _ in range(160):
                page.evaluate("window.__TRILANE_TEST__.advanceSeconds(.5)")
                if not snap()["player"]["alive"]:break
            s=snap()
            assert not s["player"]["alive"],s["player"]
            source=s["playerDeathSource"]
            assert source and source!="来源不明",s
            status=page.get_by_test_id("respawn-status")
            expect(status).to_be_visible()
            expect(status).to_contain_text("最后一击："+source)
            box=status.bounding_box()
            assert box and box["x"]>=0 and box["x"]+box["width"]<=width and box["y"]+box["height"]<=height
            assert status.evaluate("(e)=>getComputedStyle(e).pointerEvents")== "none"
            page.evaluate("window.__TRILANE_TEST__.advanceSeconds(1)")
            expect(status).to_contain_text("最后一击："+source)
            for _ in range(40):
                page.evaluate("window.__TRILANE_TEST__.advanceSeconds(.5)")
                if snap()["player"]["alive"]:break
            assert snap()["player"]["alive"]
            assert snap()["playerDeathSource"] is None
            expect(status).to_have_count(0)
            assert not errors,errors
            report.append({"viewport":[width,height],"nativeFinalSource":source,"readout":True,"respawnCleared":True,"pageErrors":errors})
            page.close()
        print(json.dumps({"chromium":b.version,"result":report},ensure_ascii=False,indent=2))
        b.close()
if __name__=="__main__":main()
