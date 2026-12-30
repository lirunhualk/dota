"""Actual trusted touch battlefield drag, no command replay, and native tap controls."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,baseline,smooth):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");assert p.evaluate("document.pointerLockElement===null")
        p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        c=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");banner=p.get_by_test_id("targeting-status");stop=p.get_by_test_id("stop-command")
        if smooth:assert c.evaluate("e=>window.devicePixelRatio===2&&e.width===Math.round(e.getBoundingClientRect().width*1.35)")
        cd=ctx.new_cdp_session(p);cd.send("Emulation.setFocusEmulationEnabled",{"enabled":False});p.bring_to_front();p.wait_for_function("document.hasFocus()")
        p.evaluate("""window.inputs=[];for(const n of ['pointerdown','pointermove','pointerup','pointercancel','mousedown','mouseup','mousemove','blur'])window.addEventListener(n,e=>{if(e.isTrusted)window.inputs.push({n,pointer:e.pointerType||'',id:e.pointerId??null,x:e.clientX??null,y:e.clientY??null,target:e.target?.dataset?.testid||'',touchMouse:e.sourceCapabilities?.firesTouchEvents||false})},true)""")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def dist(a,b):return math.hypot(a["x"]-b["x"],a["y"]-b["y"])
        def clamp(x,y):return {"x":max(w/2,min(3200-w/2,x)),"y":max(h/2,min(2200-h/2,y))}
        def pan(x,y):
            box=mm.bounding_box();p.touchscreen.tap(box["x"]+box["width"]*x/3200,box["y"]+box["height"]*y/2200);p.wait_for_timeout(160)
        def touch(kind,*pts):
            cd.send("Input.dispatchTouchEvent",{"type":kind,"touchPoints":[{"x":x,"y":y,"id":id,"radiusX":2,"radiusY":2,"force":1} for id,x,y in pts]});p.wait_for_timeout(120)
        def fixed(s):return {k:s[k] for k in ["tick","time","player","order","timeScale"]}
        def camera(expected):assert dist(snap()["camera"],expected)<2,(snap()["camera"],expected)
        def hit(x,y):assert c.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",[x,y]),(x,y)
        def tick(n):
            old=snap()["tick"];assert old<=n
            ev=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;p.wait_for_timeout(150);return ev
        x,y=round(w*.43),round(h*.42);hit(x,y);hit(x+70,y+38)
        pan(1600,1100);base=snap();p.touchscreen.tap(x,y);p.wait_for_timeout(140);camera(base["camera"]);assert fixed(snap())==fixed(base)
        touch("touchStart",(1,x,y));touch("touchMove",(1,x+3,y+2));camera(base["camera"])
        touch("touchMove",(1,x+40,y+20));camera(base["camera"] if baseline else clamp(base["camera"]["x"]-40,base["camera"]["y"]-20))
        touch("touchMove",(1,x+70,y+38));moved=snap()["camera"];camera(base["camera"] if baseline else clamp(base["camera"]["x"]-70,base["camera"]["y"]-38))
        touch("touchEnd");camera(moved);assert fixed(snap())==fixed(base)
        # Real cancellation, not a simulated DOM event.
        touch("touchStart",(1,x,y));touch("touchMove",(1,x+40,y+20));cancel=snap()["camera"];touch("touchCancel");p.wait_for_timeout(160);camera(cancel);assert fixed(snap())==fixed(base)
        # Actual multi-pointer abort and no movement/command from subsequent events.
        pan(1600,1100);start=snap()["camera"];touch("touchStart",(1,x,y));touch("touchMove",(1,x+40,y+20));mid=snap()["camera"]
        touch("touchStart",(1,x+40,y+20),(2,x-25,y-25));touch("touchMove",(1,x+70,y+38),(2,x-50,y-30));camera(mid);touch("touchCancel");assert fixed(snap())==fixed(base)
        # Genuine mid-gesture new aim cannot convert release into a skill cast.
        pan(1600,1100);touch("touchStart",(1,x,y));touch("touchMove",(1,x+40,y+20));mid=snap()["camera"];c.focus();p.keyboard.press("q");expect(banner).to_contain_text("贯风箭")
        touch("touchMove",(1,x+70,y+38));camera(mid);touch("touchEnd");expect(banner).to_contain_text("贯风箭");assert fixed(snap())==fixed(base);p.keyboard.press("Escape");expect(banner).to_have_count(0)
        if not baseline:
            # Screen clamp and Space cancellation, still no native hero order.
            pan(w/2+25,1100);touch("touchStart",(1,x,y));touch("touchMove",(1,x+70,y));assert abs(snap()["camera"]["x"]-w/2)<2;touch("touchEnd")
            pan(1600,1100);touch("touchStart",(1,x,y));touch("touchMove",(1,x+40,y+20));c.focus();p.keyboard.press("Space");p.wait_for_timeout(150);mid=snap()["camera"];touch("touchMove",(1,x+70,y+38));camera(mid);touch("touchEnd");assert fixed(snap())==fixed(base)
        # Releasing a grabbed battlefield over the actual skill HUD must
        # not turn the drag into a Q button click or cast.
        pan(1600,1100);box=p.get_by_test_id("ability-Q").bounding_box();qx,qy=box["x"]+box["width"]/2,box["y"]+box["height"]/2
        touch("touchStart",(1,x,y));touch("touchMove",(1,qx,qy));touch("touchEnd");expect(banner).to_have_count(0);assert fixed(snap())==fixed(base)
        # Actual focused tab switch during a real touch gesture. Native blur or
        # pointercancel must end the gesture, never revive on return.
        pan(1600,1100);touch("touchStart",(1,x,y));touch("touchMove",(1,x+40,y+20));mid=snap()["camera"];p.evaluate("window.realBlur=false;window.addEventListener('blur',()=>window.realBlur=true,{once:true})")
        other=ctx.new_page();ctx.new_cdp_session(other).send("Emulation.setFocusEmulationEnabled",{"enabled":False});other.bring_to_front();other.wait_for_function("document.hasFocus()");p.wait_for_function("(window.realBlur||document.visibilityState==='hidden')&&!document.hasFocus()")
        p.bring_to_front();p.wait_for_function("document.hasFocus()");touch("touchMove",(1,x+70,y+38));camera(mid);touch("touchEnd");other.close();assert fixed(snap())==fixed(base)
        # The next actual hybrid mouse and touch orders remain unchanged.
        p.get_by_test_id("recenter-hero").tap();p.wait_for_timeout(180)
        def screen(pos):r=c.bounding_box();cam=snap()["camera"];return (r["x"]+r["width"]/2+pos["x"]-cam["x"],r["y"]+r["height"]/2+pos["y"]-cam["y"])
        hero=snap()["player"]["position"];pos={"x":hero["x"]+70,"y":hero["y"]-55};px,py=screen(pos);hit(px,py)
        p.get_by_test_id("move-target-toggle").tap();expect(banner).to_contain_text("强制移动");p.touchscreen.tap(px,py);expect(banner).to_have_count(0);s=snap();assert s["order"]["type"]=="move" and dist(s["order"]["destination"],pos)<2
        p.get_by_test_id("attack-move-toggle").tap();expect(banner).to_contain_text("攻击移动");p.touchscreen.tap(px,py);expect(banner).to_have_count(0);assert snap()["order"]["type"]=="attackMove" and dist(snap()["order"]["destination"],pos)<2
        q=p.get_by_test_id("ability-Q");q.tap();expect(banner).to_contain_text("贯风箭");before=snap();p.touchscreen.tap(px,py);p.wait_for_timeout(160);after=snap();assert abs(before["player"]["mana"]-after["player"]["mana"]-55)<1e-7 and after["tick"]==before["tick"];expect(banner).to_have_count(0)
        stop.tap();p.mouse.click(px,py,button="right");p.wait_for_timeout(120);assert snap()["order"]["type"]=="move";stop.tap()
        # Ordinary unarmed tap still uses the original enemy inspection path,
        # without issuing an attack or movement command.
        pan(2080,815);tower=next(t for t in snap()["towerTactics"] if t["position"]=={"x":2080,"y":815});point=screen(tower["position"]);hit(*point);before=snap();p.touchscreen.tap(*point);p.wait_for_timeout(180)
        expect(p.get_by_test_id("target-inspection")).to_have_attribute("data-target-id",tower["id"]);assert fixed(snap())==fixed(before)
        events=p.evaluate("window.inputs");assert any(z["n"]=="pointerdown" and z["pointer"]=="touch" and z["target"]=="battle-canvas" for z in events);assert any(z["n"]=="pointermove" and z["pointer"]=="touch" for z in events);assert any(z["n"]=="pointercancel" and z["pointer"]=="touch" for z in events)
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"baseline":baseline,"smooth":smooth,"actualTrustedDragCameraTravel":dist(moved,base["camera"]),"smallTapPreserved":True,"realCancelMultiAimBlurStops":True,"nativeOrderNoReplay":True,"actualMAndA":True,"actualQCost":55,"hybridMouseStillMoves":True,"trustedTouchEvents":sum(z["pointer"]=="touch" for z in events),"pageErrors":errors}),flush=True)
    finally:ctx.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,a.url,w,h,a.baseline,a.smooth)
        finally:b.close()
