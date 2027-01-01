"""Real E displacement preview versus actual native landing and settled dash."""
import argparse,json,math
from playwright.sync_api import sync_playwright,expect
def scenario(b,url,w,h,smooth,cls,baseline):
    ctx=b.new_context(viewport={'width':w,'height':h},device_scale_factor=2,has_touch=True);p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    try:
        p.goto(url,wait_until='networkidle')
        if smooth:
            p.get_by_test_id('display-quality-menu').tap();expect(p.get_by_test_id('display-quality-menu')).to_have_attribute('aria-pressed','true')
        p.get_by_test_id('hero-'+cls).tap();p.get_by_test_id('start-game').tap();p.wait_for_function('window.__TRILANE_TEST__.snapshot()?.player')
        p.get_by_test_id('pause-toggle').tap();expect(p.get_by_test_id('pause-toggle')).to_contain_text('继续')
        c=p.get_by_test_id('battle-canvas');mm=p.get_by_test_id('minimap');banner=p.get_by_test_id('targeting-status')
        def snap():return p.evaluate('window.__TRILANE_TEST__.snapshot(true)')
        def pan(x,y):
            box=mm.bounding_box();xy=[box['x']+box['width']*x/3200,box['y']+box['height']*y/2200]
            assert mm.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),xy
            p.mouse.click(*xy);p.wait_for_timeout(180)
        def hover(x,y):
            s=snap();r=c.bounding_box();xy=[round(r['x']+r['width']/2+x-s['camera']['x']),round(r['y']+r['height']/2+y-s['camera']['y'])]
            assert c.evaluate('(e,p)=>document.elementFromPoint(...p)===e',xy),(xy,s['camera'])
            p.mouse.move(*xy);p.wait_for_timeout(170);return xy
        def screen(pos,s):
            r=c.bounding_box();return [pos['x']-s['camera']['x']+r['width']/2,pos['y']-s['camera']['y']+r['height']/2]
        def strip(a,z):
            return c.evaluate("""(cv,[a,z])=>{
              const r=cv.getBoundingClientRect(),sx=cv.width/r.width,sy=cv.height/r.height,dx=z[0]-a[0],dy=z[1]-a[1],len=Math.hypot(dx,dy),l=Math.max(0,Math.floor((Math.min(a[0],z[0])-5)*sx)),t=Math.max(0,Math.floor((Math.min(a[1],z[1])-5)*sy)),rr=Math.min(cv.width,Math.ceil((Math.max(a[0],z[0])+5)*sx)),bb=Math.min(cv.height,Math.ceil((Math.max(a[1],z[1])+5)*sy));
              const im=cv.getContext('2d').getImageData(l,t,rr-l,bb-t),out={scale:sx,cyan:0,samples:0,bins:Array(5).fill(0)};
              for(let y=0;y<im.height;y++)for(let x=0;x<im.width;x++){
                const X=(l+x+.5)/sx-a[0],Y=(t+y+.5)/sy-a[1],u=(X*dx+Y*dy)/(len*len),perp=Math.abs(X*dy-Y*dx)/len;
                if(u<.25||u>=.75||perp>2.5)continue;out.samples++;
                const i=(y*im.width+x)*4,[R,G,B]=[im.data[i],im.data[i+1],im.data[i+2]];
                if(R<155&&G>160&&B>160&&G-R>28&&B-R>28){out.cyan++;out.bins[Math.floor((u-.25)*10)]++}
              }return out
            }""",[a,z])
        me=snap()['player']['position'];target=[me['x']+140,me['y']-120];pan((me['x']+target[0])/2,(me['y']+target[1])/2);xy=hover(*target)
        initial=snap();assert initial['order']=={'type':'idle'} and initial['timeScale']==.5
        r=c.bounding_box();raw={'x':initial['camera']['x']+initial['cursor']['x']-r['width']/2,'y':initial['camera']['y']+initial['cursor']['y']-r['height']/2}
        a=screen(me,initial);z=screen(raw,initial);before=strip(a,z)
        c.focus();p.keyboard.press('e');expect(banner).to_be_visible();p.wait_for_timeout(180);aim=snap();preview=aim['abilityAim'];assert preview and preview['valid'] and preview['radius']==0 and preview['position']==raw,(preview,raw)
        pending=strip(a,z);assert all(aim[k]==initial[k] for k in ['player','order','tick','time','camera','timeScale'])
        if baseline:assert pending==before,(pending,before)
        else:
            assert pending['cyan']-before['cyan']>=20*before['scale']**2 and sum(n>m for n,m in zip(pending['bins'],before['bins']))>=4,(pending,before)
        p.keyboard.press('Escape');expect(banner).to_have_count(0);p.wait_for_timeout(140);assert strip(a,z)==before
        # Non-displacement W and M/A are not E direction previews. W's own area cue remains.
        p.keyboard.press('w');expect(banner).to_be_visible();p.wait_for_timeout(150);wprev=snap()['abilityAim'];assert wprev and wprev['valid'] and wprev['radius']>0
        wstrip=strip(a,z);assert wstrip['cyan']==before['cyan'],(wstrip,before)
        p.keyboard.press('Escape');expect(banner).to_have_count(0);p.wait_for_timeout(150)
        # Actual far point remains a rejected E with no mana/position/order mutation.
        pan(1600,1100);far=hover(1600,1100);p.keyboard.press('e');expect(banner).to_be_visible();p.wait_for_timeout(160)
        invalid=snap();assert invalid['abilityAim'] and not invalid['abilityAim']['valid']
        p.mouse.click(*far);p.wait_for_timeout(170);rejected=snap();expect(banner).to_be_visible();assert all(rejected[k]==invalid[k] for k in ['player','order','tick','time','camera','timeScale'])
        p.keyboard.press('Escape');expect(banner).to_have_count(0)
        # Same real legal click and original dash visual anchored to pre-cast origin.
        pan((me['x']+target[0])/2,(me['y']+target[1])/2);xy2=hover(*target);p.keyboard.press('e');expect(banner).to_be_visible();p.wait_for_timeout(160)
        pre=snap();dest=pre['abilityAim']['position'];assert pre['abilityAim']['valid'] and dest==raw,(dest,raw)
        p.mouse.click(*xy2);expect(banner).to_have_count(0);p.wait_for_timeout(180);post=snap()
        cost=45 if cls=='ranger' else 70
        assert abs(pre['player']['mana']-post['player']['mana']-cost)<1e-8 and post['player']['position']==dest and post['order']=={'type':'idle'}
        assert post['tick']==pre['tick'] and post['time']==pre['time'] and post['timeScale']==.5 and post['camera']==pre['camera']
        d=[v for v in post['visuals'] if v['kind']=='dash' and v['from']==me and v['to']==dest];assert d,d
        expect(p.get_by_test_id('ability-E')).to_be_disabled();assert not errors,errors
        print(json.dumps({'viewport':[w,h],'smooth':smooth,'class':cls,'parent':baseline,'before':before,'pendingE':pending,'nonDashW':wstrip,'invalidReason':invalid['abilityAim']['reason'],'from':me,'actualNativeLanding':dest,'manaCost':cost,'dash':d,'tick':post['tick'],'errors':errors},ensure_ascii=False),flush=True)
    finally:ctx.close()
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--url',required=True);ap.add_argument('--chromium',required=True);ap.add_argument('--smooth',action='store_true');ap.add_argument('--baseline',action='store_true');a=ap.parse_args()
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w,h in [(1368,912),(1024,768),(390,844)]:
                for cls in ['ranger','arcanist']:scenario(b,a.url,w,h,a.smooth,cls,a.baseline)
        finally:b.close()
