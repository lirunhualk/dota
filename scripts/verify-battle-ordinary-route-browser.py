"""Real battlefield canvas ordinary move / attack-move marker and route pixels."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,smooth,baseline):
    ctx=b.new_context(viewport={"width":w,"height":h},device_scale_factor=2,has_touch=True)
    p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until="networkidle")
        if smooth:p.get_by_test_id("display-quality-menu").tap();expect(p.get_by_test_id("display-quality-menu")).to_have_attribute("aria-pressed","true")
        p.get_by_test_id("hero-ranger").tap();p.get_by_test_id("start-game").tap();p.wait_for_function("window.__TRILANE_TEST__.snapshot()?.player");assert p.evaluate("document.pointerLockElement===null")
        p.get_by_test_id("pause-toggle").tap();expect(p.get_by_test_id("pause-toggle")).to_contain_text("继续")
        c=p.get_by_test_id("battle-canvas");mm=p.get_by_test_id("minimap");banner=p.get_by_test_id("targeting-status")
        p.get_by_test_id("recenter-hero").tap();p.wait_for_timeout(180)
        def snap():return p.evaluate("window.__TRILANE_TEST__.snapshot(true)")
        c.focus();p.keyboard.press("s");base=snap()
        pos=base["player"]["position"];cam=base["camera"];r=c.bounding_box()
        start=[r["width"]/2+pos["x"]-cam["x"],r["height"]/2+pos["y"]-cam["y"]]
        # Fixed known empty ground direction, enough route separation at all
        # three actual widths; verify no target can be picked legitimately.
        target=[start[0]+100,start[1]-80]
        world={"x":pos["x"]+100,"y":pos["y"]-80}
        assert all(80<world[k]<m-80 for k,m in [("x",3200),("y",2200)])
        assert not any(q["alive"] and q["team"]=="ember" and math.hypot(q["position"]["x"]-world["x"],q["position"]["y"]-world["y"])<=q["radius"]+32 for k in ["aiTactics","towerTactics","creepTactics","coreTactics"] for q in base[k]),world
        for t in [.35,.55,.75,1]:
            pt=[start[0]+(target[0]-start[0])*t+r["x"],start[1]+(target[1]-start[1])*t+r["y"]]
            assert c.evaluate("(e,p)=>document.elementFromPoint(p[0],p[1])===e",pt),(pt,start,target)
        xy=[r["x"]+target[0],r["y"]+target[1]];p.mouse.move(*xy);p.wait_for_timeout(200)
        def pixels():
            return c.evaluate("""(canvas,[a,z])=>{
              const r=canvas.getBoundingClientRect(),sx=canvas.width/r.width,sy=canvas.height/r.height;
              const l=Math.max(0,Math.floor((Math.min(a[0],z[0])-24)*sx)),t=Math.max(0,Math.floor((Math.min(a[1],z[1])-24)*sy));
              const right=Math.min(canvas.width,Math.ceil((Math.max(a[0],z[0])+26)*sx)),bottom=Math.min(canvas.height,Math.ceil((Math.max(a[1],z[1])+26)*sy));
              const image=canvas.getContext('2d').getImageData(l,t,right-l,bottom-t),v=[z[0]-a[0],z[1]-a[1]],n=Math.hypot(...v);
              const out={scale:sx,endpoint:{cyan:0,warm:0,orange:0},route:{cyan:0,warm:0,orange:0},routeSamples:0,endpointSamples:0};
              for(let py=0;py<image.height;py++)for(let px=0;px<image.width;px++){
                const x=(l+px+.5)/sx,y=(t+py+.5)/sy,dx=x-a[0],dy=y-a[1],proj=(dx*v[0]+dy*v[1])/(n*n),perp=Math.abs(dx*v[1]-dy*v[0])/n,rad=Math.hypot(x-z[0],y-z[1]);
                const region=proj>=.28&&proj<=.72&&perp<=3?'route':rad>=5&&rad<=20?'endpoint':null;
                if(!region)continue;out[region+'Samples']++;
                const i=(py*image.width+px)*4,[R,G,B]=[image.data[i],image.data[i+1],image.data[i+2]];
                if(R<145&&G>150&&B>145&&G-R>35&&B-R>30)out[region].cyan++;
                if(R>140&&G>105&&R-G>=7&&G-B>=24)out[region].warm++;
                if(R>200&&G>110&&G<215&&B<155)out[region].orange++;
              }
              return out
            }""",[start,target])
        def mini():
            return mm.evaluate("""(canvas,p)=>{const x=Math.round(canvas.width*p.x/3200),y=Math.round(canvas.height*p.y/2200),s=canvas.width/canvas.getBoundingClientRect().width,pad=Math.ceil(8*s);const data=canvas.getContext('2d').getImageData(x-pad,y-pad,2*pad+1,2*pad+1).data;let cyan=0,orange=0;for(let i=0;i<data.length;i+=4){const [R,G,B]=[data[i],data[i+1],data[i+2]];if(R<145&&G>175&&B>175)cyan++;if(R>210&&G>125&&G<215&&B<145)orange++}return {cyan,orange}}""",world)
        def actor():
            now=snap();assert all(now[k]==base[k] for k in ["tick","time","player","camera","timeScale"]),(now["camera"],base["camera"])
            return now
        def order(kind):
            now=actor();assert now["order"]["type"]==kind,now["order"]
            if kind!="idle":assert math.hypot(now["order"]["destination"]["x"]-world["x"],now["order"]["destination"]["y"]-world["y"])<2,now["order"]
        empty=pixels();mini_empty=mini()
        p.keyboard.press("m");expect(banner).to_contain_text("强制移动");p.wait_for_timeout(180);order("idle");preview=pixels()
        p.mouse.click(*xy);expect(banner).to_have_count(0);p.wait_for_timeout(200);order("move");committed=pixels();mini_move=mini()
        p.keyboard.press("s");p.wait_for_timeout(200);order("idle");stop=pixels()
        p.mouse.click(*xy,button="right");p.wait_for_timeout(200);order("move");ordinary=pixels()
        p.keyboard.press("s");p.wait_for_timeout(160);p.keyboard.press("a");expect(banner).to_contain_text("攻击移动");p.wait_for_timeout(180);order("idle");attack_preview=pixels()
        p.mouse.click(*xy);expect(banner).to_have_count(0);p.wait_for_timeout(200);order("attackMove");attack=pixels();mini_attack=mini()
        p.keyboard.press("s");p.wait_for_timeout(200);order("idle");clear=pixels();mini_clear=mini()
        assert mini_move["cyan"]>=mini_empty["cyan"]+8 and mini_attack["orange"]>=mini_empty["orange"]+8 and mini_clear==mini_empty,(mini_empty,mini_move,mini_attack,mini_clear)
        assert stop==empty and clear==empty,(stop,clear,empty)
        assert ordinary==committed,(ordinary,committed)
        scale=empty['scale']**2
        assert preview['endpoint']['cyan']>=empty['endpoint']['cyan']+50*scale,(empty,preview)
        assert attack['endpoint']['orange']>=empty['endpoint']['orange']+100*scale and attack['route']['orange']>=empty['route']['orange']+30*scale,(empty,attack)
        if baseline:
            assert committed['route']==empty['route'] and committed['endpoint']['cyan']==empty['endpoint']['cyan'] and committed['endpoint']['warm']>empty['endpoint']['warm'],(empty,committed)
        else:
            assert committed['route']['cyan']>=empty['route']['cyan']+25*scale and committed['endpoint']['cyan']>=empty['endpoint']['cyan']+50*scale,(empty,committed)
            assert committed['route']['warm']<=empty['route']['warm']+2 and committed['endpoint']['warm']<=empty['endpoint']['warm']+2 and committed['endpoint']['orange']<=empty['endpoint']['orange']+2,(empty,committed)
        assert not errors,errors
        print(json.dumps({"viewport":[w,h],"smooth":smooth,"start":start,"target":target,"world":world,"empty":empty,"previewM":preview,"committedM":committed,"ordinaryRight":ordinary,"previewA":attack_preview,"attackMove":attack,"miniEmpty":mini_empty,"miniMove":mini_move,"miniAttack":mini_attack,"stopCleared":True,"actualOrderPreserved":True,"pageErrors":errors},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--url",required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--smooth",action="store_true");ap.add_argument("--baseline",action="store_true");a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,a.url,w,h,a.smooth,a.baseline)
        finally:b.close()
