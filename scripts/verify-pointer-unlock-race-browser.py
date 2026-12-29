"""Actual immediate native Escape release, absolute input vs stale UI lock."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,w,h,mode,baseline):
    context=browser.new_context(viewport={"width":w,"height":h});page=context.new_page()
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle");page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("window.__TRILANE_TEST__.snapshot()?.pointerLocked")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        box=page.get_by_test_id("minimap").bounding_box();assert box
        def pos(fx,fy):return (box["x"]+box["width"]*fx,box["y"]+box["height"]*fy)
        def locked_move(x,y):
            cur=snap()["cursor"]
            page.evaluate("([dx,dy])=>document.pointerLockElement.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,movementX:dx,movementY:dy}))",[x-cur["x"],y-cur["y"]])
            page.wait_for_timeout(100)
        page.mouse.move(0,0);page.wait_for_timeout(100);locked_move(w/2,h/2)
        locked_move(*pos(.63,.45));page.mouse.down();page.mouse.up();page.wait_for_timeout(120)
        before=snap()
        page.evaluate("""()=>{
          window.__releaseObservations=[];
          const canvas=document.querySelector('[data-testid=battle-canvas]');
          for(const name of ['mousemove','mousedown','pointerlockchange'])document.addEventListener(name,e=>{
            if(!e.isTrusted||document.pointerLockElement!==null)return;
            const s=window.__TRILANE_TEST__.snapshot(),r=canvas.getBoundingClientRect();
            const actual=name==='pointerlockchange'?null:{x:e.clientX-r.left,y:e.clientY-r.top};
            window.__releaseObservations.push({type:name,stale:s.pointerLocked,cursor:s.cursor,actual,camera:s.camera,button:e.button});
          },true);
        }""")
        # Deliberately wait for native unlock only, not the asynchronously
        # updated UI/ref. These are real ordinary browser inputs, not a
        # scripted camera or injected game command.
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null")
        stale_at_release=snap()["pointerLocked"]
        if mode=="camera":
            page.mouse.move(w*.35,h*.4);page.mouse.move(*pos(.35,.55));page.wait_for_timeout(120)
        else:
            x,y=pos(.65,.37);page.mouse.move(x,y);page.mouse.click(x,y,button="right");page.wait_for_timeout(120)
        after=snap();obs=page.evaluate("window.__releaseObservations")
        transitional=[e for e in obs if e["type"]=="mousemove" and e["stale"] and e["actual"] and 28<=e["actual"]["x"]<w-28 and 28<=e["actual"]["y"]<h-28]
        edge_transitional=[e for e in obs if e["type"]=="mousemove" and e["stale"] and e["actual"] and 0<=e["actual"]["x"]<w and 0<=e["actual"]["y"]<h and e not in transitional]
        misread=[e for e in transitional if e["cursor"] and math.hypot(e["cursor"]["x"]-e["actual"]["x"],e["cursor"]["y"]-e["actual"]["y"])>2]
        edge_misread=[e for e in edge_transitional if e["cursor"] and math.hypot(e["cursor"]["x"]-e["actual"]["x"],e["cursor"]["y"]-e["actual"]["y"])>2]
        drift=math.hypot(after["camera"]["x"]-before["camera"]["x"],after["camera"]["y"]-before["camera"]["y"])
        d=after["order"].get("destination") if after["order"] else None
        command_correct=mode!="command" or (after["order"]["type"]=="move" and d is not None and abs(d["x"]-2080)<50 and abs(d["y"]-814)<50)
        if not baseline:
            assert not misread and not edge_misread,(misread,edge_misread)
            assert drift<2,(before["camera"],after["camera"],obs)
            assert command_correct,(after["order"],obs)
            if mode=="camera":assert after["order"]==before["order"]
        # After both native and UI state actually agree, a genuine bare
        # edge gesture must still move the camera (not a blanket edge ban).
        page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        page.mouse.move(w-2,h*.44);page.wait_for_timeout(350);edge=snap()
        assert edge["camera"]["x"]>after["camera"]["x"]+25,(after["camera"],edge["camera"])
        assert edge["order"]==after["order"] and edge["tick"]==before["tick"] and not errors,errors
        return {"viewport":[w,h],"mode":mode,"baseline":baseline,"staleAtNativeRelease":stale_at_release,
                "transitionEvents":len(transitional),"edgeRestorationEvents":len(edge_transitional),"incorrectAbsoluteReads":len(misread),"incorrectEdgeAbsoluteReads":len(edge_misread),"cameraDrift":drift,"stableEdgeScroll":True,
                "commandCorrect":command_correct,"pageErrors":errors}
    finally:context.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            results=[]
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for mode in ("camera","command"):
                    r=scenario(b,a.url,w,h,mode,a.baseline);print(json.dumps(r),flush=True);results.append(r)
            assert sum(r["transitionEvents"] for r in results)>0,("native/UI mismatch was not actually observed",results)
            if a.baseline:assert any(r["incorrectAbsoluteReads"] or r["cameraDrift"]>=2 or not r["commandCorrect"] for r in results),results
        finally:b.close()
if __name__=="__main__":main()
