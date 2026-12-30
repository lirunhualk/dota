"""Real held single-finger recenter and actual native player movement."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect

def scenario(b,url,w,h,baseline,smooth):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");assert p.evaluate("document.pointerLockElement===null")
        p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        c=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");center=p.get_by_test_id("recenter-hero");banner=p.get_by_test_id("targeting-status");move=p.get_by_test_id("move-target-toggle");q=p.get_by_test_id("ability-Q")
        if smooth:assert c.evaluate("e=>window.devicePixelRatio===2&&e.width===Math.round(e.getBoundingClientRect().width*1.35)")
        cd=ctx.new_cdp_session(p);cd.send("Emulation.setFocusEmulationEnabled",{"enabled":False});p.bring_to_front();p.wait_for_function("document.hasFocus()")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot()")
        def d(a,b):return math.hypot(a["x"]-b["x"],a["y"]-b["y"])
        def clamp(a):return {"x":max(w/2,min(3200-w/2,a["x"])),"y":max(h/2,min(2200-h/2,a["y"]))}
        def settle():p.wait_for_timeout(160)
        def native(n):
            old=snap()["tick"];p.evaluate("n=>window.__TRILANE_TEST__.advanceSeconds(n/30,true)",n);assert snap()["tick"]==old+n;settle()
        def fixed(s):return {k:s[k] for k in ["tick","player","order","timeScale"]}
        def aim():expect(banner).to_contain_text("贯风箭")
        def maptap(x,y):
            box=mm.bounding_box();p.touchscreen.tap(box["x"]+box["width"]*x/3200,box["y"]+box["height"]*y/2200);settle()
            event=next(e for e in reversed(p.evaluate("window.r66inputs")) if e["n"]=="pointerdown" and e["target"]=="minimap")
            return clamp({"x":(event["x"]-box["x"])/box["width"]*3200,"y":(event["y"]-box["y"])/box["height"]*2200})
        def point():
            box=center.bounding_box();assert box and box["width"]>=32 and box["height"]>=32
            x,y=box["x"]+box["width"]/2,box["y"]+box["height"]/2
            assert center.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",[x,y])
            return x,y
        def touch(kind,*pts):
            cd.send("Input.dispatchTouchEvent",{"type":kind,"touchPoints":[{"id":i,"x":x,"y":y,"radiusX":2,"radiusY":2,"force":1} for i,x,y in pts]});settle()
        def camera(expected):assert d(snap()["camera"],expected)<3,(snap()["camera"],expected)
        def following():
            s=snap();delta=d(s["camera"],clamp(s["player"]["position"]));assert delta<3,(s["camera"],s["player"]["position"]);return delta
        def press():
            x,y=point();touch("touchStart",(1,x,y));return x,y
        def reset_movement():
            p.keyboard.press("Escape");move.tap();maptap(2520,620);assert snap()["order"]["type"]=="move"
        p.evaluate("""window.r66inputs=[];for(const n of ['pointerdown','pointerup','pointercancel','click','blur'])window.addEventListener(n,e=>{if(e.isTrusted)window.r66inputs.push({n,pointer:e.pointerType||'',target:e.target?.closest?.('[data-testid]')?.dataset?.testid||'',id:e.pointerId??null,x:e.clientX??null,y:e.clientY??null})},true)""")
        native(30);reset_movement();q.tap();aim();maptap(2550,430);base=snap();assert d(base["camera"],clamp(base["player"]["position"]))>500
        x,y=press();p.wait_for_timeout(700);down=snap();assert fixed(down)==fixed(base);aim()
        if baseline:camera(base["camera"])
        else:following()
        native(90);moved=snap();assert abs(d(moved["player"]["position"],base["player"]["position"])-675)<1e-5 and moved["order"]==base["order"];aim()
        heldError=d(moved["camera"],clamp(moved["player"]["position"]))
        if baseline:camera(base["camera"]);assert heldError>1800
        else:assert heldError<3
        touch("touchEnd");released=snap();releaseError=d(released["camera"],clamp(released["player"]["position"]));assert fixed(released)==fixed(moved);aim()
        if baseline:
            # Frozen original actual held control does recenter on release,
            # but not while the finger is held down.
            assert releaseError<3
            center.tap();settle();released=snap();following()
        else:assert releaseError<3
        native(30);free=snap();assert d(free["player"]["position"],released["player"]["position"])>100;camera(released["camera"]);aim()
        # Ordinary short tap remains one jump, not a toggle or automatic move.
        prior=snap();center.tap();settle();following();assert fixed(snap())==fixed(prior);aim();cam=snap()["camera"];native(15);camera(cam);aim()
        # Original hybrid mouse edge movement must work immediately after
        # a true touch tap, even with Chromium's zero-relative first event.
        preEdge=snap();p.mouse.move(w-2,h*.45);p.wait_for_timeout(280);edge=snap()
        assert edge["camera"]["x"]>preEdge["camera"]["x"]+30,(preEdge["camera"],edge["camera"],edge["cursor"])
        assert fixed(edge)==fixed(preEdge);aim();p.mouse.move(w/2,h/2);settle()
        # Physical keyboard Space works independently, even with the touch HUD.
        c.focus();p.keyboard.down("Space");native(15);following();p.keyboard.up("Space");settle();cam=snap()["camera"];native(15);camera(cam);aim()
        if not baseline:
            # Cancellation/release after the actual held gesture never resumes.
            maptap(2550,430);press();following();touch("touchCancel");cam=snap()["camera"];native(15);camera(cam);aim()
            # Secondary trusted pointer cancels held follow; no order replay.
            maptap(2550,430);x,y=press();following();touch("touchStart",(1,x,y),(2,w*.47,h*.45));cam=snap()["camera"];native(15);camera(cam);touch("touchCancel");camera(cam);aim()
            # Escape cancels hold and aim, while a genuine new Q is unchanged.
            maptap(2550,430);press();following();c.focus();p.keyboard.press("Escape");expect(banner).to_have_count(0);cam=snap()["camera"];native(15);camera(cam);touch("touchEnd");camera(cam)
            # Actual tab focus loss terminates a held gesture and doesn't revive.
            maptap(2550,430);press();following();p.evaluate("window.r66blur=false;window.addEventListener('blur',()=>window.r66blur=true,{once:true})")
            other=ctx.new_page();ctx.new_cdp_session(other).send("Emulation.setFocusEmulationEnabled",{"enabled":False});other.bring_to_front();other.wait_for_function("document.hasFocus()");p.wait_for_function("(window.r66blur||document.visibilityState==='hidden')&&!document.hasFocus()");p.bring_to_front();p.wait_for_function("document.hasFocus()");cam=snap()["camera"];native(15);camera(cam);touch("touchEnd");camera(cam);other.close()
            # Actual modal open cancels the press, release doesn't refocus.
            maptap(2550,430);press();following();c.focus();p.keyboard.press("t");dialog=p.get_by_test_id("scoreboard-dialog");expect(dialog).to_be_visible();cam=snap()["camera"];native(15);camera(cam);touch("touchEnd");p.get_by_test_id("scoreboard-close").tap();camera(cam);native(15);camera(cam)
            # Subsequent real minimap camera and M/A/Q targets still work.
            mapDest=maptap(2100,1000);camera(mapDest);move.tap();maptap(2200,700);assert snap()["order"]["type"]=="move"
            a=p.get_by_test_id("attack-move-toggle");a.tap();maptap(2300,700);assert snap()["order"]["type"]=="attackMove"
            center.tap();settle();following();now=snap();q.tap();aim();box=c.bounding_box();pos=now["player"]["position"];cam=now["camera"];px=box["x"]+box["width"]/2+pos["x"]-cam["x"]+70;py=box["y"]+box["height"]/2+pos["y"]-cam["y"]-55
            assert c.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",[px,py]);before=snap();p.touchscreen.tap(px,py);settle();after=snap();assert abs(before["player"]["mana"]-after["player"]["mana"]-55)<1e-7;expect(banner).to_have_count(0)
            # Real battlefield grab and mouse recenter remain distinct.
            maptap(1600,1100);base2=snap();x,y=w*.43,h*.42;assert c.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",[x,y]);touch("touchStart",(1,x,y));touch("touchMove",(1,x+70,y+38));touch("touchEnd");camera(clamp({"x":base2["camera"]["x"]-70,"y":base2["camera"]["y"]-38}));assert fixed(snap())==fixed(base2)
            center.click();settle();following();cam=snap()["camera"];native(15);camera(cam)
        inputs=p.evaluate("window.r66inputs");assert any(x["n"]=="pointerdown" and x["pointer"]=="touch" and x["target"]=="recenter-hero" for x in inputs)
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"baseline":baseline,"smooth":smooth,"actualHeroTravel":d(moved["player"]["position"],base["player"]["position"]),"heldCameraError":heldError,"releaseError":releaseError,"physicalHoldMsAtLeast":700,"releaseFreeCamera":True,"shortTapAndPhysicalSpace":True,"actualHybridEdgeTravel":edge["camera"]["x"]-preEdge["camera"]["x"],"nativeOrderAndAimPreserved":True,"realCancelBlurModalAndCommands":not baseline,"trustedTouches":sum(x["pointer"]=="touch" for x in inputs),"pageErrors":errors}),flush=True)
    finally:ctx.close()

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=False,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,a.url,w,h,a.baseline,a.smooth)
        finally:b.close()
