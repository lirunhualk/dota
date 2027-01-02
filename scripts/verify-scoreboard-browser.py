"""Real match scoreboard, pointer lock and native death/respawn observation."""
import argparse,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

def run(browser,url,size,artifacts):
    w,h=size
    page=browser.new_page(viewport={"width":w,"height":h})
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle")
        page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        def compare():
            live=snap()["scoreboard"];rows=page.get_by_test_id("scoreboard-row")
            expect(rows).to_have_count(10)
            for team in live:
                panel=page.get_by_test_id("scoreboard-"+team["team"])
                expect(panel.get_by_role("heading")).to_contain_text(f'击杀 {team["kills"]} · 存活 {team["alive"]}/5 · 防御塔 {team["towers"]}/6')
                for row in team["rows"]:
                    cells=panel.locator('[data-hero-id="'+row["id"]+'"] td')
                    expected=[row["name"]+" · "+row["className"]+("（你）" if row["isPlayer"] else ""),{"top":"上","mid":"中","bottom":"下"}[row["lane"]],str(row["level"]),f'{row["kills"]}/{row["deaths"]}/{row["assists"]}',str(row["lastHits"]),f'存活 {row["healthPercent"]}%' if row["alive"] else f'复活 {row["respawnSeconds"]}s']
                    expect(cells).to_have_text(expected,timeout=3000)
            return live
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("a");expect(page.get_by_test_id("targeting-status")).to_be_visible()
        previous=snap()["order"];camera=snap()["camera"]
        page.keyboard.press("t");dialog=page.get_by_role("dialog",name="对局战绩")
        expect(dialog).to_be_visible();expect(page.get_by_test_id("targeting-status")).to_have_count(0)
        assert snap()["order"]==previous;assert snap()["pointerLocked"]
        compare()
        page.keyboard.down("ArrowRight");page.wait_for_timeout(250);page.keyboard.up("ArrowRight")
        assert snap()["camera"]==camera,"modal allowed camera scroll"
        # Chromium headless may emit synthetic relative events when its physical
        # pointer is displaced while locked. Keep it at the same origin as
        # the existing minimap pointer-lock test; native button down/up still relay.
        page.mouse.move(0,0);page.wait_for_timeout(100)
        page.mouse.down(button="right");page.mouse.up(button="right");assert snap()["order"]==previous
        def locked_click(locator):
            box=locator.bounding_box();assert box
            cursor=snap()["cursor"];x=box["x"]+box["width"]/2;y=box["y"]+box["height"]/2
            page.evaluate("([dx,dy])=>document.pointerLockElement.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,movementX:dx,movementY:dy}))",[x-cursor["x"],y-cursor["y"]])
            page.wait_for_timeout(100);page.mouse.down();page.mouse.up()
        locked_click(page.get_by_test_id("scoreboard-close"));expect(dialog).to_have_count(0);assert snap()["pointerLocked"]
        locked_click(page.get_by_test_id("scoreboard-toggle"));expect(dialog).to_be_visible()
        page.keyboard.press("Escape");expect(dialog).to_have_count(0);page.wait_for_function("document.pointerLockElement===null")
        page.get_by_test_id("scoreboard-toggle").click();expect(dialog).to_be_visible()
        expect(page.get_by_test_id("scoreboard-close")).to_be_focused()
        page.keyboard.press("Tab");expect(page.get_by_test_id("scoreboard-match-pause")).to_be_focused()
        page.keyboard.press("Tab");expect(page.get_by_test_id("scoreboard-close")).to_be_focused()
        page.keyboard.press("Shift+Tab");expect(page.get_by_test_id("scoreboard-match-pause")).to_be_focused()
        page.keyboard.press("Shift+Tab");expect(page.get_by_test_id("scoreboard-close")).to_be_focused()
        dead=None
        for _ in range(60):
            page.evaluate("window.__TRILANE_TEST__.advanceSeconds(5)")
            live=snap()["scoreboard"]
            dead=next((r for t in live for r in t["rows"] if not r["alive"] and r["respawnSeconds"]>1),None)
            if dead:break
        assert dead,"no observed native death"
        before=compare();row=page.locator('[data-hero-id="'+dead["id"]+'"]')
        expect(row).to_contain_text(f'复活 {dead["respawnSeconds"]}s')
        box=dialog.bounding_box();assert box and box["x"]>=0 and box["y"]>=0 and box["x"]+box["width"]<=w+1 and box["y"]+box["height"]<=h+1
        assert page.get_by_test_id("scoreboard-row").last.is_visible()
        page.screenshot(path=str(artifacts/f"scoreboard-{w}.png"))
        page.evaluate("window.__TRILANE_TEST__.advanceSeconds(1)")
        after=compare();updated=next(r for t in after for r in t["rows"] if r["id"]==dead["id"])
        assert updated["alive"] or updated["respawnSeconds"]<dead["respawnSeconds"],(dead,updated)
        page.get_by_test_id("scoreboard-close").click();expect(dialog).to_have_count(0)
        page.get_by_test_id("battle-canvas").focus()
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("暂停")
        page.keyboard.press("t");expect(dialog).to_be_visible();expect(dialog).to_contain_text("比赛仍在继续")
        start=snap()["tick"];page.wait_for_timeout(700);assert snap()["tick"]>start
        page.keyboard.press("Escape");expect(dialog).to_have_count(0)
        assert not errors,errors
        return {"viewport":size,"rowCount":10,"rowsMatchNative":True,"lockedModalProtectsOrderAndCamera":True,"lockedButtonClick":True,"unlockedClickAndFocusTrap":True,"nativeDeath":dead,"respawnAfterSecond":updated["respawnSeconds"],"teamHeaderObserved":[{"name":t["name"],"kills":t["kills"],"alive":t["alive"],"towers":t["towers"]} for t in before],"liveSimulationContinues":True,"pageErrors":errors}
    finally:page.close()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--artifacts",required=True);a=p.parse_args()
    artifacts=Path(a.artifacts);artifacts.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        result=[run(b,a.url,v,artifacts) for v in [(1368,912),(1024,768)]];print(json.dumps({"chromium":b.version,"result":result},ensure_ascii=False,indent=2));b.close()
