"""Actual A ground preview/commit at the map boundary, native clamp and real rendered marker."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,smooth,baseline):
    ctx=b.new_context(viewport={'width':w,'height':h},device_scale_factor=2,has_touch=True);p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until='networkidle')
        if smooth:p.get_by_test_id('display-quality-menu').tap();expect(p.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        p.get_by_test_id('hero-ranger').tap();p.get_by_test_id('start-game').tap();p.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player');assert p.evaluate('document.pointerLockElement===null')
        p.get_by_test_id('pause-toggle').tap();expect(p.get_by_test_id('pause-toggle')).to_contain_text('继续')
        c=p.get_by_test_id('battle-canvas');mm=p.get_by_test_id('minimap');banner=p.get_by_test_id('targeting-status')
        def snap():return p.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        def mapclick(x,y):
            box=mm.bounding_box();xy=[box['x']+box['width']*x/3200,box['y']+box['height']*y/2200]
            assert mm.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),xy
            p.mouse.click(*xy);p.wait_for_timeout(180)
        def pixels(raw,expected,hero):
            return c.evaluate("""(cv,[raw,expected,hero])=>{
              const r=cv.getBoundingClientRect(),sx=cv.width/r.width,sy=cv.height/r.height;
              const l=Math.max(0,Math.floor((Math.min(raw[0],expected[0])-20)*sx)),t=Math.max(0,Math.floor((Math.min(raw[1],expected[1])-20)*sy));
              const rr=Math.min(cv.width,Math.ceil((Math.max(raw[0],expected[0])+20)*sx)),bb=Math.min(cv.height,Math.ceil((Math.max(raw[1],expected[1])+20)*sy));
              const im=cv.getContext('2d').getImageData(l,t,rr-l,bb-t),out={scale:sx,raw:{orange:0,cyan:0,samples:0},expected:{orange:0,cyan:0,samples:0}};
              const d=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
              const same=d(raw,expected)<1;
              const perp=(a,b,z)=>Math.abs((b[0]-a[0])*(z[1]-a[1])-(b[1]-a[1])*(z[0]-a[0]))/Math.max(1,d(a,b));
              for(let y=0;y<im.height;y++)for(let x=0;x<im.width;x++){
                const q=[(l+x+.5)/sx,(t+y+.5)/sy];
                // Restrict to the marker ring away from either route line and
                // away from the other potential center. Excludes label below.
                if(perp(hero,raw,q)<3||perp(hero,expected,q)<3)continue;
                for(const [id,center,other] of [['raw',raw,expected],['expected',expected,raw]]){
                  const rad=d(q,center);if(rad<9||rad>15||(!same&&d(q,other)<20))continue;
                  out[id].samples++;const i=(y*im.width+x)*4,[R,G,B]=[im.data[i],im.data[i+1],im.data[i+2]];
                  if(R>200&&G>110&&G<215&&B<155)out[id].orange++;
                  if(R<145&&G>150&&B>145&&G-R>35&&B-R>30)out[id].cyan++;
                }
              }
              return out
            }""",[raw,expected,hero])
        cases=[]
        for side,mapX,px in [('left',8,4),('right',3192,w-4),('interior',1600,w//2+50)]:
            c.focus();p.keyboard.press('s');mapclick(mapX,1100)
            py=round(h*.48);assert c.evaluate('(e,p)=>document.elementFromPoint(...p)===e',[px,py]),(side,px,py)
            p.mouse.move(px,py);p.wait_for_timeout(200);base=snap();raw=[base['cursor']['x'],base['cursor']['y']]
            cam=base['camera'];r=c.bounding_box();actor=base['player']['position']
            world={'x':cam['x']+raw[0]-r['width']/2,'y':cam['y']+raw[1]-r['height']/2}
            dest={'x':max(24,min(3176,world['x'])),'y':max(24,min(2176,world['y']))}
            expected=[dest['x']-cam['x']+r['width']/2,dest['y']-cam['y']+r['height']/2];hero=[actor['x']-cam['x']+r['width']/2,actor['y']-cam['y']+r['height']/2]
            if side!='interior':assert abs(expected[0]-raw[0])>=19,(side,cam,raw,expected)
            else:assert math.hypot(expected[0]-raw[0],expected[1]-raw[1])<.1
            assert not any(q['alive'] and q['team']=='ember' and math.hypot(q['position']['x']-world['x'],q['position']['y']-world['y'])<=q['radius']+32 for k in ['aiTactics','towerTactics','creepTactics','coreTactics'] for q in base[k]),world
            empty=pixels(raw,expected,hero)
            c.focus();p.keyboard.press('a');expect(banner).to_contain_text('攻击移动');p.wait_for_timeout(180);assert snap()['attackAim']['status']=='ground'
            pending=pixels(raw,expected,hero);assert snap()['order']==base['order']
            p.mouse.click(px,py);expect(banner).to_have_count(0);p.wait_for_timeout(180);after=snap();committed=pixels(raw,expected,hero)
            assert after['order']=={'type':'attackMove','destination':dest},(side,after['order'],world,dest)
            assert all(after[k]==base[k] for k in ['tick','time','player','camera','timeScale'])
            c.focus();p.keyboard.press('s');p.wait_for_timeout(180);assert pixels(raw,expected,hero)==empty
            p.keyboard.press('m');expect(banner).to_contain_text('强制移动');p.wait_for_timeout(180);m=pixels(raw,expected,hero)
            assert snap()['moveAim']==dest,(snap()['moveAim'],dest)
            p.mouse.click(px,py);expect(banner).to_have_count(0);p.wait_for_timeout(180);afterM=snap();assert afterM['order']=={'type':'move','destination':dest}
            assert all(afterM[k]==base[k] for k in ['tick','time','player','camera','timeScale'])
            c.focus();p.keyboard.press('s');p.wait_for_timeout(180);assert pixels(raw,expected,hero)==empty
            assert m['expected']['cyan']>empty['expected']['cyan']+20,(side,m,empty)
            if side=='interior':
                assert pending['expected']['orange']==committed['expected']['orange'] and committed['expected']['orange']>empty['expected']['orange']+20,(side,pending,committed)
            else:
                assert committed['raw']['orange']==empty['raw']['orange'] and committed['expected']['orange']>empty['expected']['orange']+20
                assert m['raw']['cyan']==empty['raw']['cyan']
                if baseline:assert pending['raw']['orange']>empty['raw']['orange']+20 and pending['expected']['orange']==empty['expected']['orange'],(side,pending,empty)
                else:assert pending['expected']['orange']==committed['expected']['orange'] and pending['raw']['orange']==committed['raw']['orange'],(side,pending,committed)
            cases.append({'side':side,'worldRaw':world,'nativeDest':dest,'rawScreen':raw,'expectedScreen':expected,'empty':empty,'pendingA':pending,'committedA':committed,'pendingM':m})
        # Actual selected hostile tower remains a direct attack rather than
        # an artificial ground clamp. It is visibly under the pointer.
        mapclick(2588,397);cam=snap()['camera'];r=c.bounding_box();xy=[r['x']+r['width']/2+2588-cam['x'],r['y']+r['height']/2+397-cam['y']]
        assert c.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),xy
        p.mouse.move(*xy);p.wait_for_timeout(170);c.focus();p.keyboard.press('a');expect(banner).to_contain_text('攻击移动');p.wait_for_timeout(150)
        target=snap()['attackAim']['target'];assert target and target['id']=='tower-ember-top-t2-19',target
        p.mouse.click(*xy);expect(banner).to_have_count(0);p.wait_for_timeout(160);assert snap()['order']['type']=='attack' and snap()['order']['targetId']==target['id']
        assert not errors,errors
        print(json.dumps({'viewport':[w,h],'smooth':smooth,'cases':cases,'actualDirectTarget':target['id'],'pageErrors':errors},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--url',required=True);ap.add_argument('--chromium',required=True);ap.add_argument('--smooth',action='store_true');ap.add_argument('--baseline',action='store_true');a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:scenario(b,a.url,w,h,a.smooth,a.baseline)
        finally:b.close()
