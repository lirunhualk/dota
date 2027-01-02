"""Actual first native visible enemy slow label and current inspection."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
ID="hero-ember-4-9"
SEED=20260728
SAMPLES=json.loads("[{\"tick\":419,\"x\":2362.8869886975926,\"y\":1759.8371184919151,\"hp\":903.724,\"radius\":25,\"label\":\"SLO\",\"statuses\":[{\"type\":\"slow\",\"remaining\":3.5,\"magnitude\":0.38,\"sourceId\":\"hero-verdant-5-5\"}]},{\"tick\":429,\"x\":2350.6072858656685,\"y\":1763.116294949857,\"hp\":715.7906666666672,\"radius\":25,\"label\":\"SLO STU\",\"statuses\":[{\"type\":\"slow\",\"remaining\":3.166666666666668,\"magnitude\":0.38,\"sourceId\":\"hero-verdant-5-5\"},{\"type\":\"stun\",\"remaining\":1.2999999999999994,\"magnitude\":1,\"sourceId\":\"hero-verdant-4-4\"}]},{\"tick\":525,\"x\":2314.160768434534,\"y\":1773.9371578746352,\"hp\":323.81866666666747,\"radius\":25,\"label\":\"SHI\",\"statuses\":[{\"type\":\"shield\",\"remaining\":3.7000000000000046,\"magnitude\":32.375,\"sourceId\":\"hero-ember-4-9\"}]}]")
SIZES=[(1368,912),(1024,768),(390,844)]
INIT="""()=>{const proto=CanvasRenderingContext2D.prototype,original=proto.fillText;window.r128Draw=[];
proto.fillText=function(text,x,y,...rest){const result=original.call(this,text,x,y,...rest);
if(this.canvas?.dataset?.testid==='battle-canvas'&&typeof text==='string'&&/^(?:SLO|STU|SHI|MOV|ATT)(?: (?:SLO|STU|SHI|MOV|ATT))?$/.test(text)){
window.r128Draw.push({text,x,y,font:this.font,fill:String(this.fillStyle),align:this.textAlign,baseline:this.textBaseline});if(window.r128Draw.length>400)window.r128Draw.splice(0,200);
}return result;};}"""
def scenario(b,url,w,h,smooth,baseline):
    ctx=b.new_context(viewport={"width":w,"height":h},has_touch=True,device_scale_factor=2 if smooth else 1);p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    p.add_init_script("("+INIT+")()")
    try:
        p.goto(url,wait_until="networkidle",timeout=20000)
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player")
        pause=p.get_by_test_id("pause-toggle");pause.tap();expect(pause).to_contain_text("继续");assert p.evaluate("document.pointerLockElement===null")
        canvas=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");panel=p.get_by_test_id("target-inspection");cue=p.get_by_test_id("inspected-enemy-effects")
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        assert snap()["seed"]==SEED and snap()["timeScale"]==.5
        assert canvas.evaluate("(e,d)=>e.width===Math.round(e.getBoundingClientRect().width*d)",1.35 if smooth else 1)
        def tick(n):
            old=snap()["tick"];assert old<=n
            ev=p.evaluate("n=>n?window.__TRILANE_TEST__.advanceSeconds(n/30,true):[]",n-old);assert snap()["tick"]==n;p.wait_for_timeout(120);return ev
        def pan(x,y):
            box=mm.bounding_box();at=(box["x"]+math.floor(x/3200*box["width"]+.5),box["y"]+math.floor(y/2200*box["height"]+.5))
            assert mm.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",at)
            p.mouse.click(*at);p.wait_for_timeout(150)
        def screen(x,y):
            box=canvas.bounding_box();c=snap()["camera"];return (box["x"]+box["width"]/2+x-c["x"],box["y"]+box["height"]/2+y-c["y"])
        def hover(z):
            pan(z["x"],z["y"]);pt=screen(z["x"],z["y"]);assert canvas.evaluate("(e,p)=>document.elementFromPoint(...p)===e",pt),pt
            p.evaluate("window.r128Draw=[]")
            p.mouse.move(*pt);p.wait_for_timeout(180);expect(panel).to_have_attribute("data-target-id",ID)
            return pt
        def read(z,pt):
            label=(pt[0],pt[1]+z["radius"]+12)
            for dx in (-16,0,16):assert canvas.evaluate("(e,p)=>document.elementFromPoint(...p)===e",[label[0]+dx,label[1]]),(z,pt,label)
            draws=p.evaluate("window.r128Draw")
            matching=[d for d in draws if d["text"]==z["label"] and abs(d["x"]-label[0])<.01 and abs(d["y"]-label[1])<.01]
            assert matching and all("8px" in d["font"] and d["align"]=="center" for d in matching),(z,label,draws[-10:])
            inspection=snap()["inspection"];assert inspection["id"]==ID and abs(inspection["health"]-z["hp"])<1e-7
            expected={e["type"]:e for e in z["statuses"] if e["type"] in ("shield","stun")}
            slow=[e for e in z["statuses"][:2] if e["type"]=="slow" and e["remaining"]>0 and e["magnitude"]>0]
            if slow and not baseline:expected["slow"]=slow[0]
            actual=inspection.get("visibleEffects",[])
            assert sorted(e["type"] for e in actual)==sorted(expected),(z,actual)
            for typ,e in expected.items():
                loc=p.get_by_test_id("inspected-enemy-effect-"+typ);expect(loc).to_be_visible()
                assert int(loc.get_attribute("data-count"))==1 and abs(float(loc.get_attribute("data-remaining"))-e["remaining"])<1e-7
                assert abs(next(k for k in actual if k["type"]==typ)["remaining"]-e["remaining"])<1e-7
                expect(loc).to_contain_text({"slow":"减速","stun":"眩晕","shield":"护盾"}[typ])
                expect(loc).to_contain_text(f'{math.ceil(e["remaining"]*10-1e-8)/10:.1f}s')
                if typ=="shield":assert abs(float(loc.get_attribute("data-shield"))-e["magnitude"])<1e-7
            if "slow" not in expected:expect(p.get_by_test_id("inspected-enemy-effect-slow")).to_have_count(0)
            if expected:
                box=cue.bounding_box();assert box and box["x"]>=0 and box["y"]>=0 and box["x"]+box["width"]<=w+1 and box["y"]+box["height"]<=h+1
                assert cue.evaluate("e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1&&getComputedStyle(e).pointerEvents==='none'")
                for button in [mm,p.get_by_test_id("stop-command"),pause,p.get_by_test_id("speed-toggle"),p.get_by_test_id("recenter-hero"),*[p.get_by_test_id("ability-"+k) for k in "QWER"]]:
                    x=button.bounding_box();assert x
                    assert not(min(box["x"]+box["width"],x["x"]+x["width"])-max(box["x"],x["x"])>1 and min(box["y"]+box["height"],x["y"]+x["height"])-max(box["y"],x["y"])>1),(box,x)
                for loc in [cue.locator(".inspected-enemy-effect").nth(i) for i in range(cue.locator(".inspected-enemy-effect").count())]:
                    assert loc.evaluate("e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1")
            else:expect(cue).to_have_count(0)
            return {"tick":z["tick"],"label":matching[-1],"drawCount":len(matching),"worldLabelVisible":True,"playerVisibleSlow":bool(slow and not baseline),"actualEffects":actual,"health":inspection["health"],"target":ID}
        results=[]
        for z in SAMPLES:
            ev=tick(z["tick"]);state=snap();native=next(h for h in state["aiTactics"] if h["id"]==ID)
            assert native["alive"] and abs(native["health"]-z["hp"])<1e-7 and abs(native["position"]["x"]-z["x"])<1e-7 and abs(native["position"]["y"]-z["y"])<1e-7,native
            if z["tick"]==419:
                assert any(e["type"]=="cast" and e["tick"]==419 and e["heroId"]=="hero-verdant-5-5" and e["slot"]=="W" for e in ev)
                assert any(e["type"]=="damage" and e["tick"]==419 and e["sourceId"]=="hero-verdant-5-5" and e["targetId"]==ID and abs(e["amount"]-116.276)<1e-7 for e in ev)
            pt=hover(z);result=read(z,pt);results.append(result)
            if z["tick"]==419:
                before=snap();p.wait_for_timeout(300);assert snap()["tick"]==419;read(z,pt)
                p.mouse.click(*pt,button="right");assert snap()["order"]=={"type":"attack","targetId":ID}
                hover(z);read(z,pt)
                pan(400,900);hidden=screen(z["x"],z["y"])
                assert hidden[0]<0 or hidden[0]>=w or hidden[1]<0 or hidden[1]>=h
                p.mouse.move(pause.bounding_box()["x"]+2,pause.bounding_box()["y"]+2);p.wait_for_timeout(180)
                assert snap()["order"]=={"type":"attack","targetId":ID};expect(cue).to_have_count(0)
                assert not (snap().get("inspection") or {}).get("visibleEffects")
                canvas.focus();p.keyboard.press("s");assert snap()["order"]=={"type":"idle"}
                pt=hover(z);read(z,pt)
                assert snap()["player"]==before["player"] and snap()["tick"]==before["tick"] and snap()["timeScale"]==.5
        assert not errors,errors
        return {"viewport":[w,h],"smooth":smooth,"baseline":baseline,"samples":results,"actualWSource":"hero-verdant-5-5","actualDamage":116.276,"offscreenNoCue":True,"pauseRetains":True,"expiryCleared":True,"noNativeCommandChange":True,"pageErrors":errors}
    finally:ctx.close()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--baseline",action="store_true");ap.add_argument("--smooth",action="store_true");args=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=args.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"],timeout=20000)
        try:
            for w,h in SIZES:print("R128_RESULT "+json.dumps(scenario(b,args.url,w,h,args.smooth,args.baseline),ensure_ascii=False),flush=True)
        finally:b.close()
if __name__=="__main__":main()
