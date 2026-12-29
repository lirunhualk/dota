"""Observe the real browser focus-restoration mouse event, not a synthesized move."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(browser,url,baseline):
    ctx=browser.new_context(viewport={"width":390,"height":844});page=ctx.new_page();errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    try:
        page.goto(url,wait_until="networkidle")
        page.get_by_test_id("hero-ranger").click();page.get_by_test_id("start-game").click()
        page.wait_for_function("document.pointerLockElement!==null")
        page.keyboard.press("p");expect(page.get_by_test_id("pause-toggle")).to_contain_text("继续")
        page.keyboard.press("Escape");page.wait_for_function("document.pointerLockElement===null && !window.__TRILANE_TEST__.snapshot().pointerLocked")
        def snap():return page.evaluate("window.__TRILANE_TEST__.snapshot()")
        canvas=page.get_by_test_id("battle-canvas");mm=page.get_by_test_id("minimap");box=mm.bounding_box()
        assert box
        def target(x,y):return box["x"]+box["width"]*x,box["y"]+box["height"]*y
        ctx.new_cdp_session(page).send("Emulation.setFocusEmulationEnabled",{"enabled":False})
        page.bring_to_front();page.wait_for_function("document.hasFocus()")
        page.mouse.move(190,400);canvas.focus();page.keyboard.press("h")
        page.mouse.move(*target(.52,.43));page.mouse.down();page.mouse.move(*target(.64,.52));page.wait_for_timeout(120)
        old=snap();start=old["camera"]
        page.evaluate("""() => {
          window.__focusRestore={blur:false,focus:false,restores:[]};
          const f=window.__focusRestore;
          window.addEventListener("blur",()=>{f.blur=true},{once:true});
          window.addEventListener("focus",()=>{if(f.blur)f.focus=true});
          document.addEventListener("mousemove",e=>{
            if(!f.focus||!e.isTrusted||e.buttons||e.movementX||e.movementY)return;
            const canvas=document.querySelector('[data-testid="battle-canvas"]'),r=canvas.getBoundingClientRect();
            if(document.elementFromPoint(e.clientX,e.clientY)!==canvas)return;
            const x=e.clientX-r.left,y=e.clientY-r.top;
            if(Math.min(x,y,r.width-x,r.height-y)>8)return;
            f.restores.push({x,y,dx:e.movementX,dy:e.movementY,trusted:e.isTrusted,
              camera:window.__TRILANE_TEST__.snapshot().camera});
          });
        }""")
        other=ctx.new_page()
        ctx.new_cdp_session(other).send("Emulation.setFocusEmulationEnabled",{"enabled":False})
        other.bring_to_front();other.wait_for_function("document.hasFocus()")
        page.wait_for_function("window.__focusRestore.blur && !document.hasFocus()")
        page.bring_to_front();page.wait_for_function("document.hasFocus()")
        # Do not inject or select the event coordinates. Wait for the native
        # pointer-restoration observation and allow ordinary animation frames.
        page.wait_for_function("window.__focusRestore.restores.length>0",timeout=3000)
        page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(r))))")
        event=page.evaluate("window.__focusRestore.restores[0]")
        after=snap();drift=math.hypot(after["camera"]["x"]-start["x"],after["camera"]["y"]-start["y"])
        if baseline:assert drift>2,(event,drift)
        else:assert drift<2,(event,drift)
        page.mouse.move(*target(.32,.63));page.mouse.up();other.close()
        page.wait_for_timeout(120);stable=snap()
        assert math.hypot(stable["camera"]["x"]-after["camera"]["x"],stable["camera"]["y"]-after["camera"]["y"])<2
        assert stable["order"]==old["order"] and stable["tick"]==old["tick"]
        page.mouse.move(190,400);page.mouse.move(388,370);page.wait_for_timeout(350)
        edge=snap();assert edge["camera"]["x"]>stable["camera"]["x"]+25
        assert edge["order"]==old["order"] and edge["tick"]==old["tick"] and not errors,errors
        return {"baseline":baseline,"nativeRestore":event,"drift":drift,"legitimateEdgeDelta":edge["camera"]["x"]-stable["camera"]["x"],"unchangedOrderAndTick":True,"pageErrors":errors}
    finally:ctx.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--chromium",required=True);p.add_argument("--baseline",action="store_true");args=p.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:print(json.dumps(scenario(b,args.url,args.baseline),ensure_ascii=False),flush=True)
        finally:b.close()

if __name__=="__main__":main()
