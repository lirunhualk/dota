"""Actual nonlethal damage to the offscreen human has a passive source cue."""
import argparse
import json
from playwright.sync_api import sync_playwright,expect

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--url",required=True)
    p.add_argument("--chromium",required=True)
    a=p.parse_args()
    report=[]
    with sync_playwright() as pl:
        for width,height in [(1368,912),(1024,768)]:
            b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
            try:
                page=b.new_page(viewport={"width":width,"height":height})
                errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(a.url,wait_until="networkidle")
                page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
                page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
                page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
                page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && window.__TRILANE_TEST__.snapshot()?.pointerLocked===false")
                def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
                mm=page.get_by_test_id("minimap").bounding_box()
                assert mm
                readout=page.get_by_test_id("player-last-hit")
                expect(readout).to_have_count(0)
                assert snap()["playerLastDamage"] is None
                # Use actual ordinary mouse coordinates after both the browser
                # and game pointer-lock state have released. Assert the real
                # order destination, not merely the broad "move" type.
                mx=mm["x"]+mm["width"]*2080/3200;my=mm["y"]+mm["height"]*815/2200
                page.mouse.move(width*.4,height*.45);page.mouse.move(mx,my)
                page.wait_for_function("window.__TRILANE_TEST__.snapshot().cursor!==null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
                page.mouse.click(mx,my,button="right")
                page.wait_for_function("window.__TRILANE_TEST__.snapshot().order.type==='move'")
                destination=snap()["order"]["destination"]
                assert abs(destination["x"]-2080)<50 and abs(destination["y"]-815)<50,destination
                # The player heads towards the enemy while the camera inspects a remote corner.
                page.mouse.click(mm["x"]+mm["width"]*.05,mm["y"]+mm["height"]*.05)
                page.mouse.move(width/2,height/2);page.wait_for_timeout(140)
                for _ in range(240):
                    s=page.evaluate("()=>{window.__TRILANE_TEST__.advanceSeconds(.25);return window.__TRILANE_TEST__.snapshot()}")
                    hit=s["playerLastDamage"]
                    pos=s["player"]["position"];cam=s["camera"]
                    offscreen=abs(pos["x"]-cam["x"])>width/2 or abs(pos["y"]-cam["y"])>height/2
                    if s["player"]["alive"] and hit and offscreen:break
                    if not s["player"]["alive"]:break
                assert s["player"]["alive"] and hit and offscreen,(s["player"],hit,cam)
                assert hit["healthLost"]>0 and hit["source"]!="来源不明"
                assert s["playerDeathSource"] is None
                expect(readout).to_be_visible()
                expect(readout).to_contain_text(hit["source"])
                expect(readout).to_contain_text("受击")
                box=readout.bounding_box();hero=page.get_by_role("region",name="英雄状态").bounding_box()
                # Real text must be inside the existing status panel and not
                # cover the portrait or health/mana bars; no click capture.
                assert box and hero and box["x"]>=hero["x"] and box["x"]+box["width"]<=hero["x"]+hero["width"] and box["y"]>=hero["y"] and box["y"]+box["height"]<=hero["y"]+hero["height"],(box,hero)
                first_portrait=page.locator(".hero-status .portrait").bounding_box()
                if first_portrait:assert box["y"]>=first_portrait["y"]+first_portrait["height"]-1,(box,first_portrait)
                bars=page.locator(".hero-status .status-bar").first.bounding_box()
                assert bars and box["x"]+box["width"]<=bars["x"]+1,(box,bars)
                assert readout.evaluate("(e)=>getComputedStyle(e).pointerEvents")=="none"
                # Real player death/respawn clears the live hit notice and
                # retains the independent final-blow readout.
                for _ in range(160):
                    s=page.evaluate("()=>{window.__TRILANE_TEST__.advanceSeconds(.5);return window.__TRILANE_TEST__.snapshot()}")
                    if not s["player"]["alive"]:break
                assert not s["player"]["alive"]
                expect(readout).to_have_count(0)
                expect(page.get_by_test_id("respawn-status")).to_contain_text("最后一击")
                for _ in range(30):
                    s=page.evaluate("()=>{window.__TRILANE_TEST__.advanceSeconds(.5);return window.__TRILANE_TEST__.snapshot()}")
                    if s["player"]["alive"]:break
                assert s["player"]["alive"] and s["playerLastDamage"] is None
                expect(readout).to_have_count(0)
                assert not errors,errors
                report.append({"viewport":[width,height],"offscreen":True,"actualSource":hit["source"],"actualHealthLost":hit["healthLost"],
                    "cueInStatusPanel":True,"deathAndRespawnClear":True,"pageErrors":errors})
                page.close()
            finally:b.close()
        print(json.dumps({"chromium":b.version,"results":report},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
