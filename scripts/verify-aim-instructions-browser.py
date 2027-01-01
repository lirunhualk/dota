"""Actual keyboard re-arm vs visible HUD-button cancellation instructions."""
import argparse,json
from playwright.sync_api import sync_playwright,expect
def scenario(browser,url,w,h,smooth,baseline):
    p=browser.new_page(viewport={"width":1368,"height":912},device_scale_factor=2,has_touch=True);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-arcanist").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        assert p.evaluate("document.pointerLockElement===null")
        c=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");banner=p.get_by_test_id("targeting-status")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        b=mm.bounding_box();p.mouse.click(b["x"]+round(1460/3200*b["width"]),b["y"]+round(1160/2200*b["height"]),button="right")
        p.wait_for_timeout(150);assert snap()["order"]["type"]=="move"
        p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(220)
        p.evaluate("""window.aimEvents=[];for(const n of ['keydown','pointerdown','click'])document.addEventListener(n,e=>{if(e.isTrusted)window.aimEvents.push({type:n,key:e.key||'',pointer:e.pointerType||'',id:e.target?.closest?.('[data-testid]')?.dataset?.testid||'',repeat:!!e.repeat,detail:e.detail||0})},true)""")
        initial=snap();out=[]
        def same():
            n=snap();assert n["player"]==initial["player"] and n["order"]==initial["order"] and n["tick"]==initial["tick"] and n["timeScale"]==initial["timeScale"]==.5
        def geometry():
            return banner.evaluate("""e=>{const r=e.getBoundingClientRect();const walker=document.createTreeWalker(e,NodeFilter.SHOW_TEXT),rows=[];while(walker.nextNode()){const n=walker.currentNode;if(!n.textContent.trim())continue;const a=document.createRange();a.selectNodeContents(n);for(const t of a.getClientRects())rows.push([t.left,t.top,t.right,t.bottom]);}return {box:[r.left,r.top,r.right,r.bottom],rows,width:innerWidth,height:innerHeight}}""")
        for key,id,label in [("a","attack-move-toggle","攻击移动 A"),("m","move-target-toggle","强制移动 M"),("q","ability-Q","奥术弹")]:
            btn=p.get_by_test_id(id);c.focus();p.keyboard.press(key);expect(banner).to_contain_text(label);expect(btn).to_have_attribute("aria-pressed","true")
            text=banner.inner_text();g=geometry();assert g["rows"] and all(0<=a[0] and a[2]<=w+1 and 0<=a[1] and a[3]<=h+1 for a in g["rows"]),g
            if baseline:assert ("再点 "+key.upper()) in text and "按钮" not in text,text
            else:assert ("再点 "+key.upper()+" 按钮") in text,text
            p.keyboard.press(key);expect(banner).to_contain_text(label);expect(btn).to_have_attribute("aria-pressed","true");same()
            p.keyboard.press("Escape");expect(banner).to_have_count(0);same()
            for via in ["mouse","touch"]:
                (btn.click if via=="mouse" else btn.tap)();expect(banner).to_contain_text(label)
                assert btn.evaluate("e=>{const b=e.getBoundingClientRect();return document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)?.closest('button')===e}")
                (btn.click if via=="mouse" else btn.tap)();expect(banner).to_have_count(0);same()
            c.focus();p.keyboard.press(key);expect(banner).to_contain_text(label)
            pos=c.evaluate("""e=>{for(const a of [[.45,.44],[.55,.45],[.4,.4]]){const r=e.getBoundingClientRect(),x=r.x+r.width*a[0],y=r.y+r.height*a[1];if(document.elementFromPoint(x,y)===e)return [x,y]}throw Error("no visible battlefield")}""")
            p.mouse.click(*pos,button="right");expect(banner).to_have_count(0);same()
            if key in ["a","m"]:
                title=btn.get_attribute("title")
                if baseline:assert ("再点 "+key.upper()) in title and "按钮" not in title,title
                else:assert ("再点 "+key.upper()+" 按钮") in title,title
            out.append({"key":key,"physicalRearms":True,"mouseTouchCancel":True,"escapeRightCancel":True,"sameNativeState":True,"text":text,"geometry":g})
        events=p.evaluate("window.aimEvents")
        for row,id in zip(out,["attack-move-toggle","move-target-toggle","ability-Q"]):
            assert len([e for e in events if e["type"]=="keydown" and e["key"]==row["key"] and not e["repeat"]])==3,events
            assert any(e["type"]=="pointerdown" and e["pointer"]=="touch" and e["id"]==id for e in events),events
            assert any(e["type"]=="pointerdown" and e["pointer"]=="mouse" and e["id"]==id for e in events),events
        p.get_by_role("button",name="打开操作说明",exact=True).tap();dialog=p.get_by_role("dialog",name="战场操作");expect(dialog).to_be_visible()
        card=dialog.locator(".help-card").filter(has_text="施放技能")
        if baseline:expect(card).to_contain_text("A 攻击移动也可再次点 A 取消")
        else:
            expect(card).to_contain_text("A 攻击移动和 M 强制移动也可再点对应屏幕按钮取消")
            expect(card).to_contain_text("再次按键盘快捷键仍是进入瞄准")
        dialog.get_by_role("button",name="返回游戏 Esc").tap();expect(dialog).to_have_count(0);same()
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"rows":out,"trustedInputCount":len(events)}
    finally:p.close()
def main():
    a=argparse.ArgumentParser();a.add_argument("--url",required=True);a.add_argument("--chromium",required=True);a.add_argument("--baseline",action="store_true");a.add_argument("--smooth",action="store_true");args=a.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844),(1368,500)]:
                print(json.dumps(scenario(b,args.url,w,h,args.smooth,args.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
