"""Actual UI quality round-trip; rendered pixels and CSS coordinates unchanged at default."""
import argparse,json,hashlib,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,dpr):
    p=b.new_page(viewport={"width":w,"height":h},device_scale_factor=dpr,has_touch=True)
    errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle");menu=p.get_by_test_id("display-quality-menu");expect(menu).to_contain_text("清晰");expect(menu).to_have_attribute("aria-pressed","false")
        menu.scroll_into_view_if_needed();expect(menu).to_be_in_viewport();assert menu.evaluate("e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===e}")
        menu.tap();expect(menu).to_contain_text("流畅");menu.tap();expect(menu).to_contain_text("清晰")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        c=p.get_by_test_id("battle-canvas");m=p.get_by_test_id("minimap")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        def pixels(e,cap):
            e.evaluate("(e,cap)=>new Promise(resolve=>{const loop=()=>{const r=e.getBoundingClientRect();if(e.width===Math.round(r.width*cap)&&e.height===Math.round(r.height*cap))resolve();else requestAnimationFrame(loop)};loop()})",cap)
            return e.evaluate("""e=>{const r=e.getBoundingClientRect(),ctx=e.getContext('2d'),a=ctx.getTransform();return {css:[r.x,r.y,r.width,r.height],backing:[e.width,e.height],scale:[a.a,a.d],colors:Array.from({length:12},(_,i)=>Array.from(ctx.getImageData(Math.floor(e.width*(.14+.18*(i%4))),Math.floor(e.height*(.17+.21*Math.floor(i/4))),1,1).data)),image:e.toDataURL()}}""")
        def read(cap):
            p.wait_for_timeout(220)
            return [pixels(x,min(dpr,cap)) for x in (c,m)]
        def snapshot_fields(s):return {k:s[k] for k in ["tick","time","player","order","camera","timeScale","aiTactics","creepTactics"]}
        p.get_by_test_id("hold-position").tap()
        # Stay at a non-edge point so neither control nor initial focus restores a pan.
        p.mouse.move(w*.43,h*.40);p.wait_for_timeout(180)
        before=snapshot_fields(snap());sharp=read(2)
        help_button=p.get_by_role("button",name="打开操作说明")
        def toggle(expect_smooth):
            help_button.tap();dialog=p.get_by_role("dialog",name="战场操作");expect(dialog).to_be_visible();q=p.get_by_test_id("display-quality-help");q.scroll_into_view_if_needed();expect(q).to_be_in_viewport()
            assert q.evaluate("e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===e}")
            expect(q).to_have_attribute("aria-pressed","false" if expect_smooth else "true");q.tap();expect(q).to_have_attribute("aria-pressed","true" if expect_smooth else "false")
            dialog.get_by_role("button",name="返回游戏 Esc").tap();expect(dialog).to_have_count(0)
            p.mouse.move(w*.43-4,h*.40);p.mouse.move(w*.43,h*.40);p.wait_for_timeout(180)
        toggle(True);low=read(1.35);assert snapshot_fields(snap())==before
        toggle(False);restored=read(2);assert snapshot_fields(snap())==before
        expected=p.evaluate("""dpr=>[2,1.35].map(cap=>{const e=document.createElement("canvas"),ctx=e.getContext("2d"),s=Math.min(dpr,cap);ctx.setTransform(s,0,0,s,0,0);const a=ctx.getTransform();return [a.a,a.d]})""",dpr)
        # Compare to the browser's own exact representation of the requested
        # transform, not Python decimal equality (canvas uses float precision).
        for a,l,r in zip(sharp,low,restored):
            assert a["css"]==l["css"]==r["css"] and a["backing"]==r["backing"]
            print("ACTUAL_TRANSFORM",w,h,dpr,expected,a["scale"],l["scale"],r["scale"],flush=True)
            assert a["scale"]==r["scale"]==expected[0] and l["scale"]==expected[1]
            # Restoring same sharp density on a frozen scene reproduces exactly the same pixels.
            assert a["image"]==r["image"],("sharp render round trip",w,h,dpr,a["colors"],r["colors"])
            assert all(x[3]==255 for x in l["colors"]) and len({tuple(x) for x in l["colors"]})>=2
            if dpr==1:assert a["image"]==l["image"]
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"dpr":dpr,"battle":[sharp[0]["backing"],low[0]["backing"],restored[0]["backing"]],"minimap":[sharp[1]["backing"],low[1]["backing"],restored[1]["backing"]],"cssUnchanged":True,"sharpPixelsRestored":True,"nativeSnapshotUnchanged":True,"lowPixelsPresent":True,"dpr1Identical":dpr==1,"errors":errors}),flush=True)
    finally:p.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h,dpr in [(1368,912,2),(1024,768,2),(390,844,2),(1368,912,1)]:scenario(b,a.url,w,h,dpr)
        finally:b.close()
